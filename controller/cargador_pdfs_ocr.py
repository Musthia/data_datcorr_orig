"""Importación de PDF a la carpeta consultada por el buscador OCR."""
from pathlib import Path
import shutil


def importar_pdfs(rutas, *, carpeta=None):
    """Copia PDFs válidos; conserva los existentes ante nombres repetidos."""
    if carpeta is None:
        from controller.buscador_ocr import preparar_carpeta_pdf
        carpeta = preparar_carpeta_pdf()
    destino_dir = Path(carpeta)
    destino_dir.mkdir(parents=True, exist_ok=True)
    importados = []
    errores = []

    for ruta in rutas:
        origen = Path(ruta)
        try:
            if origen.suffix.lower() != ".pdf":
                raise ValueError("el archivo no tiene extensión PDF")
            with origen.open("rb") as entrada:
                if entrada.read(5) != b"%PDF-":
                    raise ValueError("el archivo no contiene una cabecera PDF válida")
                entrada.seek(0)
                if origen.resolve().parent == destino_dir.resolve():
                    importados.append(origen)
                    continue
                numero = 1
                while True:
                    nombre = (origen.name if numero == 1 else
                              f"{origen.stem} ({numero}){origen.suffix}")
                    destino = destino_dir / nombre
                    try:
                        with destino.open("xb") as salida:
                            shutil.copyfileobj(entrada, salida)
                        break
                    except FileExistsError:
                        numero += 1
                    except Exception:
                        destino.unlink(missing_ok=True)
                        raise
                importados.append(destino)
        except (OSError, ValueError) as exc:
            errores.append(f"{origen.name}: {exc}")
    return importados, errores
