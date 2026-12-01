"""Regresiones de auditoría, sesión obligatoria y campo registro."""
import os
import re
import sqlite3

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

import controller.sesion_usuario as sesion
from controller.auditoria_movimientos import (
    current_user,
    ensure_schema,
    set_current_user,
)
from database.conexion import get_conn


@pytest.fixture(autouse=True)
def _limpiar_contexto():
    sesion._CTX.nombre_sesion = ""
    yield
    sesion._CTX.nombre_sesion = ""


def test_auditoria_registra_cambio(tmp_path):
    p=tmp_path/'x.db'; c=sqlite3.connect(p)
    c.execute('create table Datcorr_database (id_Datcorr_database integer primary key, estado text, expediente text)')
    c.execute("insert into Datcorr_database values (1,'ABIERTO','E-1')")
    ensure_schema(c); set_current_user('ana'); c.execute("update Datcorr_database set estado='CERRADO' where id_Datcorr_database=1"); c.commit()
    row=c.execute('select estado_anterior,estado_nuevo,usuario_login from MovimientosEstado').fetchone(); assert row==('ABIERTO','CERRADO','ana')


def test_no_registra_si_no_cambia(tmp_path):
    p=tmp_path/'x.db'; c=sqlite3.connect(p); c.execute('create table Datcorr_database (id_Datcorr_database integer primary key, estado text)'); c.execute("insert into Datcorr_database values (1,'A')"); ensure_schema(c); c.execute("update Datcorr_database set estado='A' where id_Datcorr_database=1"); c.commit(); assert c.execute('select count(*) from MovimientosEstado').fetchone()[0]==0


class _Entry:
    def __init__(self, texto: str):
        self.texto = texto
        self.foco = False
        self.seleccionado = False

    def text(self):
        return self.texto

    def setFocus(self):
        self.foco = True

    def selectAll(self):
        self.seleccionado = True


def test_nombre_vacio_bloquea_y_enfoca(monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: avisos.append(args))

    entry = _Entry("   ")
    assert sesion.solicitar_nombre(entry) is None
    assert entry.foco and entry.seleccionado
    texto_aviso = " ".join(str(parte) for parte in avisos[0]).lower()
    assert avisos and "obligatorio" in texto_aviso
    assert not sesion.hay_nombre_sesion()


def test_nombre_normalizado_y_titulo():
    entry = _Entry("  Ana   Pérez  ")
    assert sesion.solicitar_nombre(entry) == "Ana Pérez"
    assert sesion.nombre_sesion() == "Ana Pérez"
    assert sesion.titulo_con_usuario("Base de Datos") == (
        "Base de Datos — Usuario: Ana Pérez"
    )
    assert sesion.titulo_con_usuario("Base de Datos", "Beto") == (
        "Base de Datos — Usuario: Beto"
    )


def test_inicio_sesion_registra_auditoria_y_usuario(tmp_path):
    db = tmp_path / "User_data.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE Usuarios_database (usuario TEXT)")
    conn.commit()
    conn.close()

    assert sesion.iniciar_sesion("  Juan Pérez ", ruta_db=db) == "Juan Pérez"

    conn = sqlite3.connect(db)
    fila = conn.execute(
        "SELECT usuario, accion FROM AuditoriaSesiones ORDER BY id_movimiento"
    ).fetchone()
    conn.close()
    assert fila == ("Juan Pérez", "INICIO_SESION")
    assert current_user() == "Juan Pérez"


def test_registro_incluye_fecha_hora_y_nombre(tmp_path):
    db = tmp_path / "BASE.db"
    conn = sqlite3.connect(db)
    conn.execute(
        "CREATE TABLE Datcorr_database ("
        "id_Datcorr_database INTEGER PRIMARY KEY, nombre TEXT, registro TEXT)"
    )
    conn.commit()
    conn.close()

    sesion.establecer_nombre("María López")
    with get_conn(db) as conn:
        conn.execute(
            "INSERT INTO Datcorr_database (nombre, registro) "
            "VALUES (?, dsh_registro_automatico())",
            ("Ejemplo",),
        )
        conn.commit()
        registro = conn.execute("SELECT registro FROM Datcorr_database").fetchone()[0]

    assert re.fullmatch(
        r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} - María López", registro
    )
