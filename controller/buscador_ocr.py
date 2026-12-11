# controller/buscador_ocr.py
"""
Búsqueda de texto dentro de los PDF de la carpeta pdf.

Estrategia:
  1. Intenta extraer la capa de texto nativa del PDF (rápido, PyMuPDF).
  2. Si la página no tiene texto (escaneada), aplica OCR con
     pytesseract sobre la imagen renderizada (lento, con caché).
  3. Busca el criterio (insensible a mayúsculas) y devuelve fragmentos
     de contexto para mostrar en el visor.

Caché: pdf/.cache_ocr.json guarda por archivo {mtime, dpi, textos}
para no re-ejecutar OCR en cada búsqueda.
"""
import json
import logging
import os
import sys
import threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import OrderedDict

logger = logging.getLogger(__name__)

# Silenciar el DEBUG verboso de pytesseract (líneas "['tesseract', ...]").
for _n in ("pytesseract", "PIL"):
    try:
        logging.getLogger(_n).setLevel(logging.WARNING)
    except Exception:
        pass


def _import_mupdf():
    """Importa PyMuPDF tolerando ambos nombres de módulo.

    Devuelve el módulo (pymupdf/fitz). Si no está instalado lanza
    RuntimeError con instrucciones para el venv del proyecto.
    """
    try:
        import pymupdf
        return pymupdf
    except ImportError:
        pass
    try:
        import fitz as _fitz
        return _fitz
    except ImportError as e:
        raise RuntimeError(
            "Falta PyMuPDF: instálalo en el venv del proyecto con "
            "'venv\\Scripts\\pip install pymupdf Pillow pytesseract' "
            "o 'pip install -r requirements.txt'."
        ) from e

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARPETA_PDF = os.path.join(BASE_DIR, "pdf")

DPI_OCR = 150
MIN_CHARS_TEXTO_NATIVO = 30
CONTEXTO_FRAGMENTO = 140
CACHE_VERSION = 1
MAX_WORKERS_OCR = min(4, (os.cpu_count() or 4))


def ruta_carpeta_pdf() -> str:
    """Ruta usada tanto por la carga como por la búsqueda OCR."""
    return (os.path.join(os.path.dirname(sys.executable), "pdf")
            if getattr(sys, 'frozen', False) else CARPETA_PDF)


def preparar_carpeta_pdf() -> str:
    """Conserva los PDF de instalaciones anteriores al cambiar de nombre."""
    carpeta = Path(ruta_carpeta_pdf())
    anterior = carpeta.with_name("pdf_email")
    if not carpeta.exists() and anterior.is_dir():
        try:
            anterior.rename(carpeta)
        except FileExistsError:
            # Otra sesión pudo migrarla al mismo tiempo.
            pass
    return str(carpeta)


ARCHIVO_CACHE = os.path.join(ruta_carpeta_pdf(), ".cache_ocr.json")


def obtener_carpeta_pdf() -> str:
    """Devuelve pdf sin crear recursos externos automáticamente."""
    carpeta = preparar_carpeta_pdf()
    if not os.path.isdir(carpeta):
        raise FileNotFoundError(
            f"Recurso faltante: no existe la carpeta externa pdf ({carpeta})."
        )
    return carpeta


def listar_pdfs(carpeta: str | None = None):
    carpeta = carpeta or obtener_carpeta_pdf()
    if not os.path.isdir(carpeta):
        return []
    return sorted(
        os.path.join(carpeta, f)
        for f in os.listdir(carpeta)
        if f.lower().endswith(".pdf")
    )


# Rutas típicas del instalador de Windows (no siempre queda en el PATH).
RUTAS_TESSERACT_WIN = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
]

_TESSERACT_OK = None  # caché del diagnóstico (ruta o False)


def _configurar_tesseract():
    """Apunta pytesseract al tesseract.exe aunque no esté en el PATH.

    Devuelve la ruta usada o None. También fija TESSDATA_PREFIX si el
    exe trae su carpeta tessdata al lado y la variable falta.
    """
    global _TESSERACT_OK
    if _TESSERACT_OK is not None:
        return _TESSERACT_OK or None
    try:
        import pytesseract
        import shutil
    except ImportError:
        _TESSERACT_OK = False
        return None
    exe = shutil.which("tesseract")
    if not exe:
        for cand in RUTAS_TESSERACT_WIN:
            if os.path.isfile(cand):
                exe = cand
                break
    if exe:
        try:
            pytesseract.pytesseract.tesseract_cmd = exe
        except Exception:
            pass
        try:
            tessdata = os.path.join(os.path.dirname(exe), "tessdata")
            if os.path.isdir(tessdata) and not os.environ.get("TESSDATA_PREFIX"):
                # Tesseract abre $TESSDATA_PREFIX/<lang>.traineddata, por lo
                # que debe apuntar a la carpeta tessdata en sí (no al padre).
                os.environ["TESSDATA_PREFIX"] = tessdata
        except Exception:
            pass
        _TESSERACT_OK = exe
        return exe
    _TESSERACT_OK = False
    return None


