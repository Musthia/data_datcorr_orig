"""Registro centralizado de actividad de DATCORR."""
from __future__ import annotations

from datetime import datetime
import logging
from functools import wraps

logger = logging.getLogger(__name__)
_INSTRUMENTADOS = set()


def instrumentar_dao(dao, base, *, origen="plantilla"):
    """Audita altas, ediciones y eliminaciones en cualquier plantilla DAO."""
    if dao is None:
        return
    for metodo, accion in (("insertar", "ALTA"), ("actualizar", "EDICION"),
                           ("eliminar", "ELIMINACION")):
        original = getattr(dao, metodo, None)
        clave = (id(dao), metodo)
        if not callable(original) or clave in _INSTRUMENTADOS:
            continue

        @wraps(original)
        def envuelto(*args, __original=original, __accion=accion, **kwargs):
            resultado = __original(*args, **kwargs)
            registro_id = resultado if __accion == "ALTA" else (
                args[0] if args else None
            )
            try:
                registrar_evento(__accion, origen=origen, base=base,
                                 registro_id=registro_id)
            except Exception:
                logger.exception("No se pudo persistir evento de actividad %s", __accion)
            return resultado

        setattr(dao, metodo, envuelto)
        _INSTRUMENTADOS.add(clave)


def ruta_auditoria():
    from utils import ruta_base_appdata
    return ruta_base_appdata() / "auditoria_actividad.db"


def registrar_evento(accion, *, usuario=None, origen=None, base=None,
                    registro_id=None, detalle=None):
    """Persiste un evento sin datos sensibles; errores se propagan al llamador."""
    from controller.sesion_usuario import nombre_sesion
    from database.conexion import get_conn
    usuario = usuario or nombre_sesion()
    with get_conn(str(ruta_auditoria())) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS Actividad (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ocurrido_en TEXT NOT NULL,
            usuario TEXT NOT NULL,
            accion TEXT NOT NULL,
            origen TEXT,
            base TEXT,
            registro_id TEXT,
            detalle TEXT
        )""")
        conn.execute(
            """INSERT INTO Actividad
            (ocurrido_en, usuario, accion, origen, base, registro_id, detalle)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (datetime.now().astimezone().isoformat(timespec="seconds"),
             str(usuario or "desconocido"), str(accion), origen, base,
             None if registro_id is None else str(registro_id), detalle),
        )
        conn.commit()


def consultar_eventos(*, desde=None, hasta=None, usuario=None, accion=None,
                      base=None):
    from database.conexion import get_conn
    ruta = ruta_auditoria()
    if not ruta.exists():
        return []
    sql = "SELECT * FROM Actividad WHERE 1=1"
    params = []
    for columna, valor in (("ocurrido_en", desde),):
        if valor:
            sql += f" AND {columna} >= ?"
            params.append(valor)
    if hasta:
        sql += " AND ocurrido_en < ?"
        params.append(hasta)
    for columna, valor in (("usuario", usuario), ("accion", accion), ("base", base)):
        if valor:
            sql += f" AND {columna} LIKE ?"
            params.append(f"%{valor}%")
    sql += " ORDER BY id DESC"
    with get_conn(str(ruta)) as conn:
        cursor = conn.execute(sql, params)
        columnas = [item[0] for item in cursor.description]
        return [dict(zip(columnas, row)) for row in cursor.fetchall()]
