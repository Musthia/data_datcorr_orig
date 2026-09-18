# tests/test_drive_backups.py
"""Gate 1/2: servicio Drive con mocks + compat de config (sin red ni credenciales)."""
import hashlib
import json
import os

import pytest

from controller.drive_backups import (
    DriveBackupService,
    DriveError,
    DriveIntegrityError,
    DriveNoConectado,
    construir_manifiesto,
    sha256_archivo,
    validar_manifiesto,
)


def test_sha256_vector(tmp_path):
    p = tmp_path / "a.db"
    p.write_bytes(b"abc")
    assert sha256_archivo(str(p)) == hashlib.sha256(b"abc").hexdigest()


def test_manifiesto_roundtrip(tmp_path):
    f1 = tmp_path / "X.db"
    f1.write_bytes(b"DATA-X")
    items = [{"nombre": "X.db", "tamano": f1.stat().st_size,
              "sha256": sha256_archivo(str(f1))}]
    man = construir_manifiesto("backup_1", items)
    assert validar_manifiesto(man, str(tmp_path)) is True


def test_manifiesto_tamper(tmp_path):
    f1 = tmp_path / "X.db"
    f1.write_bytes(b"DATA-X")
    items = [{"nombre": "X.db", "tamano": 9999,
              "sha256": sha256_archivo(str(f1))}]
    with pytest.raises(DriveIntegrityError):
        validar_manifiesto(construir_manifiesto("b", items), str(tmp_path))
    items2 = [{"nombre": "X.db", "tamano": f1.stat().st_size, "sha256": "0" * 64}]
    with pytest.raises(DriveIntegrityError):
        validar_manifiesto(construir_manifiesto("b", items2), str(tmp_path))
    with pytest.raises(DriveIntegrityError):
        validar_manifiesto({"roto": True}, str(tmp_path))
    (tmp_path / "X.db").unlink()
    with pytest.raises(DriveIntegrityError):
        validar_manifiesto(construir_manifiesto("b", items), str(tmp_path))


class _FakeRequest:
    def __init__(self, body, files):
        self.body = body
        self.files = files

    def next_chunk(self):
        if self.files.fallas_restantes > 0:
            self.files.fallas_restantes -= 1
            raise ConnectionError("red caída")
        name = (self.body or {}).get("name", "f")
        return None, {"id": f"id-{name}"}


class _FakeFiles:
    def __init__(self):
        self.created = []
        self.folders = {}  # (nombre, padre) -> id
        self.fallas_restantes = 0
        self.list_resp = {"files": []}

    def list(self, **kw):
        q = kw.get("q", "")
        if "mimeType = 'application/vnd.google-apps.folder'" in q and "in parents" not in q:
            found = [{"id": v, "name": k[0]} for k, v in self.folders.items() if k[1] is None]
            return _FakeExec({"files": found})
        if "in parents" in q:
            return _FakeExec(self.list_resp)
        return _FakeExec({"files": []})

    def create(self, body=None, media_body=None, fields=None):
        self.created.append((body, media_body))
        name = (body or {}).get("name", "")
        if (body or {}).get("mimeType") == "application/vnd.google-apps.folder":
            padre = (body.get("parents") or [None])[0]
            fid = f"folder-{name}"
            self.folders[(name, padre)] = fid
            return _FakeExec({"id": fid})
        return _FakeRequest(body, self)


class _FakeExec:
    def __init__(self, payload):
        self.payload = payload

    def execute(self):
        return self.payload


class _FakeDrive:
    def __init__(self):
        self._files = _FakeFiles()

    def files(self):
        return self._files


def test_raiz_idempotente():
    svc = DriveBackupService(drive=_FakeDrive())
    a = svc.asegurar_carpeta_raiz()
    b = svc.asegurar_carpeta_raiz()
    assert a == b
    assert a.startswith("folder-")


