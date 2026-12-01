"""Regresiones para el arranque rápido en rutas UNC/SMB."""
import sqlite3
from unittest.mock import patch

import utils
import controller.creador_plantillas as creador_plantillas
from controller.auditoria_movimientos import ensure_schema
from controller.migracion_auditoria import migrar_base
from database.conexion import get_conn


class _ConnWrapper:
    """Delega en una conexión real y registra cada SQL ejecutado."""

    def __init__(self, inner, registro):
        self._inner = inner
        self._registro = registro

    def execute(self, sql, *args):
        self._registro.append(str(sql))
        return self._inner.execute(sql, *args)

    def __enter__(self):
        self._inner.__enter__()
        return self

    def __exit__(self, *exc):
        return self._inner.__exit__(*exc)

    def __getattr__(self, nombre):
        return getattr(self._inner, nombre)


def _registrar_sql(real_connect, registro):
    def connect(*args, **kwargs):
        return _ConnWrapper(real_connect(*args, **kwargs), registro)
    return connect


def _crear_user_db(tmp_path):
    carpeta = tmp_path / "database"
    carpeta.mkdir()
    ruta = carpeta / "User_data.db"
    conn = sqlite3.connect(ruta)
    conn.execute("CREATE TABLE Usuarios_database (usuario TEXT, contrasena TEXT)")
    conn.commit()
    conn.close()
    return ruta


def test_ruta_user_db_no_hace_quick_check_por_defecto(tmp_path):
    _crear_user_db(tmp_path)
    registro = []
    real_connect = sqlite3.connect
    with patch.object(utils, "_base_dir", return_value=tmp_path), \
         patch.object(utils.sqlite3, "connect", side_effect=_registrar_sql(real_connect, registro)):
        ruta = utils.ruta_user_db(validacion_completa=False)
    assert ruta.name == "User_data.db"
    assert any("sqlite_master" in sql for sql in registro)
    assert not any("quick_check" in sql.lower() for sql in registro)


def test_ruta_user_db_permite_validacion_completa_explicita(tmp_path):
    _crear_user_db(tmp_path)
    registro = []
    real_connect = sqlite3.connect
    with patch.object(utils, "_base_dir", return_value=tmp_path), \
         patch.object(utils.sqlite3, "connect", side_effect=_registrar_sql(real_connect, registro)):
        utils.ruta_user_db(validacion_completa=True)
    assert any("quick_check" in sql.lower() for sql in registro)


def _crear_base_con_auditoria(tmp_path):
    ruta = tmp_path / "BASE.db"
    conn = sqlite3.connect(ruta)
    conn.execute(
        "CREATE TABLE Datcorr_database ("
        "id_Datcorr_database INTEGER PRIMARY KEY, estado TEXT, expediente TEXT)"
    )
    ensure_schema(conn)  # instalación inicial
    conn.commit()
    conn.close()
    return ruta


def test_migrar_base_no_escanea_la_base_por_defecto(tmp_path):
    ruta = _crear_base_con_auditoria(tmp_path)
    registro = []
    real_connect = sqlite3.connect
    with patch.object(sqlite3, "connect", side_effect=_registrar_sql(real_connect, registro)):
        resultado = migrar_base(ruta, crear_backup=False, validacion_completa=False)
    assert resultado["estado"] == "vigente"
    assert not any("quick_check" in sql.lower() for sql in registro)
    assert not any("drop trigger" in sql.lower() for sql in registro)
    assert not any("create trigger" in sql.lower() for sql in registro)


def test_migrar_base_permite_quick_check_explicito(tmp_path):
    ruta = _crear_base_con_auditoria(tmp_path)
    registro = []
    real_connect = sqlite3.connect
    with patch.object(sqlite3, "connect", side_effect=_registrar_sql(real_connect, registro)):
        migrar_base(ruta, crear_backup=False, validacion_completa=True)
    assert any("quick_check" in sql.lower() for sql in registro)


def test_ensure_schema_no_reescribe_esquema_al_dia(tmp_path):
    ruta = tmp_path / "auditoria.db"
    conn = sqlite3.connect(ruta)
    conn.execute(
        "CREATE TABLE Datcorr_database ("
        "id_Datcorr_database INTEGER PRIMARY KEY, estado TEXT, expediente TEXT)"
    )
    ensure_schema(conn)
    conn.commit()
    version = conn.execute("PRAGMA schema_version").fetchone()[0]

    ensure_schema(conn)
    assert conn.execute("PRAGMA schema_version").fetchone()[0] == version
    conn.close()


def test_obtener_ruta_bases_puede_omitir_permisos(tmp_path):
    (tmp_path / "bases_g").mkdir()
    with patch.object(utils, "_base_dir", return_value=tmp_path), \
         patch.object(utils, "asegurar_permisos_bases") as permisos:
        assert utils.obtener_ruta_bases(asegurar_permisos=False).endswith("bases_g")
        permisos.assert_not_called()
        utils.obtener_ruta_bases()
        permisos.assert_called_once_with()


def test_nueva_plantilla_crea_estructura_de_auditoria(tmp_path):
    bases = tmp_path / "bases_g"
    bases.mkdir()
    with patch.object(creador_plantillas, "obtener_ruta_bases", return_value=str(bases)):
        ruta = creador_plantillas._crear_db(
            "plantilla_prueba", ["expediente"]
        )

    with get_conn(ruta) as conn:
        tablas = {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert "MovimientosEstado" in tablas
        columnas = {
            row[1] for row in conn.execute(
                "PRAGMA table_info(Datcorr_database)"
            )
        }
        assert "estado" in columnas
        trigger = conn.execute(
            "SELECT sql FROM sqlite_master "
            "WHERE type='trigger' AND name='trg_datcorr_estado_auditoria'"
        ).fetchone()
        assert trigger is not None
        conn.execute(
            "INSERT INTO Datcorr_database (expediente, estado) VALUES ('E-1', 'ABIERTO')"
        )
        conn.execute(
            "UPDATE Datcorr_database SET estado='CERRADO' WHERE expediente='E-1'"
        )
        assert conn.execute(
            "SELECT estado_anterior, estado_nuevo FROM MovimientosEstado"
        ).fetchone() == ("ABIERTO", "CERRADO")
