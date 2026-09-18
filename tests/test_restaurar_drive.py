# tests/test_restaurar_drive.py
"""Fase 5: restore desde Drive con preflight (offscreen, sin red)."""
import hashlib
import json
import os
import sqlite3

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox, QInputDialog

import controller.dialogo_restaurar_backups as dlg_mod
import controller.restore_backups as rb
from controller.dialogo_restaurar_backups import DialogoRestaurarBackups
from controller.drive_backups import (
    DriveError,
    DriveIntegrityError,
    NOMBRE_MANIFIESTO,
    preflight_restauracion,
)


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


def _db_bytes(nombre, tmp_path):
    p = tmp_path / nombre
    conn = sqlite3.connect(str(p))
    conn.execute("CREATE TABLE t (x TEXT)")
    conn.execute("INSERT INTO t VALUES ('v')")
    conn.commit()
    conn.close()
    return p.read_bytes()


@pytest.fixture()
def base(tmp_path, monkeypatch):
    """Respaldo local real + destino restore real, todo en tmp."""
    _app()
    local = tmp_path / "backups_bases"
    dest = tmp_path / "bases_g"
    bkp = local / "backup_20260101_100000_000"
    bkp.mkdir(parents=True)
    dest.mkdir()
    (bkp / "A.db").write_bytes(_db_bytes("x.db", tmp_path))
    (bkp / "B.db").write_bytes(_db_bytes("y.db", tmp_path))
    monkeypatch.setattr(dlg_mod, "obtener_ruta_backups", lambda: str(local))
    monkeypatch.setattr(dlg_mod, "listar_respaldos",
                        lambda: sorted((p.name for p in local.iterdir() if p.is_dir()),
                                       reverse=True))
    monkeypatch.setattr(rb, "obtener_ruta_bases", lambda: str(dest))
    # confirmaciones: siempre autorizar
    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a, **k: QMessageBox.Yes)
    monkeypatch.setattr(QMessageBox, "warning",
                        lambda *a, **k: QMessageBox.Ok)
    monkeypatch.setattr(QMessageBox, "critical",
                        lambda *a, **k: QMessageBox.Ok)
    monkeypatch.setattr(QMessageBox, "information",
                        lambda *a, **k: QMessageBox.Ok)
    monkeypatch.setattr(QInputDialog, "getText",
                        lambda *a, **k: ("codigo", True))
    monkeypatch.setattr(dlg_mod, "validar_codigo_superusuario", lambda c: True)
    drive_tmp = tmp_path / "drive_tmp"
    drive_tmp.mkdir()
    import controller.drive_backups as db_mod
    monkeypatch.setattr(db_mod, "dir_temporal_drive", lambda: str(drive_tmp))
    return local, dest, drive_tmp


class FakeDrive:
    """Servicio Drive falso. backups: {nombre: spec}.

    spec: {"archivos": {fname: bytes}, "sha": {fname: sha_override},
           "sin_manifiesto": True, "omitir": [fname]}
    """
    drive = object()

    def __init__(self, backups):
        self.backups = backups
        self.descargas = 0

    def listar_respaldos(self):
        return [{"id": f"id-{n}", "name": n, "modifiedTime": "2026-01-01T00:00:00"}
                for n in self.backups]

    def descargar_carpeta_backup(self, nombre, destino):
        if nombre not in self.backups:
            raise DriveError("no existe")
        self.descargas += 1
        os.makedirs(destino, exist_ok=True)
        spec = self.backups[nombre]
        items = []
        for fname, content in spec["archivos"].items():
            if fname in spec.get("omitir", []):
                continue
            with open(os.path.join(destino, fname), "wb") as f:
                f.write(content)
            items.append({
                "nombre": fname,
                "tamano": len(content),
                "sha256": spec.get("sha", {}).get(fname,
                         hashlib.sha256(content).hexdigest()),
            })
        if not spec.get("sin_manifiesto"):
            with open(os.path.join(destino, NOMBRE_MANIFIESTO), "w",
                      encoding="utf-8") as f:
                json.dump({"nombre": nombre, "fecha": "2026-01-01 00:00:00",
                           "archivos": items}, f)
        return destino