def diagnostico_ocr() -> dict:
    """Comprueba que el OCR puede funcionar en esta PC.

    Devuelve {exe, version, idiomas, test_ok, test_texto, error}.
    No necesita ningún PDF: genera una imagen de prueba.
    """
    info = {"exe": None, "version": "", "idiomas": [],
            "test_ok": False, "test_texto": "", "error": ""}
    try:
        import pytesseract
    except ImportError as e:
        info["error"] = f"pytesseract no instalado: {e}"
        return info
    exe = _configurar_tesseract()
    info["exe"] = exe
    if not exe:
        info["error"] = (
            "tesseract.exe no encontrado ni en el PATH ni en:\n"
            + "\n".join(RUTAS_TESSERACT_WIN)
            + "\n\nInstale Tesseract-OCR (https://github.com/UB-Mannheim/"
            "tesseract/wiki) y reabra la aplicación.")
        return info
    try:
        info["version"] = str(pytesseract.get_tesseract_version())
    except Exception as e:
        info["error"] = f"tesseract no responde: {e}"
        return info
    try:
        info["idiomas"] = list(pytesseract.get_languages())
    except Exception:
        pass
    try:
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (400, 100), "white")
        d = ImageDraw.Draw(img)
        d.text((20, 30), "PRUEBA 123", fill="black")
        txt = pytesseract.image_to_string(img, lang="eng")
        info["test_texto"] = txt.strip()
        info["test_ok"] = "PRUEBA" in txt.upper().replace(" ", "")
    except Exception as e:
        info["error"] = f"OCR de prueba falló: {e}"
    return info


def _idioma_tesseract() -> str:
    """'spa+eng' si spa está instalado, si no 'eng'."""
    try:
        import pytesseract
        try:
            langs = pytesseract.get_languages()
            if "spa" in langs:
                return "spa+eng" if "eng" in langs else "spa"
        except Exception:
            pass
    except Exception:
        pass
    return "eng"


def _cargar_cache() -> dict:
    try:
        if os.path.exists(ARCHIVO_CACHE):
            with open(ARCHIVO_CACHE, "r", encoding="utf-8") as fh:
                return json.load(fh)
    except Exception as e:
        logger.warning(f"[OCR] no se pudo leer caché: {e}")
    return {}


def _guardar_cache(cache: dict):
    try:
        with open(ARCHIVO_CACHE, "w", encoding="utf-8") as fh:
            json.dump(cache, fh, ensure_ascii=False)
    except Exception as e:
        logger.warning(f"[OCR] no se pudo guardar caché: {e}")


def extraer_texto_pagina(pdf_path: str, num_pagina: int, dpi: int = DPI_OCR):
    """Devuelve (texto, uso_ocr: bool) para una página (0-index)."""
    pymupdf = _import_mupdf()

    doc = pymupdf.open(pdf_path)
    try:
        if num_pagina < 0 or num_pagina >= len(doc):
            return "", False
        page = doc[num_pagina]
        try:
            texto = page.get_text("text") or ""
        except Exception:
            texto = ""
        if len(texto.strip()) >= MIN_CHARS_TEXTO_NATIVO:
            return texto, False

        # --- OCR ---
        try:
            import pytesseract
            from PIL import Image
        except ImportError as e:
            # Sin OCR disponible: devolver lo poco que haya
            logger.warning(f"[OCR] pytesseract/Pillow no disponible: {e}")
            return texto, False

        zoom = dpi / 72.0
        try:
            pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
        except TypeError:
            # API fitz antigua
            pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        try:
            texto_ocr = pytesseract.image_to_string(img, lang=_idioma_tesseract())
        except Exception as e:
            logger.warning(f"[OCR] fallo tesseract pág {num_pagina}: {e}")
            # Reintento con eng explícito
            try:
                texto_ocr = pytesseract.image_to_string(img, lang="eng")
            except Exception:
                texto_ocr = ""
        return texto_ocr, True
    finally:
        try:
            doc.close()
        except Exception:
            pass


