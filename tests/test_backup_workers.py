# tests/test_backup_workers.py
"""Fase 3: workers async + scheduler Drive (mocks, sin red)."""
import os
import sqlite3

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

import controller.gestionador_backups as gb
import controller.restore_backups as rb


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
    src = tmp_path / "bases_g"
    dst = tmp_path / "backups_bases"
    src.mkdir()
    dst.mkdir()
    for n in ("A.db", "B.db"):
        conn = sqlite3.connect(str(src / n))
        conn.execute("CREATE TABLE t (x TEXT)")
        conn.execute("INSERT INTO t VALUES ('v')")
        conn.commit()
        conn.close()
    cfg = tmp_path / "config_backups.json"
    monkeypatch.setattr(gb, "obtener_ruta_bases", lambda: str(src))
    monkeypatch.setattr(gb, "obtener_ruta_backups", lambda: str(dst))
    monkeypatch.setattr(gb, "obtener_ruta_config", lambda: str(cfg))
    monkeypatch.setattr(rb, "obtener_ruta_backups", lambda: str(dst))
    g = gb.GestorBackups()
    yield g, src, dst, cfg
    # Drenar workers: el slot de terminado corre antes de que el hilo salga
    # de run(); destruir el gestor en ese hueco crashea ("destroyed while
    # running"). Lo mismo debe hacerse al cerrar la app real.
    try:
        g.esperar_workers()
    except Exception:
        pass
    _app().processEvents()


class _FakeDriveService:
    drive = object()

    def __init__(self, out=None, error=None, block=None):
        self._out = out or {"nombre": "backup_x", "carpeta_id": "folder-x",
                            "archivos": [{"nombre": "A.db"}]}
        self._error = error
        self._block = block
        self.llamados = 0

    def subir_carpeta_backup(self, carpeta):
        self.llamados += 1
        if self._block is not None:
            self._block.wait(15)
        if self._error is not None:
            raise self._error
        return dict(self._out)


def test_async_local_ok(entorno):
    g, _src, dst, cfg = entorno
    eventos = []
    g.backup_completado.connect(lambda i: eventos.append(("ok", i)))
    g.backup_fallido.connect(lambda m: eventos.append(("fail", m)))
    assert g.realizar_backup_async() is True
    assert _esperar(lambda: len(eventos) == 1)
    assert eventos[0][0] == "ok"
    info = eventos[0][1]
    assert info["bases"] == 2
    assert sorted(os.listdir(info["carpeta"])) == ["A.db", "B.db"]
    assert g.config["ultimo_backup"]["bases"] == 2
    assert not os.path.exists(str(cfg) + ".tmp")


def test_sync_sigue_funcionando(entorno):
    g, _src, _dst, _cfg = entorno
    eventos = []
    g.backup_completado.connect(lambda i: eventos.append(i))
    info = g.realizar_backup()
    assert info is not None and info["bases"] == 2
    assert len(eventos) == 1


def test_drive_manual_ok(entorno):
    g, _src, _dst, _cfg = entorno
    g.realizar_backup()  # genera último respaldo local
    g._drive_service_factory = lambda: _FakeDriveService()
    eventos = []
    g.backup_drive_completado.connect(lambda o: eventos.append(("ok", o)))
    g.backup_drive_fallido.connect(lambda m: eventos.append(("fail", m)))
    assert g.subir_ultimo_a_drive_async(manual=True) is True
    assert _esperar(lambda: len(eventos) == 1)
    assert eventos[0][0] == "ok"
    ult = g.config["drive"]["ultimo_backup_drive"]
    assert ult["nombre"] == "backup_x" and g.config["drive"]["carpeta_id"] == "folder-x"


def test_drive_falla_no_invalida_local(entorno):
    from controller.drive_backups import DriveNoConectado
    g, _src, _dst, _cfg = entorno
    info = g.realizar_backup()
    assert info is not None
    g._drive_service_factory = lambda: _FakeDriveService(error=DriveNoConectado("x"))
    eventos = []
    g.backup_drive_fallido.connect(lambda m: eventos.append(m))
    assert g.subir_ultimo_a_drive_async(manual=True) is True
    assert _esperar(lambda: len(eventos) == 1)
    assert g.config["drive"]["ultimo_backup_drive"] is None
    assert g.config["ultimo_backup"]["bases"] == 2  # local intacto


def test_subida_no_se_duplica(entorno):
    import threading
    g, _src, _dst, _cfg = entorno
    g.realizar_backup()
    bloq = threading.Event()
    g._drive_service_factory = lambda: _FakeDriveService(block=bloq)
    assert g.subir_ultimo_a_drive_async(manual=True) is True
    assert _esperar(lambda: g._subida_drive_en_curso)
    assert g.subir_ultimo_a_drive_async(manual=True) is False
    bloq.set()
    assert _esperar(lambda: not g._subida_drive_en_curso)


def test_drive_no_vencido_no_sube(entorno):
    g, _src, _dst, _cfg = entorno
    g.realizar_backup()
    g.set_drive_activo(False)
    g._drive_service_factory = lambda: _FakeDriveService()
    g.registrar_backup_drive({"nombre": "reciente",
                              "fecha": __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                              "carpeta_id": "folder-r"})
    g.set_drive_activo(True)  # dispara _verificar_drive, pero no está vencido
    assert g.subir_ultimo_a_drive_async(manual=False) is False


def test_cadena_auto_local_drive(entorno):
    g, _src, _dst, _cfg = entorno
    g.set_drive_activo(True)  # sin último drive => vencido
    g._drive_service_factory = lambda: _FakeDriveService()
    drive_ok = []
    g.backup_drive_completado.connect(lambda o: drive_ok.append(o))
    assert g.realizar_backup_async() is True
    assert _esperar(lambda: len(drive_ok) == 1, timeout_ms=20000)
    assert g.config["drive"]["ultimo_backup_drive"]["nombre"] == "backup_x"
