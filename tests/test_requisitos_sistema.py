import sys
from types import SimpleNamespace

import pytest

from controller import requisitos_sistema as req


def test_busca_instalador_en_carpeta_de_la_app(tmp_path):
    carpeta = tmp_path / "requerimientos"
    carpeta.mkdir()
    antiguo = carpeta / "tesseract-ocr-w64-setup-5.5.1.exe"
    nuevo = carpeta / "tesseract-ocr-w64-setup-5.5.3.20260724.exe"
    antiguo.write_bytes(b"anterior")
    nuevo.write_bytes(b"actual")
    (carpeta / "otro.exe").write_bytes(b"no")

    assert req.buscar_instalador("tesseract", carpeta=carpeta) == nuevo
    assert req.buscar_instalador("access", carpeta=carpeta) is None


def test_copia_a_equipo_local_antes_de_ejecutar(tmp_path):
    carpeta = tmp_path / "red" / "requerimientos"
    carpeta.mkdir(parents=True)
    instalador = carpeta / "accessdatabaseengine_X64.exe"
    instalador.write_bytes(b"ejemplo")
    locales = tmp_path / "equipo_local"
    lanzados = []

    destino = req.instalar(
        "access", carpeta=carpeta, destino_local=locales,
        lanzar=lambda ruta: lanzados.append(ruta),
    )

    assert destino == locales / instalador.name
    assert destino.read_bytes() == instalador.read_bytes()
    assert lanzados == [destino]


def test_no_instala_si_falta_archivo(tmp_path):
    with pytest.raises(FileNotFoundError):
        req.instalar("tesseract", carpeta=tmp_path,
                     destino_local=tmp_path / "local",
                     lanzar=lambda _: pytest.fail("No debe ejecutarse"))


def test_requisito_access_no_se_considera_instalado_fuera_de_windows(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    assert not req.instalado("access")


def test_ocr_ofrece_instalacion_solo_si_se_necesita(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from controller import buscador_ocr
    from ventana_principal import VentanaPrincipal

    pdf = tmp_path / "archivo.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")
    instalador = tmp_path / "tesseract-ocr-w64-setup-5.5.3.exe"
    instalador.write_bytes(b"simulado")
    monkeypatch.setattr(buscador_ocr, "obtener_carpeta_pdf", lambda: str(tmp_path))
    monkeypatch.setattr(buscador_ocr, "listar_pdfs", lambda _: [str(pdf)])
    monkeypatch.setattr(buscador_ocr, "diagnostico_ocr",
                        lambda: {"exe": None, "error": "No se encontró Tesseract"})
    monkeypatch.setattr(req, "buscar_instalador", lambda _: instalador)
    lanzados = []
    monkeypatch.setattr(req, "instalar", lambda nombre: lanzados.append(nombre))
    monkeypatch.setattr(QMessageBox, "question",
                        lambda *args: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)

    VentanaPrincipal._buscar_por_ocr(
        SimpleNamespace(_entry_buscar_ocr=SimpleNamespace(text=lambda: "ejemplo"))
    )

    assert lanzados == ["tesseract"]
