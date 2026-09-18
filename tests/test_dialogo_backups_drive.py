# tests/test_dialogo_backups_drive.py
"""Fase 4: DialogoBackups con sección Drive (offscreen, sin red)."""
import json
import os
import sqlite3

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QObject, QEventLoop, QTimer, Signal
from PySide6.QtWidgets import QApplication

import controller.gestionador_backups as gb
import controller.restore_backups as rb
from controller.dialogo_backups import DialogoBackups


def _app():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _esperar(condicion, timeout_ms=15000):
    _app()
    loop = QEventLoop()
    QTimer.singleShot(timeout_ms, loop.quit)
    timer = QTimer()
    timer.setInterval(50)
    timer.timeout.connect(lambda: loop.quit() if condicion() else None)
    timer.start()
    loop.exec()
    timer.stop()
    return bool(condicion())


@pytest.fixture()
def entorno(tmp_path, monkeypatch):
    _app()
    src = tmp_path / "bases_g"
    dst = tmp_path / "backups_bases"
    src.mkdir()
    dst.mkdir()
    conn = sqlite3.connect(str(src / "A.db"))
    conn.execute("CREATE TABLE t (x TEXT)")
    conn.commit()
    conn.close()
    cfg = tmp_path / "config_backups.json"
    monkeypatch.setattr(gb, "obtener_ruta_bases", lambda: str(src))
    monkeypatch.setattr(gb, "obtener_ruta_backups", lambda: str(dst))
    monkeypatch.setattr(gb, "obtener_ruta_config", lambda: str(cfg))
    monkeypatch.setattr(rb, "obtener_ruta_backups", lambda: str(dst))
    g = gb.GestorBackups()
    dlg = DialogoBackups(g)
    yield g, dlg
    try:
        for w in list(getattr(g, "_workers_backup", [])):
            try:
                w.wait(10000)
            except Exception:
                pass
        cw = getattr(dlg, "_drive_connect_worker", None)
        if cw is not None:
            try:
                cw.wait(10000)
            except Exception:
                pass
    except Exception:
        pass
    try:
        dlg.reject()
    except Exception:
        pass


class _FakeDriveService:
    drive = object()

    def __init__(self, out=None, error=None, block=None):
        self._out = out or {"nombre": "backup_x", "carpeta_id": "folder-x",
                            "archivos": [{"nombre": "A.db"}]}
        self._error = error
        self._block = block

    def subir_carpeta_backup(self, carpeta):
        if self._block is not None:
            self._block.wait(15)
        if self._error is not None:
            raise self._error
        return dict(self._out)


def test_dialogo_estado_inicial_drive(entorno):
    g, dlg = entorno
    assert dlg.chk_drive_auto.isChecked() is False
    assert "no conectado" in dlg.lbl_drive_estado.text()
    assert dlg.lbl_drive_ultimo.text().endswith("---")
    assert dlg.btn_drive_subir.isEnabled()
    assert dlg.bar_drive.isVisible() is False


def test_respaldo_local_async_desde_dialogo(entorno):
    _g, dlg = entorno
    dlg.btn_respaldar.click()
    assert _esperar(lambda: dlg.btn_respaldar.isEnabled(), timeout_ms=20000)
    assert "completado" in dlg.lbl_estado.text().lower()


def test_subida_manual_ok(entorno):
    from controller.drive_backups import DriveBackupService  # noqa
    g, dlg = entorno
    assert g.realizar_backup() is not None
    g._drive_service_factory = lambda: _FakeDriveService()
    dlg.btn_drive_subir.click()
    assert _esperar(lambda: "completa" in dlg.lbl_drive_error.text().lower(),
                    timeout_ms=20000)
    assert g.config["drive"]["ultimo_backup_drive"]["nombre"] == "backup_x"
    assert dlg.btn_drive_subir.isEnabled()
    assert dlg.bar_drive.isVisible() is False


def test_subida_manual_falla(entorno):
    from controller.drive_backups import DriveNoConectado
    g, dlg = entorno
    assert g.realizar_backup() is not None
    g._drive_service_factory = lambda: _FakeDriveService(error=DriveNoConectado("no"))
    dlg.btn_drive_subir.click()
    assert _esperar(lambda: "fallida" in dlg.lbl_drive_error.text().lower(),
                    timeout_ms=20000)
    assert dlg.btn_drive_subir.isEnabled()