def _dialogo(factory):
    return DialogoRestaurarBackups(drive_factory=lambda: factory)


def _drenar_dialogo(dlg):
    """Espera workers del diálogo antes de destruirlo (anti 'destroyed
    while running', igual que al cerrar la app real)."""
    for attr in ("_drive_list_worker", "_drive_dl_worker"):
        try:
            w = getattr(dlg, attr, None)
            if w is not None and not w.isFinished():
                w.wait(10000)
        except Exception:
            pass
    _app().processEvents()
    try:
        dlg.reject()
    except Exception:
        pass


# ---- preflight unitario ----
def test_preflight_ok_y_fallos(tmp_path):
    d = tmp_path / "b"
    d.mkdir()
    contenido = _db_bytes("z.db", tmp_path)
    (d / "A.db").write_bytes(contenido)
    man = {"nombre": "b", "fecha": "x",
           "archivos": [{"nombre": "A.db", "tamano": len(contenido),
                         "sha256": hashlib.sha256(contenido).hexdigest()}]}
    (d / NOMBRE_MANIFIESTO).write_text(json.dumps(man), encoding="utf-8")
    assert preflight_restauracion(str(d))["bases"] == ["A.db"]

    man2 = json.loads(json.dumps(man))
    man2["archivos"][0]["sha256"] = "0" * 64
    (d / NOMBRE_MANIFIESTO).write_text(json.dumps(man2), encoding="utf-8")
    with pytest.raises(DriveIntegrityError):
        preflight_restauracion(str(d))

    (d / "A.db").write_bytes(b"basura no sqlite" * 100)
    man3 = {"nombre": "b", "fecha": "x",
            "archivos": [{"nombre": "A.db",
                          "tamano": os.path.getsize(d / "A.db"),
                          "sha256": hashlib.sha256((d / "A.db").read_bytes()).hexdigest()}]}

    (d / NOMBRE_MANIFIESTO).write_text(json.dumps(man3), encoding="utf-8")
    with pytest.raises(DriveIntegrityError):
        preflight_restauracion(str(d))


# ---- diálogo: Drive auto OK ----
def test_drive_auto_ok(base):
    _local, dest, _dtmp = base
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        a = _db_bytes("a.db", __import__("pathlib").Path(t))
        b = _db_bytes("b.db", __import__("pathlib").Path(t))
    fake = FakeDrive({"backup_2026": {"archivos": {"A.db": a, "B.db": b}}})
    dlg = _dialogo(fake)
    try:
        dlg.radio_drive.setChecked(True)
        dlg.btn_actualizar_drive.click()
        assert _esperar(lambda: dlg.combo_respaldos.count() == 1, timeout_ms=20000)
        dlg.btn_continuar.click()  # descarga + valida + confirma + restaura
        assert _esperar(lambda: dlg.result() == QDialog.Accepted, timeout_ms=20000)
        assert os.path.isfile(os.path.join(str(dest), "A.db"))
        assert os.path.isfile(os.path.join(str(dest), "B.db"))
        assert dlg._drive_temp is None
    finally:
        _drenar_dialogo(dlg)


def test_drive_manual_solo_seleccionadas(base):
    _local, dest, _dtmp = base
    import pathlib
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        tp = pathlib.Path(t)
        a = _db_bytes("a.db", tp)
        b = _db_bytes("b.db", tp)
    fake = FakeDrive({"backup_2026": {"archivos": {"A.db": a, "B.db": b}}})
    dlg = _dialogo(fake)
    try:
        dlg.radio_drive.setChecked(True)
        dlg.radio_manual.setChecked(True)
        dlg.btn_actualizar_drive.click()
        assert _esperar(lambda: dlg.combo_respaldos.count() == 1, timeout_ms=20000)
        dlg.btn_continuar.click()  # descarga; espera selección
        assert _esperar(lambda: dlg._drive_temp is not None, timeout_ms=20000)
        assert set(dlg.checkboxes_bases) == {"A.db", "B.db"}
        dlg.checkboxes_bases["A.db"].setChecked(True)
        dlg.btn_continuar.click()  # confirma + restaura
        assert _esperar(lambda: dlg.result() == QDialog.Accepted, timeout_ms=20000)
        assert os.path.isfile(os.path.join(str(dest), "A.db"))
        assert not os.path.isfile(os.path.join(str(dest), "B.db"))
    finally:
        _drenar_dialogo(dlg)


