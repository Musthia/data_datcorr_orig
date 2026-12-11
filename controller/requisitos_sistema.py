"""Requisitos externos opcionales instalados en cada PC cliente, no en la red."""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import sys
import tempfile


@dataclass(frozen=True)
class Requisito:
    nombre: str
    patron_instalador: str
    uso: str


# Extender el catálogo sólo cuando una función de la app utilice el recurso.
REQUISITOS = {
    "tesseract": Requisito(
        "Tesseract OCR", "tesseract-ocr-w64-setup-*.exe",
        "OCR de PDF escaneados",
    ),
    "access": Requisito(
        "Microsoft Access Database Engine", "accessdatabaseengine_X64.exe",
        "Conexiones Access (no utilizadas actualmente)",
    ),
}


def carpeta_requerimientos() -> Path:
    from utils import _base_dir
    return _base_dir() / "requerimientos"


def buscar_instalador(requisito: str, *, carpeta=None) -> Path | None:
    recurso = REQUISITOS[requisito]
    raiz = Path(carpeta) if carpeta is not None else carpeta_requerimientos()
    if not raiz.is_dir():
        return None
    archivos = sorted(
        (p for p in raiz.glob(recurso.patron_instalador) if p.is_file()),
        reverse=True,
    )
    return archivos[0] if archivos else None


def instalado(requisito: str) -> bool:
    if requisito == "tesseract":
        from controller import buscador_ocr
        # Evita confundir "instalado" con "encontrado": el diagnóstico verifica
        # que el ejecutable realmente responde.
        return bool(buscador_ocr.diagnostico_ocr().get("version"))
    if requisito == "access":
        if sys.platform != "win32":
            return False
        import winreg
        for version in ("16.0", "12.0"):
            try:
                with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT,
                                    rf"Microsoft.ACE.OLEDB.{version}\CLSID"):
                    return True
            except OSError:
                continue
        return False
    raise KeyError(requisito)


def _lanzar_instalador(ruta: Path):
    """Solicita elevación en la PC que ejecuta la aplicación (UAC)."""
    if sys.platform != "win32":
        raise OSError("La instalación automática sólo está disponible en Windows.")
    import ctypes
    resultado = ctypes.windll.shell32.ShellExecuteW(
        None, "runas", str(ruta), None, None, 1
    )
    if resultado <= 32:
        raise OSError(f"No se inició el instalador (código {resultado}).")


def instalar(requisito: str, *, carpeta=None, destino_local=None, lanzar=None) -> Path:
    """Tras confirmación externa, copia el instalador de red y lo abre localmente.

    No se ejecuta al inicio ni en el servidor. El instalador interactivo puede
    requerir UAC; su finalización se comprueba en el siguiente uso de la función.
    """
    origen = buscar_instalador(requisito, carpeta=carpeta)
    if origen is None:
        raise FileNotFoundError(
            f"No se encontró el instalador de {REQUISITOS[requisito].nombre} "
            f"en {Path(carpeta) if carpeta is not None else carpeta_requerimientos()}."
        )
    destino_dir = (Path(destino_local) if destino_local is not None else
                   Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir())
                   / "DATCORR" / "instaladores")
    destino_dir.mkdir(parents=True, exist_ok=True)
    destino = destino_dir / origen.name
    if origen.resolve() != destino.resolve():
        shutil.copy2(origen, destino)
    (lanzar or _lanzar_instalador)(destino)
    return destino
