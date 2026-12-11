"""Registro centralizado de actividad de DATCORR."""
from __future__ import annotations

from datetime import datetime
import inspect
import logging
from functools import wraps

logger = logging.getLogger(__name__)


def detalle_campos(campos):
    """Formatea campos modificados sin incluir contraseñas ni datos binarios."""
    partes = []
    for nombre, valor in campos.items():
        if nombre in ("id_registro", "registro_id"):
            continue
        if any(s in nombre.lower() for s in ("password", "contrasena", "contraseña", "clave", "token")):
            partes.append(f"{nombre}=[reservado]")
        elif isinstance(valor, (bytes, bytearray, memoryview)):
            partes.append(f"{nombre}=[datos binarios: {len(valor)} bytes]")
        else:
            partes.append(f"{nombre}={valor}")
    return "; ".join(partes)


def _detalle_mutacion(original, accion, args, kwargs, registro_id):
    """Describe los valores enviados al DAO, sin duplicar secretos ni binarios."""
    if accion == "ELIMINACION":
        return f"registro_id={registro_id}"
    parametros = inspect.signature(original).bind(*args, **kwargs).arguments
    if accion == "EDICION":
        columna = parametros.get("columna", parametros.get("campo"))
        valor = parametros.get("valor")
        parametros = {str(columna): valor} if columna is not None else {}
    return detalle_campos(parametros) or f"registro_id={registro_id}"


def instrumentar_dao(dao, base, *, origen="plantilla"):
    """Audita altas, ediciones y eliminaciones en cualquier plantilla DAO."""
    if dao is None:
        return
    for metodo, accion in (("insertar", "ALTA"), ("actualizar", "EDICION"),
                           ("eliminar", "ELIMINACION")):
        original = getattr(dao, metodo, None)
        # El id() de un DAO destruido puede reutilizarse para otra plantilla.
        # Marcar el método envuelto, no mantener IDs globales indefinidamente.
        if not callable(original) or getattr(original, "_datcorr_auditado", False):
            continue

        @wraps(original)
        def envuelto(*args, __original=original, __accion=accion, **kwargs):
            resultado = __original(*args, **kwargs)
            registro_id = resultado if __accion == "ALTA" else (
                args[0] if args else kwargs.get("id_registro", kwargs.get("registro_id"))
            )
            try:
                registrar_evento(__accion, origen=origen, base=base,
                                 registro_id=registro_id,
                                 detalle=_detalle_mutacion(
                                     __original, __accion, args, kwargs, registro_id
                                 ))
            except Exception:
                logger.exception("No se pudo persistir evento de actividad %s", __accion)
            return resultado

        envuelto._datcorr_auditado = True
        setattr(dao, metodo, envuelto)


def ruta_auditoria():
    from utils import ruta_base_appdata
    return ruta_base_appdata() / "auditoria_actividad.db"


def registrar_evento(accion, *, usuario=None, origen=None, base=None,
                     registro_id=None, detalle=None):
    """Persiste un evento; errores se propagan al llamador."""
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


def registrar_evento_seguro(accion, **datos):
    """No convierte una operación ya confirmada en un error de interfaz."""
    try:
        registrar_evento(accion, **datos)
    except Exception:
        logger.exception("No se pudo persistir evento de actividad %s", accion)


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
