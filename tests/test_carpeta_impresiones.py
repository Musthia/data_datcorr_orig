from types import SimpleNamespace
from pathlib import Path

from ventana_principal import VentanaPrincipal


def test_abrir_carpeta_impresiones_usa_la_ruta_del_gestor(tmp_path, monkeypatch):
    from PySide6.QtGui import QDesktopServices

    carpeta = tmp_path / "impresiones"
    urls = []
    monkeypatch.setattr(
        QDesktopServices, "openUrl",
        lambda url: urls.append(url.toLocalFile()) or True,
    )
    ventana = SimpleNamespace(gestor_planillas=SimpleNamespace(carpeta=carpeta))

    VentanaPrincipal.abrir_carpeta_impresiones(ventana)

    assert carpeta.is_dir()
    assert [Path(url) for url in urls] == [carpeta]