def _ocr_pil_image(img):
    """Una sola llamada a tesseract (sin reintento doble)."""
    try:
        import pytesseract
    except ImportError as e:
        logger.warning(f"[OCR] pytesseract no disponible: {e}")
        return ""
    try:
        return pytesseract.image_to_string(img, lang=_idioma_tesseract())
    except Exception:
        try:
            return pytesseract.image_to_string(img, lang="eng")
        except Exception as e:
            logger.warning(f"[OCR] fallo tesseract: {e}")
            return ""


def _render_pagina_a_pil(page, pymupdf, dpi: int):
    """Renderiza una página PyMuPDF a PIL.Image (rápido, hilo principal)."""
    from PIL import Image
    zoom = dpi / 72.0
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
    return Image.frombytes("RGB", [pix.width, pix.height], pix.samples)


def _textos_y_flags_pdf(ruta, dpi, cache, progress_cb=None,
                        base_offset=0, total=0, debe_cancelar=None):
    """Textos de todas las páginas de un PDF en UNA sola pasada.

    - Abre el documento una sola vez (antes: una vez por página).
    - Usa caché válida si existe (búsqueda instantánea).
    - Renderiza en el hilo principal y corre tesseract en pool de
      hilos (la parte lenta, paralela).
    - Guarda lo extraído en `cache` para persistir una sola vez al final.
    Devuelve (textos, flags_ocr). Lanza CancelledError si debe_cancelar().
    """
    import time
    nombre = os.path.basename(ruta)
    try:
        mtime = os.path.getmtime(ruta)
    except Exception:
        mtime = 0

    pymupdf = _import_mupdf()
    doc = pymupdf.open(ruta)
    try:
        n = len(doc)
        ent = cache.get(nombre) if cache is not None else None
        if (ent and ent.get("mtime") == mtime and ent.get("dpi") == dpi
                and ent.get("version", 1) == CACHE_VERSION
                and isinstance(ent.get("paginas"), list)
                and len(ent["paginas"]) == n):
            return list(ent["paginas"]), list(ent.get("ocr", [False] * n))

        nativos = []
        for i in range(n):
            try:
                nativos.append(doc[i].get_text("text") or "")
            except Exception:
                nativos.append("")

        idx_ocr = [i for i, t in enumerate(nativos)
                   if len(t.strip()) < MIN_CHARS_TEXTO_NATIVO]
        textos = list(nativos)
        flags = [False] * n

        if idx_ocr:
            try:
                from PIL import Image  # noqa: F401
                import pytesseract  # noqa: F401
            except ImportError:
                logger.warning("[OCR] pytesseract/Pillow no disponible; "
                               "se usa solo texto nativo")
                idx_ocr = []

        if idx_ocr:
            imagenes = []
            for i in idx_ocr:
                if debe_cancelar is not None:
                    try:
                        if debe_cancelar():
                            raise CancelledError()
                    except CancelledError:
                        raise
                    except Exception:
                        pass
                try:
                    imagenes.append(_render_pagina_a_pil(doc[i], pymupdf, dpi))
                except Exception as e:
                    logger.warning(f"[OCR] no se pudo renderizar {nombre} p{i + 1}: {e}")
                    imagenes.append(None)
            t0 = time.time()
            with ThreadPoolExecutor(max_workers=MAX_WORKERS_OCR) as pool:
                ocrados = list(pool.map(
                    lambda im: _ocr_pil_image(im) if im is not None else "",
                    imagenes))
            logger.info(f"[OCR] {nombre}: {len(idx_ocr)} págs OCR en "
                        f"{time.time() - t0:.1f}s ({MAX_WORKERS_OCR} hilos)")
            for i, t in zip(idx_ocr, ocrados):
                textos[i] = t
                flags[i] = True

        if cache is not None:
            cache[nombre] = {"version": CACHE_VERSION, "mtime": mtime,
                             "dpi": dpi, "paginas": textos, "ocr": flags}
        return textos, flags
    finally:
        try:
            doc.close()
        except Exception:
            pass


class CancelledError(RuntimeError):
    pass


def contar_paginas(pdf_path: str) -> int:
    pymupdf = _import_mupdf()
    doc = pymupdf.open(pdf_path)
    try:
        return len(doc)
    finally:
        try:
            doc.close()
        except Exception:
            pass