def test_drive_hash_roto_no_restaura(base, monkeypatch):
    _local, dest, _dtmp = base
    import pathlib
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        a = _db_bytes("a.db", pathlib.Path(t))
    spec = {"archivos": {"A.db": a}, "sha": {"A.db": "f" * 64}}
    fake = FakeDrive({"backup_2026": spec})
    llamadas = []
    monkeypatch.setattr(dlg_mod, "restaurar_bases",
                        lambda *a, **k: llamadas.append((a, k)) or {"restauradas": [], "fallidas": []})
    dlg = _dialogo(fake)
    try:
        dlg.radio_drive.setChecked(True)
        dlg.btn_actualizar_drive.click()
        assert _esperar(lambda: dlg.combo_respaldos.count() == 1, timeout_ms=20000)
        dlg.btn_continuar.click()
        assert _esperar(lambda: "fallida" in dlg.lbl_estado_drive.text().lower()
                        or "Hash distinto" in dlg.lbl_estado_drive.text(),
                        timeout_ms=20000)
        assert llamadas == []
        assert not os.path.isfile(os.path.join(str(dest), "A.db"))
        assert dlg._drive_temp is None
    finally:
        _drenar_dialogo(dlg)


def test_drive_incompleto_no_restaura(base, monkeypatch):
    _local, dest, _dtmp = base
    import pathlib
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        a = _db_bytes("a.db", pathlib.Path(t))
        b = _db_bytes("b.db", pathlib.Path(t))
    # manifiesto calculado sobre A+B pero B omitido en descarga
    import hashlib as _h
    spec = {"archivos": {"A.db": a, "B.db": b}, "omitir": ["B.db"]}
    fake = FakeDrive({"backup_2026": spec})
    # forzar manifiesto completo: el fake lo genera solo con lo descargado;
    # reescribimos para simular descarga parcial con manifiesto completo
    orig = fake.descargar_carpeta_backup

    def parcial(nombre, destino):
        ruta = orig(nombre, destino)
        man_path = os.path.join(destino, NOMBRE_MANIFIESTO)
        man = json.loads(open(man_path, encoding="utf-8").read())
        man["archivos"].append({"nombre": "B.db", "tamano": len(b),
                                "sha256": _h.sha256(b).hexdigest()})
        open(man_path, "w", encoding="utf-8").write(json.dumps(man))
        return ruta
    fake.descargar_carpeta_backup = parcial
    llamadas = []
    monkeypatch.setattr(dlg_mod, "restaurar_bases",
                        lambda *a, **k: llamadas.append((a, k)) or {"restauradas": [], "fallidas": []})
    dlg = _dialogo(fake)
    try:
        dlg.radio_drive.setChecked(True)
        dlg.btn_actualizar_drive.click()
        assert _esperar(lambda: dlg.combo_respaldos.count() == 1, timeout_ms=20000)
        dlg.btn_continuar.click()
        assert _esperar(lambda: dlg._drive_dl_worker is None
                        and dlg.btn_continuar.isEnabled(), timeout_ms=20000)
        assert llamadas == []
        assert dlg._drive_temp is None
    finally:
        _drenar_dialogo(dlg)


def test_local_sigue_igual(base):
    _local, dest, _dtmp = base
    dlg = DialogoRestaurarBackups()
    try:
        assert dlg.combo_respaldos.count() == 1
        dlg.btn_continuar.click()
        assert _esperar(lambda: dlg.result() == QDialog.Accepted, timeout_ms=20000)
        assert os.path.isfile(os.path.join(str(dest), "A.db"))
    finally:
        _drenar_dialogo(dlg)