def test_subida_sin_respaldo_local(entorno):
    _g, dlg = entorno
    dlg.btn_drive_subir.click()
    assert "No hay respaldo local" in dlg.lbl_drive_error.text()


def test_auto_drive_toggle_y_periodo(entorno):
    g, dlg = entorno
    dlg.chk_drive_auto.setChecked(True)
    assert g.drive_activo() is True
    dlg.spin_drive_periodo.setValue(10)
    assert g.periodo_drive() == 10
    dlg.chk_drive_auto.setChecked(False)
    assert g.drive_activo() is False


def test_conectar_drive_con_fake(entorno, monkeypatch):
    import controller.workers_backups as wb

    class FakeConnect(QObject):
        terminado = Signal(str)
        fallido = Signal(str)
        finished = Signal()
        url_lista = Signal(str)

        EMIT_URL = True

        def setParent(self, _p):
            pass

        def start(self):
            if self.EMIT_URL:
                QTimer.singleShot(0, lambda: self.url_lista.emit("https://ejemplo/auth"))
            # terminado con delay para poder observar el estado intermedio (URL visible)
            QTimer.singleShot(400, lambda: (self.terminado.emit("test@x.com"),
                                           self.finished.emit()))

    monkeypatch.setattr(wb, "DriveConnectWorker", FakeConnect)
    g, dlg = entorno
    # Nota: el diálogo nunca se muestra en offscreen, así que isVisible()
    # siempre es False; se verifica el flag explícito con isHidden().
    assert not dlg.lbl_drive_guia.isHidden()
    dlg.btn_drive_conectar.click()
    assert _esperar(lambda: not dlg.contenedor_drive_url.isHidden())
    assert dlg.edit_drive_url.text() == "https://ejemplo/auth"
    # abrir/copiar no deben fallar
    dlg.btn_drive_abrir_url.click()
    dlg.btn_drive_copiar_url.click()
    assert _esperar(lambda: "conectado" in dlg.lbl_drive_estado.text().lower())
    assert "test@x.com" in dlg.lbl_drive_cuenta.text()
    assert g.drive_cuenta() == "test@x.com"
    # guía oculta al conectar, URL oculta al completar
    assert dlg.lbl_drive_guia.isHidden()
    assert dlg.contenedor_drive_url.isHidden()


def test_desconectar_drive(entorno):
    g, dlg = entorno
    g.set_drive_cuenta("a@b.c")
    dlg._actualizar_drive_estado()
    assert "conectado" in dlg.lbl_drive_estado.text()
    dlg.btn_drive_desconectar.click()
    assert "no conectado" in dlg.lbl_drive_estado.text()
    assert g.drive_cuenta() is None


def test_cerrar_con_subida_activa_no_rompe(entorno):
    import threading
    g, dlg = entorno
    assert g.realizar_backup() is not None
    bloq = threading.Event()
    g._drive_service_factory = lambda: _FakeDriveService(block=bloq)
    dlg.btn_drive_subir.click()
    assert _esperar(lambda: g._subida_drive_en_curso)
    dlg.reject()  # cerrar con worker activo
    bloq.set()
    ok = []
    g.backup_drive_completado.connect(lambda _o: ok.append(True))
    assert _esperar(lambda: len(ok) == 1, timeout_ms=20000)
    _app().processEvents()
    assert g.config["drive"]["ultimo_backup_drive"]["nombre"] == "backup_x"


def test_connect_worker_emite_url():
    from controller.workers_backups import DriveConnectWorker

    class FakeSvc:
        drive = None

        def __init__(self):
            self.cb = None

        def conectar(self, on_auth_url=None):
            self.cb = on_auth_url
            if on_auth_url is not None:
                on_auth_url("https://auth/url")
            self.drive = object()

        def obtener_email(self):
            return "u@x.com"

    urls, mails = [], []
    w = DriveConnectWorker(factory=FakeSvc)
    w.url_lista.connect(urls.append)
    w.terminado.connect(mails.append)
    w.start()
    assert _esperar(lambda: bool(mails), timeout_ms=10000)
    w.wait(5000)
    assert urls == ["https://auth/url"]
    assert mails == ["u@x.com"]