def _fragmento(texto: str, inicio: int, longitud: int,
               contexto: int = CONTEXTO_FRAGMENTO) -> str:
    ini = max(0, inicio - contexto)
    fin = min(len(texto), inicio + longitud + contexto)
    frag = texto[ini:fin].replace("\n", " ").replace("\r", " ")
    frag = " ".join(frag.split())
    if ini > 0:
        frag = "..." + frag
    if fin < len(texto):
        frag = frag + "..."
    return frag


def buscar_texto_en_pdfs(texto_busqueda: str, carpeta: str | None = None,
                         dpi: int = DPI_OCR, progress_callback=None,
                         usar_cache: bool = True, debe_cancelar=None,
                         info: dict | None = None):
    """
    Busca texto_busqueda dentro de todos los PDF de pdf.

    Devuelve lista de dicts:
      {archivo, ruta, pagina (1-index), fragmento, uso_ocr}

    Si se pasa `info` (dict), se rellena con estadísticas:
      {pdfs, paginas, nativas, ocr, ocr_vacias, tesseract_exe}
    útiles para diagnosticar por qué no hubo coincidencias.

    Optimizado: una sola pasada por PDF (antes hacía OCR dos veces:
    en el loop y otra en el recacheo), documento abierto una sola vez
    y OCR en pool de hilos. La 2ª búsqueda sobre los mismos PDF es
    instantánea gracias a la caché.
    """
    if info is None:
        info = {}
    info.update({"pdfs": 0, "paginas": 0, "nativas": 0, "ocr": 0,
                 "ocr_vacias": 0, "tesseract_exe": None})
    criterio = (texto_busqueda or "").strip()
    if not criterio:
        return []
    # Fallar rápido con mensaje claro si falta la dependencia (antes
    # devolvía 0 resultados y solo quedaba un WARNING en el log).
    _import_mupdf()
    info["tesseract_exe"] = _configurar_tesseract()
    carpeta = carpeta or obtener_carpeta_pdf()
    pdfs = listar_pdfs(carpeta)
    if not pdfs:
        logger.info(f"[OCR] sin PDFs en {carpeta}")
        return []

    criterio_low = criterio.lower()
    cache = _cargar_cache() if usar_cache else {}
    resultados = []

    # Pre-contar páginas (rápido, sin OCR) para la barra de progreso.
    npags = {}
    total_paginas = 0
    for ruta in pdfs:
        try:
            npags[ruta] = contar_paginas(ruta)
            total_paginas += npags[ruta]
        except Exception as e:
            logger.warning(f"[OCR] no se pudo abrir {ruta}: {e}")
            npags[ruta] = 0

    import time
    t_global = time.time()
    procesadas = 0
    try:
        for ruta in pdfs:
            nombre = os.path.basename(ruta)
            n = npags[ruta]
            if n <= 0:
                continue

            def _prog_parcial(i, _n=n, _nombre=nombre):
                if progress_callback:
                    try:
                        progress_callback(base + i, total_paginas,
                                          f"{_nombre} pág {i}/{_n}")
                    except Exception:
                        pass

            base = procesadas
            textos, flags = _textos_y_flags_pdf(
                ruta, dpi,
                cache if usar_cache else None,
                progress_cb=_prog_parcial,
                base_offset=base, total=total_paginas,
                debe_cancelar=debe_cancelar)
            procesadas += n
            info["pdfs"] += 1
            info["paginas"] += n
            for _t, _f in zip(textos, flags):
                if _f:
                    info["ocr"] += 1
                    if not (_t or "").strip():
                        info["ocr_vacias"] += 1
                elif (_t or "").strip():
                    info["nativas"] += 1
            if progress_callback:
                try:
                    progress_callback(procesadas, total_paginas,
                                      f"{nombre} pág {n}/{n}")
                except Exception:
                    pass

            for i, texto_pag in enumerate(textos):
                if not texto_pag:
                    continue
                idx = texto_pag.lower().find(criterio_low)
                if idx != -1:
                    resultados.append({
                        "archivo": nombre,
                        "ruta": ruta,
                        "pagina": i + 1,  # 1-index para UI
                        "fragmento": _fragmento(texto_pag, idx, len(criterio)),
                        "uso_ocr": bool(flags[i]),
                    })
    except CancelledError:
        logger.info("[OCR] búsqueda cancelada por el usuario")
        return []

    if usar_cache:
        try:
            _guardar_cache(cache)
        except Exception as e:
            logger.warning(f"[OCR] no se pudo persistir caché: {e}")

    logger.info(f"[OCR] '{criterio}': {len(resultados)} coincidencias en "
                f"{time.time() - t_global:.1f}s ({total_paginas} págs)")
    return resultados


