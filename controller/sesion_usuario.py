"""Usuario de sesión: validación, auditoría y campo ``registro``.

El nombre se toma de ``entry_usuario_sesion`` y es obligatorio. Se guarda en un
contexto por hilo para que la auditoría y el campo ``registro`` usen siempre el
mismo valor durante toda la sesión.

Orden de uso del nombre tras un login correcto:

1. ``registrar_movimiento_inicio`` lo escribe en la auditoría.
2. ``valor_registro_automatico`` lo concatena con la fecha/hora local para el
   campo ``registro`` de las altas.
"""
from __future__ import annotations

import logging
import re
import threading

SEPARADOR_REGISTRO = " - "
_ACCION_INICIO = "INICIO_SESION"
_AUDITORIA_SESIONES = "AuditoriaSesiones"
_CTX = threading.local()


def normalizar_nombre(valor) -> str:
    """Recorta espacios y colapsa espacios internos repetidos."""
    if valor is None:
        return ""
    return re.sub(r"\s+", " ", str(valor).strip())


def establecer_nombre(nombre) -> str:
    """Fija el nombre de la sesión actual y lo devuelve normalizado."""
    limpio = normalizar_nombre(nombre)
    _CTX.nombre_sesion = limpio
    return limpio


def nombre_sesion() -> str:
    """Nombre de la sesión; ``sistema`` sólo como respaldo para usos internos."""
    return getattr(_CTX, "nombre_sesion", "") or "sistema"


def hay_nombre_sesion() -> bool:
    """True si ya se capturó un nombre de sesión en este hilo."""
    return bool(getattr(_CTX, "nombre_sesion", ""))


def solicitar_nombre(entry, parent=None) -> str | None:
    """Valida ``entry_usuario_sesion``; devuelve None si está vacío.

    No autoriza el ingreso si falta el nombre: la ventana de login permanece
    abierta y el campo recibe el foco.
    """
    # Import diferido: ensure_schema registra funciones SQLite desde hilos de
    # backups; importar Qt allí puede provocar fallos en ese hilo.
    from PySide6.QtWidgets import QMessageBox

    nombre = normalizar_nombre(entry.text())
    if not nombre:
        QMessageBox.warning(
            parent,
            "Nombre de sesión obligatorio",
            "Ingrese el nombre del usuario que quiere iniciar la sesión.",
        )
        entry.setFocus()
        entry.selectAll()
        return None
    establecer_nombre(nombre)
    return nombre


def _asegurar_tabla_auditoria(conn) -> None:
    conn.execute(
        f"""CREATE TABLE IF NOT EXISTS {_AUDITORIA_SESIONES} (
          id_movimiento INTEGER PRIMARY KEY AUTOINCREMENT,
          usuario TEXT NOT NULL,
          accion TEXT NOT NULL,
          ocurrido_en TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        )"""
    )
    conn.commit()


def registrar_movimiento_inicio(nombre, *, ruta_db=None) -> str:
    """Registra el inicio de sesión en ``AuditoriaSesiones`` de User_data.db.

    Es el primer uso del nombre capturado. Se hace antes de abrir la ventana
    principal; si la base no permite escribir, el login falla en vez de quedar
    sin auditoría.
    """
    limpio = normalizar_nombre(nombre) or nombre_sesion()
    if not limpio:
        raise ValueError("El nombre del usuario de sesión es obligatorio.")

    from database.conexion import get_conn
    from utils import ruta_user_db

    destino = str(ruta_db or ruta_user_db())
    with get_conn(destino) as conn:
        _asegurar_tabla_auditoria(conn)
        conn.execute(
            f"INSERT INTO {_AUDITORIA_SESIONES} (usuario, accion) VALUES (?, ?)",
            (limpio, _ACCION_INICIO),
        )
        conn.commit()
    logging.info("Auditoría: inicio de sesión registrado para %s", limpio)
    return limpio


def iniciar_sesion(nombre, *, entry=None, parent=None, ruta_db=None) -> str | None:
    """Valida el nombre, registra la auditoría y fija el usuario de la sesión."""
    if entry is not None:
        validado = solicitar_nombre(entry, parent)
        if validado is None:
            return None
        nombre = validado

    limpio = establecer_nombre(nombre)
    registrar_movimiento_inicio(limpio, ruta_db=ruta_db)
    from controller.auditoria_actividad import registrar_evento
    registrar_evento("LOGIN_EXITOSO", usuario=limpio, origen="autenticacion")

    # Segundo uso del mismo nombre: los triggers de MovimientosEstado y el
    # campo registro deben atribuirse a la persona que inició la sesión.
    from controller.auditoria_movimientos import set_current_user
    set_current_user(limpio)
    return limpio


def titulo_con_usuario(titulo: str, nombre=None) -> str:
    """Devuelve el título de la ventana principal con el usuario de sesión."""
    base = str(titulo or "Base de Datos").strip() or "Base de Datos"
    limpio = normalizar_nombre(nombre) if nombre is not None else nombre_sesion()
    return f"{base} — Usuario: {limpio}" if limpio else base


def valor_registro_automatico() -> str:
    """Valor del campo ``registro``: fecha/hora local + separador + usuario."""
    from datetime import datetime
    return (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        + SEPARADOR_REGISTRO
        + nombre_sesion()
    )
