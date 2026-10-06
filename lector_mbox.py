# -*- coding: utf-8 -*-
"""Lógica de lectura eficiente de archivos mbox grandes.

Estrategia:
1. Indexado rápido por offsets: se escanean los separadores `From ` (línea
   mbox `From_`) sin parsear los mensajes. Esto evita cargar 5 GB en RAM.
2. Lectura perezosa: para la lista solo se leen las CABECERAS (hasta la
   primera línea en blanco). El cuerpo/adjuntos solo se parsea del mensaje
   seleccionado.

Compatible con exports de Gmail / Google Takeout (cabecera X-Gmail-Labels).
"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass, field
from datetime import datetime
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses, parsedate_to_datetime


CHUNK_SIZE = 8 * 1024 * 1024  # 8 MB por lectura durante el indexado
HEADER_PARSER = BytesParser(policy=policy.default)

# Tipos/extensiones que se previsualizan como imagen.
TIPOS_IMAGEN = {
    "image/jpeg", "image/png", "image/gif", "image/bmp", "image/x-ms-bmp",
    "image/webp", "image/tiff", "image/x-tiff",
}
EXTENSIONES_IMAGEN = (
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff",
)
MAX_PAGINAS_PDF_VISTA = 5


def _decode_labels(raw: str | None) -> list[str]:
    """Normaliza X-Gmail-Labels en lista. Ej: 'Recibidos,No_leídos' -> [...]"""
    if not raw:
        return []
    # La cabecera ya viene decodificada por email.policy.default (str).
    # Puede traer comillas o espacios: 'Chat, "Categoría: Personal"'
    parts = [p.strip().strip('"').strip("'") for p in raw.split(",")]
    return [p for p in parts if p]


def _clean_address(value: str | None) -> str:
    if not value:
        return ""
    addrs = getaddresses([value])
    if not addrs:
        return value[:120]
    # Muestra "Nombre <mail>" del primero + "+N más" si hay varios.
    first_name, first_mail = addrs[0]
    shown = first_mail or first_name
    if first_name and first_mail:
        shown = f"{first_name} <{first_mail}>"
    if len(addrs) > 1:
        shown += f" (+{len(addrs) - 1})"
    return shown


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return parsedate_to_datetime(value)
    except Exception:
        return None


@dataclass
class ResumenCorreo:
    index: int
    de: str = ""
    para: str = ""
    asunto: str = "(sin asunto)"
    fecha_str: str = ""
    fecha: datetime | None = None
    etiquetas: list[str] = field(default_factory=list)
    snippet: str = ""


class LectorMbox:
    """Acceso aleatorio a un .mbox mediante tabla de offsets."""

    def __init__(self, ruta: str):
        self.ruta = ruta
        self.offsets: list[int] = []
        self._tamano = os.path.getsize(ruta) if os.path.exists(ruta) else 0

    def __len__(self) -> int:
        return len(self.offsets)

    @property
    def tamano_bytes(self) -> int:
        return self._tamano

    # ------------------------------------------------------------------
    # 1) Indexado
    # ------------------------------------------------------------------
    def indexar(self, callback_progreso=None, cancelar=None) -> list[int]:
        """Escanea el archivo y guarda el offset de cada mensaje.

        callback_progreso(leidos_bytes, totales_bytes)
        cancelar() -> bool para abortar.
        """
        offsets: list[int] = []
        total = self._tamano
        leidos = 0
        resto = b""  # cola del chunk anterior para detectar '\nFrom ' partido
        offset_base = 0  # offset en archivo del inicio del chunk actual
        # Estrictamente crecientes: un '\nFrom ' dentro de los últimos
        # 512 bytes de un chunk se vería en dos iteraciones seguidas.
        ultimo = -1

        with open(self.ruta, "rb") as f:
            # El primer mensaje empieza en 0 si el archivo arranca con 'From '
            inicio = f.read(5)
            if inicio.startswith(b"From "):
                offsets.append(0)
                ultimo = 0
            f.seek(0)

            while True:
                if cancelar and cancelar():
                    break
                chunk = f.read(CHUNK_SIZE)
                if not chunk:
                    break
                buf = resto + chunk
                # Buscar '\nFrom ' dentro del buffer combinado.
                # El offset real = offset_base - len(resto) + pos
                pos = 0
                while True:
                    idx = buf.find(b"\nFrom ", pos)
                    if idx == -1:
                        break
                    real = offset_base - len(resto) + idx + 1  # +1 salta el '\n'
                    # Evitar duplicar el offset 0 y solapados entre chunks
                    if real != 0 and real > ultimo:
                        offsets.append(real)
                        ultimo = real
                    pos = idx + 6
                leidos += len(chunk)
                if callback_progreso:
                    callback_progreso(leidos, total)
                # Guardar cola (máx. longitud de una línea 'From_...', 300 basta)
                resto = buf[-512:] if len(buf) > 512 else buf
                offset_base += len(chunk)

        self.offsets = offsets
        return offsets

    # ------------------------------------------------------------------
    # 2) Lectura perezosa
    # ------------------------------------------------------------------
    def _rango(self, index: int) -> tuple[int, int]:
        ini = self.offsets[index]
        fin = self.offsets[index + 1] if index + 1 < len(self.offsets) else self._tamano
        return ini, fin

    def leer_cabeceras_raw(self, index: int, max_bytes: int = 128 * 1024) -> bytes:
        """Lee solo las cabeceras (hasta línea en blanco) del mensaje `index`."""
        ini, fin = self._rango(index)
        limite = min(fin, ini + max_bytes)
        with open(self.ruta, "rb") as f:
            f.seek(ini)
            # Saltar la línea 'From_...' (no es cabecera RFC)
            f.readline()
            cab = bytearray()
            while f.tell() < limite:
                linea = f.readline()
                if not linea:
                    break
                cab += linea
                # Fin de cabeceras: línea en blanco ('\n', '\r\n')
                if linea in (b"\n", b"\r\n"):
                    break
                # Seguridad: si ya leímos suficiente y no hay fin, cortar
                if len(cab) > max_bytes:
                    break
        return bytes(cab)

    def leer_mensaje_completo_raw(self, index: int) -> bytes:
        """Lee el mensaje completo (sin la línea 'From_') como bytes."""
        ini, fin = self._rango(index)
        with open(self.ruta, "rb") as f:
            f.seek(ini)
            f.readline()  # descarta 'From ...'
            return f.read(fin - f.tell())

    def resumen(self, index: int) -> ResumenCorreo:
        raw = self.leer_cabeceras_raw(index)
        # Añadir '\n' final para que el parser no falle si se cortó justo
        msg = HEADER_PARSER.parsebytes(raw + b"\n")
        asunto = (msg.get("Subject") or "(sin asunto)").strip()
        de_raw = str(msg.get("From") or "")
        para_raw = str(msg.get("To") or "")
        fecha_raw = str(msg.get("Date") or "")
        fecha = _parse_date(fecha_raw)
        etiquetas = _decode_labels(str(msg.get("X-Gmail-Labels") or "") or None)
        return ResumenCorreo(
            index=index,
            de=_clean_address(de_raw),
            para=_clean_address(para_raw),
            asunto=asunto if asunto else "(sin asunto)",
            fecha_str=fecha_raw,
            fecha=fecha,
            etiquetas=etiquetas,
        )

    def mensaje(self, index: int):
        """Devuelve el EmailMessage completo del índice dado."""
        raw = self.leer_mensaje_completo_raw(index)
        return HEADER_PARSER.parsebytes(raw)

    # ------------------------------------------------------------------
    # 3) Cuerpo y adjuntos
    # ------------------------------------------------------------------
    @staticmethod
    def cuerpo(msg) -> tuple[str, str, str]:
        """Retorna (texto_plano, html, Advertencia). Solo el mejor candidato."""
        plano, html = "", ""
        if msg.is_multipart():
            for part in msg.walk():
                if part.is_multipart():
                    continue
                ctype = part.get_content_type()
                disp = (part.get_content_disposition() or "").lower()
                if disp == "attachment":
                    continue
                try:
                    texto = part.get_content()
                except Exception:
                    continue
                if not isinstance(texto, str):
                    continue
                if ctype == "text/plain" and not plano:
                    plano = texto
                elif ctype == "text/html" and not html:
                    html = texto
        else:
            try:
                texto = msg.get_content()
                if isinstance(texto, str):
                    if msg.get_content_type() == "text/html":
                        html = texto
                    else:
                        plano = texto
            except Exception:
                plano = ""
        # Recortar mensajes gigantes para la vista previa
        LIMITE = 500_000
        aviso = ""
        if len(plano) > LIMITE:
            plano = plano[:LIMITE]
            aviso = f" (texto recortado a {LIMITE} caracteres)"
        if len(html) > LIMITE:
            html = html[:LIMITE]
            aviso = f" (HTML recortado a {LIMITE} caracteres)"
        return plano, html, aviso

    @staticmethod
    def adjuntos(msg) -> list[dict]:
        """Lista dicts {nombre, tipo, tamano} sin cargar todo en RAM dos veces."""
        info = []
        if not msg.is_multipart():
            return info
        for part in msg.iter_attachments():
            nombre = part.get_filename() or "(sin nombre)"
            ctype = part.get_content_type()
            try:
                payload = part.get_content()
                tam = len(payload) if isinstance(payload, (bytes, str)) else 0
            except Exception:
                tam = 0
            info.append({"nombre": nombre, "tipo": ctype, "tamano": tam, "part": part})
        return info

    @staticmethod
    def _es_imagen(nombre: str, ctype: str) -> bool:
        return (ctype or "").lower() in TIPOS_IMAGEN or \
            (nombre or "").lower().endswith(EXTENSIONES_IMAGEN)

    @staticmethod
    def paginas_pdf_como_imagen(payload: bytes, max_paginas: int = MAX_PAGINAS_PDF_VISTA,
                                dpi: int = 100) -> list:
        """Renderiza páginas de un PDF a PNG (bytes). [(nro, png, w, h)]."""
        try:
            import pymupdf
        except ImportError:
            return []
        out = []
        try:
            doc = pymupdf.open(stream=bytes(payload), filetype="pdf")
            try:
                for i, page in enumerate(doc):
                    if i >= max_paginas:
                        break
                    zoom = dpi / 72.0
                    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
                    out.append((i + 1, pix.tobytes("png"),
                                pix.width, pix.height))
            finally:
                doc.close()
        except Exception:
            pass
        return out

    @staticmethod
    def imagenes(msg, max_paginas_pdf: int = MAX_PAGINAS_PDF_VISTA) -> list:
        """Imágenes del correo para previsualizar (sin descargar).

        Incluye: adjuntos de imagen, imágenes inline del cuerpo (cid:)
        y páginas de PDF adjuntos (renderizadas). Deduplica por hash.
        Cada dict: {nombre, tipo, datos, origen, pagina, paginas_total}.
        origen: 'adjunto' | 'cuerpo' | 'pdf'.
        """
        out: list = []
        vistos: set = set()

        def _agregar(nombre, tipo, datos, origen, pagina=None,
                     paginas_total=None):
            if not isinstance(datos, (bytes, bytearray)) or not datos:
                return
            datos = bytes(datos)
            h = hashlib.sha256(datos).hexdigest()
            if h in vistos:
                return
            vistos.add(h)
            out.append({
                "nombre": nombre or "imagen",
                "tipo": tipo or "",
                "datos": datos,
                "origen": origen,
                "pagina": pagina,
                "paginas_total": paginas_total,
            })

        try:
            partes = list(msg.walk()) if msg.is_multipart() else [msg]
        except Exception:
            return out
        for part in partes:
            try:
                if part.is_multipart():
                    continue
                ctype = (part.get_content_type() or "").lower()
                nombre = part.get_filename() or ""
                try:
                    disp = (part.get_content_disposition() or "").lower()
                except Exception:
                    disp = ""
                if LectorMbox._es_imagen(nombre, ctype):
                    try:
                        data = part.get_content()
                    except Exception:
                        continue
                    if isinstance(data, str):
                        continue  # imagen corrupta/como texto: omitir
                    _agregar(nombre or f"imagen.{ctype.split('/')[-1]}",
                             ctype, data,
                             "adjunto" if disp == "attachment" else "cuerpo")
                elif ctype == "application/pdf" or \
                        nombre.lower().endswith(".pdf"):
                    try:
                        data = part.get_content()
                    except Exception:
                        continue
                    if not isinstance(data, (bytes, bytearray)):
                        continue
                    pags = LectorMbox.paginas_pdf_como_imagen(bytes(data),
                                                             max_paginas_pdf)
                    total = None
                    try:
                        import pymupdf
                        d = pymupdf.open(stream=bytes(data), filetype="pdf")
                        total = len(d)
                        d.close()
                    except Exception:
                        total = None
                    for nro, png, _w, _h in pags:
                        _agregar(f"{nombre or 'documento.pdf'} p{nro}",
                                 "image/png", png, "pdf", nro, total)
            except Exception:
                continue
        return out

    @staticmethod
    def guardar_adjunto(part, carpeta_destino: str) -> str:
        nombre = part.get_filename() or "adjunto.bin"
        # Evitar path traversal
        nombre = re.sub(r'[\\/:*?"<>|]', "_", os.path.basename(nombre))
        destino = os.path.join(carpeta_destino, nombre)
        base, ext = os.path.splitext(destino)
        n = 1
        while os.path.exists(destino):
            n += 1
            destino = f"{base} ({n}){ext}"
        data = part.get_content()
        modo = "wb" if isinstance(data, bytes) else "w"
        with open(destino, modo, encoding=None if isinstance(data, bytes) else "utf-8") as fh:
            fh.write(data)
        return destino


class CanceladoError(RuntimeError):
    pass


# Etiquetas consideradas "basura" (insensible a mayúsculas).
ETIQUETAS_BASURA = {
    "spam", "correo no deseado", "no deseado",
    "trash", "papelera", "borrados", "eliminados", "eliminado",
}


def es_basura(etiquetas) -> bool:
    """True si alguna etiqueta del mensaje es de spam/papelera."""
    for e in (etiquetas or []):
        if str(e).strip().lower() in ETIQUETAS_BASURA:
            return True
    return False


def _backup_libre(ruta: str, sufijo: str = ".bak") -> str:
    """Nombre de backup que no exista: ruta.bak, ruta.bak.1, ..."""
    cand = ruta + sufijo
    n = 1
    while os.path.exists(cand):
        cand = f"{ruta}{sufijo}.{n}"
        n += 1
    return cand


def compactar_mbox(ruta: str, excluir: set[int],
                   callback_progreso=None, cancelar=None,
                   con_backup: bool = True) -> dict:
    """Elimina físicamente mensajes reescribiendo el mbox (streaming).

    excluir: índices (posición en offsets) a eliminar.
    - Copia por rangos a un temporal (sin cargar el archivo en RAM).
    - Backup por RENOMBRE (instantáneo, sin duplicar GB en disco).
    - Si cancelar() es True se aborta y el original queda intacto.

    Devuelve dict {eliminados, restantes, backup, ruta}.
    Lanza CanceladoError si se cancela.
    """
    excluir = {int(i) for i in (excluir or set())}
    lector = LectorMbox(ruta)
    lector.indexar(cancelar=cancelar)
    total = len(lector)
    excluir = {i for i in excluir if 0 <= i < total}
    if not excluir:
        return {"eliminados": 0, "restantes": total,
                "backup": None, "ruta": ruta}

    carpeta = os.path.dirname(os.path.abspath(ruta))
    temporal = os.path.join(carpeta, os.path.basename(ruta) + ".tmp-compact")
    if os.path.exists(temporal):
        os.remove(temporal)

    copiados = 0
    try:
        with open(ruta, "rb") as fin, open(temporal, "wb") as fout:
            for i in range(total):
                if cancelar and cancelar():
                    raise CanceladoError("Compactación cancelada.")
                ini = lector.offsets[i]
                fin_off = lector.offsets[i + 1] \
                    if i + 1 < total else lector.tamano_bytes
                if i in excluir:
                    if callback_progreso:
                        callback_progreso(fin_off, lector.tamano_bytes)
                    continue
                fin.seek(ini)
                resto = fin_off - ini
                while resto > 0:
                    trozo = fin.read(min(CHUNK_SIZE, resto))
                    if not trozo:
                        break
                    fout.write(trozo)
                    resto -= len(trozo)
                copiados += 1
                if callback_progreso:
                    callback_progreso(fin_off, lector.tamano_bytes)
            fout.flush()
            try:
                os.fsync(fout.fileno())
            except Exception:
                pass
    except Exception:
        try:
            if os.path.exists(temporal):
                os.remove(temporal)
        except Exception:
            pass
        raise

    backup = None
    if con_backup:
        backup = _backup_libre(ruta)
        os.rename(ruta, backup)  # instantáneo: mismo disco
    else:
        try:
            os.remove(ruta)
        except FileNotFoundError:
            pass
    os.rename(temporal, ruta)  # instantáneo: mismo disco

    return {"eliminados": len(excluir), "restantes": copiados,
            "backup": backup, "ruta": ruta}