def test_subir_carpeta_con_manifiesto(tmp_path, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    for n, data in (("A.db", b"A" * 100), ("B.db", b"B" * 200)):
        (tmp_path / n).write_bytes(data)
    svc = DriveBackupService(drive=_FakeDrive())
    out = svc.subir_carpeta_backup(str(tmp_path))
    assert out["nombre"] == tmp_path.name
    assert len(out["archivos"]) == 2
    subidos = [b["name"] for b, _m in svc.drive.files().created
               if (b or {}).get("mimeType") != "application/vnd.google-apps.folder"]
    assert sorted(subidos) == ["A.db", "B.db", "manifiesto.json"]
    for item in out["archivos"]:
        assert item["sha256"] == hashlib.sha256(
            (tmp_path / item["nombre"]).read_bytes()).hexdigest()


def test_subir_reintenta_red(tmp_path, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    (tmp_path / "A.db").write_bytes(b"X")
    fake = _FakeDrive()
    fake.files().fallas_restantes = 1
    svc = DriveBackupService(drive=fake)
    out = svc.subir_carpeta_backup(str(tmp_path))
    assert out["archivos"][0]["nombre"] == "A.db"


def test_sin_cliente():
    svc = DriveBackupService()
    with pytest.raises(DriveNoConectado):
        svc.asegurar_carpeta_raiz()
    with pytest.raises(DriveError):
        svc.subir_carpeta_backup(".")


def test_descargar_y_validar(tmp_path):
    man = {"nombre": "backup_x", "fecha": "2026-01-01 00:00:00",
           "archivos": [{"nombre": "A.db", "tamano": 6,
                         "sha256": hashlib.sha256(b"DATA-A").hexdigest()}]}

    class FakeGet:
        def __init__(self, items):
            self.items = items

        def files(self):
            return self

        def list(self, **kw):
            return _FakeExec({"files": self.items})

        def get_media(self, fileId=None):
            return object()

    class Svc(DriveBackupService):
        @staticmethod
        def _downloader(request, fh):
            class D:
                def next_chunk(self_inner):
                    fh.write(pendientes.pop(0))
                    return None, True
            return D()

    pendientes = [b"DATA-A", json.dumps(man).encode()]
    fake = FakeGet([{"id": "id-a", "name": "A.db", "size": "6"},
                    {"id": "id-m", "name": "manifiesto.json", "size": "9"}])
    svc = Svc(drive=fake)
    svc.asegurar_carpeta_raiz = lambda: "root"
    svc._buscar_carpeta = lambda n, p: "sub"
    dest = svc.descargar_carpeta_backup("backup_x", str(tmp_path / "out"))
    assert os.path.isfile(os.path.join(dest, "A.db"))


def test_descargar_sin_manifiesto_falla(tmp_path):
    class FakeGet:
        def files(self):
            return self

        def list(self, **kw):
            return _FakeExec({"files": []})

        def get_media(self, fileId=None):
            raise AssertionError("no debería descargarse nada")

    svc = DriveBackupService(drive=FakeGet())
    svc.asegurar_carpeta_raiz = lambda: "root"
    svc._buscar_carpeta = lambda n, p: "sub"
    with pytest.raises(DriveIntegrityError):
        svc.descargar_carpeta_backup("backup_x", str(tmp_path / "out"))


# ---- Fase 2: compat de config ----
def test_config_drive_defaults_compat(tmp_path, monkeypatch):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    if QApplication.instance() is None:
        QApplication([])
    import controller.gestionador_backups as gb
    cfg = tmp_path / "config_backups.json"
    cfg.write_text(json.dumps({"automatico": True, "periodo_dias": 5,
                               "ultimo_backup": {"fecha": "2026-09-01 10:00:00"}}),
                   encoding="utf-8")
    monkeypatch.setattr(gb, "obtener_ruta_config", lambda: str(cfg))
    g = gb.GestorBackups()
    assert g.config["automatico"] is True and g.config["periodo_dias"] == 5
    assert g.config["drive"]["activo"] is False
    assert g.config["drive"]["periodo_dias"] == 7
    assert g.drive_activo() is False
    g.set_drive_activo(True)
    assert g.drive_activo() is True
    g.registrar_backup_drive({"nombre": "b1", "fecha": "2026-09-18 10:00:00",
                              "carpeta_id": "folder-x"})
    assert not os.path.exists(str(cfg) + ".tmp")
    recargado = json.loads(cfg.read_text(encoding="utf-8"))
    assert recargado["drive"]["ultimo_backup_drive"]["nombre"] == "b1"
    assert g.proxima_fecha_drive() is not None