def _recachear_si_falta(pdfs, dpi, cache):
    """Compat: la caché ya se guarda en una sola pasada dentro de
    buscar_texto_en_pdfs; esta función solo completa entradas que
    falten sin repetir OCR innecesario."""
    dirty = False
    for ruta in pdfs:
        nombre = os.path.basename(ruta)
        try:
            mtime = os.path.getmtime(ruta)
        except Exception:
            continue
        ent = cache.get(nombre)
        try:
            n = contar_paginas(ruta)
        except Exception:
            continue
        if (ent and ent.get("mtime") == mtime and ent.get("dpi") == dpi
                and ent.get("version", 1) == CACHE_VERSION
                and isinstance(ent.get("paginas"), list)
                and len(ent["paginas"]) == n):
            continue
        try:
            _textos_y_flags_pdf(ruta, dpi, cache)
            dirty = True
        except CancelledError:
            break
        except Exception as e:
            logger.warning(f"[OCR] recacheo {nombre}: {e}")
            continue
    if dirty:
        _guardar_cache(cache)


def render_pagina_a_qpixmap(pdf_path: str, pagina_1index: int,
                            max_ancho: int = 900):
    """Renderiza una página a QPixmap escalada a max_ancho."""
    from PySide6.QtGui import QImage, QPixmap
    pymupdf = _import_mupdf()

    doc = pymupdf.open(pdf_path)
    try:
        idx = max(0, pagina_1index - 1)
        if idx >= len(doc):
            return None
        page = doc[idx]
        # Render a 150 dpi y escalar con Qt (equilibrio calidad/velocidad)
        zoom = 150 / 72.0
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
        fmt = QImage.Format_RGB888
        img = QImage(pix.samples, pix.width, pix.height,
                     pix.stride, fmt).copy()
        pm = QPixmap.fromImage(img)
        if pm.width() > max_ancho:
            pm = pm.scaledToWidth(max_ancho)
        return pm
    except Exception as e:
        logger.exception(f"[OCR] render error: {e}")
        return None
    finally:
        try:
            doc.close()
        except Exception:
            pass


def render_pagina_a_qimage(pdf_path: str, pagina_1index: int,
                           dpi: int = 150):
    """Renderiza una página a QImage (seguro para hilos; QPixmap no lo es).

    Devuelve una QImage independiente (copy) o None si falla.
    """
    from PySide6.QtGui import QImage
    pymupdf = _import_mupdf()
    doc = pymupdf.open(pdf_path)
    try:
        idx = max(0, pagina_1index - 1)
        if idx >= len(doc):
            return None
        page = doc[idx]
        zoom = dpi / 72.0
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
        return QImage(pix.samples, pix.width, pix.height,
                      pix.stride, QImage.Format_RGB888).copy()
    except Exception as e:
        logger.warning(f"[OCR] render qimage: {e}")
        return None
    finally:
        try:
            doc.close()
        except Exception:
            pass


# Caché en memoria de words por página: evita repetir OCR en cada clic.
# Clave: (ruta_abs, mtime, pagina, dpi) -> (boxes, uso_ocr)
# boxes: lista de (word_lower, x0, y0, x1, y1) normalizados 0..1.
_CACHE_BOXES = OrderedDict()
_CACHE_BOXES_MAX = 100
_LOCK_BOXES = threading.Lock()


def obtener_boxes_pagina(pdf_path: str, pagina_1index: int,
                         dpi: int = DPI_OCR):
    """Words + boxes normalizados de una página (nativo o vía OCR 1 sola vez).

    Devuelve (boxes, uso_ocr). Resultado cacheado en memoria.
    """
    try:
        mtime = os.path.getmtime(pdf_path)
    except Exception:
        mtime = 0
    clave = (os.path.abspath(pdf_path), mtime, int(pagina_1index), int(dpi))
    with _LOCK_BOXES:
        if clave in _CACHE_BOXES:
            try:
                _CACHE_BOXES.move_to_end(clave)
            except Exception:
                pass
            return _CACHE_BOXES[clave]

    boxes, uso_ocr = _computar_boxes_pagina(pdf_path, pagina_1index, dpi)

    with _LOCK_BOXES:
        _CACHE_BOXES[clave] = (boxes, uso_ocr)
        while len(_CACHE_BOXES) > _CACHE_BOXES_MAX:
            try:
                _CACHE_BOXES.popitem(last=False)
            except Exception:
                break
    return boxes, uso_ocr


