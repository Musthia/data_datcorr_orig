from types import SimpleNamespace

from controller.cargador_pdfs_ocr import importar_pdfs
from controller.buscador_ocr import listar_pdfs


def test_importa_varios_pdfs_sin_sobrescribir(tmp_path):
    origenes = tmp_path / "origenes"
    origenes.mkdir()
    primero = origenes / "documento.pdf"
    primero.write_bytes(b"%PDF-1.4\nprimero")
    segundo = origenes / "otro.PDF"
    segundo.write_bytes(b"%PDF-1.7\nsegundo")
    destino = tmp_path / "pdf"

    importados, errores = importar_pdfs([primero, segundo, primero], carpeta=destino)

    assert errores == []
    assert [ruta.name for ruta in importados] == [
        "documento.pdf", "otro.PDF", "documento (2).pdf"
    ]
    assert [ruta.read_bytes() for ruta in importados] == [
        primero.read_bytes(), segundo.read_bytes(), primero.read_bytes()
    ]
    assert set(listar_pdfs(str(destino))) == {str(ruta) for ruta in importados}


def test_rechaza_archivos_que_no_son_pdf(tmp_path):
    falso = tmp_path / "falso.pdf"
    falso.write_text("no es un PDF")
    texto = tmp_path / "texto.txt"
    texto.write_bytes(b"%PDF-1.7")

    importados, errores = importar_pdfs(
        [falso, texto], carpeta=tmp_path / "pdf"
    )

    assert importados == []
    assert len(errores) == 2
    assert listar_pdfs(str(tmp_path / "pdf")) == []


def test_carpeta_pdf_en_ejecutable_empaquetado(tmp_path, monkeypatch):
    from controller import buscador_ocr

    monkeypatch.setattr(buscador_ocr.sys, "frozen", True, raising=False)
    monkeypatch.setattr(buscador_ocr.sys, "executable", str(tmp_path / "datcorr.exe"))
    assert buscador_ocr.ruta_carpeta_pdf() == str(tmp_path / "pdf")


def test_conserva_pdfs_y_cache_de_carpeta_anterior(tmp_path, monkeypatch):
    from controller import buscador_ocr

    anterior = tmp_path / "pdf_email"
    anterior.mkdir()
    (anterior / "archivo.pdf").write_bytes(b"%PDF-1.4\ncontenido")
    (anterior / ".cache_ocr.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(buscador_ocr, "ruta_carpeta_pdf",
                        lambda: str(tmp_path / "pdf"))

    assert buscador_ocr.obtener_carpeta_pdf() == str(tmp_path / "pdf")
    assert (tmp_path / "pdf" / "archivo.pdf").is_file()
    assert (tmp_path / "pdf" / ".cache_ocr.json").is_file()
    assert not anterior.exists()


def test_carga_migra_carpeta_anterior_antes_de_copiar(tmp_path, monkeypatch):
    from controller import buscador_ocr

    anterior = tmp_path / "pdf_email"
    anterior.mkdir()
    (anterior / "existente.pdf").write_bytes(b"%PDF-1.4\nanterior")
    nuevo = tmp_path / "nuevo.pdf"
    nuevo.write_bytes(b"%PDF-1.4\nnuevo")
    monkeypatch.setattr(buscador_ocr, "ruta_carpeta_pdf",
                        lambda: str(tmp_path / "pdf"))

    importados, errores = importar_pdfs([nuevo])

    assert errores == []
    assert importados == [tmp_path / "pdf" / "nuevo.pdf"]
    assert (tmp_path / "pdf" / "existente.pdf").is_file()


def test_boton_carga_y_cancela_sin_copiar(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog, QMessageBox
    from ventana_principal import VentanaPrincipal
    from controller import buscador_ocr, auditoria_actividad

    origen = tmp_path / "archivo.pdf"
    origen.write_bytes(b"%PDF-1.4\ncontenido")
    destino = tmp_path / "pdf"
    avisos = []
    eventos = []
    monkeypatch.setattr(buscador_ocr, "ruta_carpeta_pdf", lambda: str(destino))
    monkeypatch.setattr(
        auditoria_actividad, "registrar_evento_seguro",
        lambda *args, **kwargs: eventos.append((args, kwargs)),
    )
    monkeypatch.setattr(
        QMessageBox, "information", lambda *args: avisos.append(args)
    )
    monkeypatch.setattr(
        QFileDialog, "getOpenFileNames", lambda *args: ([str(origen)], "")
    )
    VentanaPrincipal.cargar_pdfs_ocr(SimpleNamespace())
    assert (destino / origen.name).read_bytes() == origen.read_bytes()
    assert len(avisos) == len(eventos) == 1

    monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *args: ([], ""))
    VentanaPrincipal.cargar_pdfs_ocr(SimpleNamespace())
    assert len(avisos) == len(eventos) == 1