def _computar_boxes_pagina(pdf_path: str, pagina_1index: int, dpi: int):
    pymupdf = _import_mupdf()
    doc = pymupdf.open(pdf_path)
    try:
        idx = max(0, pagina_1index - 1)
        if idx >= len(doc):
            return [], False
        page = doc[idx]
        try:
            prect = page.rect
            pw, ph = float(prect.width), float(prect.height)
        except Exception:
            pw, ph = 0, 0

        try:
            words = page.get_text("words") or []
        except Exception:
            words = []
        if words and pw > 0 and ph > 0:
            boxes = []
            for w in words:
                try:
                    txt = str(w[4] or "").strip()
                    if not txt:
                        continue
                    boxes.append((txt.lower(), w[0] / pw, w[1] / ph,
                                  w[2] / pw, w[3] / ph))
                except Exception:
                    continue
            if boxes:
                return boxes, False

        # Página escaneada: OCR con boxes (una sola vez por página).
        try:
            import pytesseract
            from PIL import Image
        except ImportError:
            return [], False
        zoom = dpi / 72.0
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        iw, ih = float(pix.width), float(pix.height)
        try:
            data = pytesseract.image_to_data(
                img, lang=_idioma_tesseract(),
                output_type=pytesseract.Output.DICT)
        except Exception:
            try:
                data = pytesseract.image_to_data(
                    img, lang="eng",
                    output_type=pytesseract.Output.DICT)
            except Exception as e:
                logger.warning(f"[OCR] image_to_data: {e}")
                return [], True
        boxes = []
        n = len(data.get("text", []))
        for i in range(n):
            try:
                txt = str(data["text"][i] or "").strip()
                if not txt:
                    continue
                try:
                    conf = float(data["conf"][i])
                except Exception:
                    conf = -1
                if conf < 0:
                    continue
            except Exception:
                continue
            try:
                l = float(data["left"][i]) / iw
                t_ = float(data["top"][i]) / ih
                r = (float(data["left"][i]) + float(data["width"][i])) / iw
                b = (float(data["top"][i]) + float(data["height"][i])) / ih
                boxes.append((txt.lower(), l, t_, r, b))
            except Exception:
                continue
        return boxes, True
    finally:
        try:
            doc.close()
        except Exception:
            pass


def obtener_rects_coincidencia(pdf_path: str, pagina_1index: int,
                               criterio: str, dpi: int = DPI_OCR):
    """Ubica el criterio dentro de la página para resaltarlo en el visor.

    Devuelve (rects_normalizados, uso_ocr). Usa boxes cacheados por
    página: el OCR costoso corre una sola vez; los clics siguientes
    solo filtran en memoria (instantáneo).
    """
    crit = (criterio or "").strip().lower()
    if not crit:
        return [], False
    tokens = [t for t in crit.split() if t]
    if not tokens:
        tokens = [crit]
    try:
        boxes, uso_ocr = obtener_boxes_pagina(pdf_path, pagina_1index, dpi)
    except Exception as e:
        logger.warning(f"[OCR] boxes: {e}")
        return [], False
    return ([b[1:] for b in boxes
             if any(t in b[0] for t in tokens)], uso_ocr)


def aplicar_resaltado_a_pixmap(pixmap, rects_norm):
    """Dibuja recuadros de coincidencia sobre el QPixmap (in-place).

    Relleno amarillo semitransparente + borde rojo. Devuelve el pixmap.
    """
    if pixmap is None or not rects_norm:
        return pixmap
    try:
        from PySide6.QtGui import QColor, QPainter, QPen
        from PySide6.QtCore import Qt
        w, h = pixmap.width(), pixmap.height()
        p = QPainter(pixmap)
        try:
            p.setPen(QPen(QColor(220, 30, 30, 230), 2))
            for (x0, y0, x1, y1) in rects_norm:
                try:
                    rx0 = max(0, int(x0 * w))
                    ry0 = max(0, int(y0 * h))
                    rx1 = min(w, int(x1 * w))
                    ry1 = min(h, int(y1 * h))
                    if rx1 <= rx0 or ry1 <= ry0:
                        continue
                    p.fillRect(rx0, ry0, rx1 - rx0, ry1 - ry0,
                               QColor(255, 225, 77, 120))
                    p.drawRect(rx0, ry0, rx1 - rx0, ry1 - ry0)
                except Exception:
                    continue
        finally:
            p.end()
    except Exception as e:
        logger.warning(f"[OCR] resaltar pixmap: {e}")
    return pixmap
