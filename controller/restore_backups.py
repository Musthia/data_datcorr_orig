# controller/restore_backups.py
"""
Módulo de restauración de bases de datos desde respaldos.

Restaura bases .db copiándolas desde una carpeta de backup en backups_bases
hacia la carpeta bases_g, sobrescribiendo las existentes (sin eliminarlas,
la eliminación es manual).

Funcionalidades:
    * Restauración AUTOMÁTICA: restaura todas las bases del último respaldo.
    * Restauración MANUAL: restaura solo las bases seleccionadas por el usuario.
    * Doble confirmación requerida: confirmación visual + código de superusuario.
"""

import os
import shutil
import logging

from controller.gestionador_backups import (
    EXTENSIONES_SQLITE,
    listar_respaldos,
    obtener_ruta_backups,
)
from utils import obtener_ruta_bases

import bcrypt
from config.settings import SUPERUSER_CODE_HASH


def bases_en_respaldo(ruta_respaldo):
    """
    Devuelve la lista de archivos .db dentro de una carpeta de backup
    específica.
    """
    if not os.path.isdir(ruta_respaldo):
        return []
    return [
        f for f in os.listdir(ruta_respaldo)
        if os.path.isfile(os.path.join(ruta_respaldo, f))
        and f.lower().endswith(EXTENSIONES_SQLITE)
    ]


def ruta_ultimo_respaldo():
    """
    Devuelve la ruta de la carpeta del último respaldo registrado en la
    configuración, o None si no existe.
    """
    respaldos = listar_respaldos()
    if not respaldos:
        return None
    return os.path.join(obtener_ruta_backups(), respaldos[0])


def validar_codigo_superusuario(codigo):
    """
    Devuelve True si el código ingresado coincide con el superusuario.
    Verifica contra hash bcrypt desde configuración.
    """
    if not codigo or not codigo.strip():
        return False
    try:
        if SUPERUSER_CODE_HASH:
            return bcrypt.checkpw(
                codigo.strip().encode("utf-8"),
                SUPERUSER_CODE_HASH.encode("utf-8")
            )
    except Exception:
        pass
    return False


def restaurar_bases(ruta_respaldo, bases_a_restaurar=None):
    """
    Restaura las bases desde una carpeta de backup hacia bases_g.

    Args:
        ruta_respaldo: ruta absoluta de la carpeta del backup a restaurar.
        bases_a_restaurar: lista de nombres de archivo .db a restaurar.
                          Si es None, restaura todas las que existan en el
                          backup.

    Returns:
        dict con 'restauradas', 'fallidas' (listas de nombres).
    """
    ruta_destino = obtener_ruta_bases()

    if not os.path.isdir(ruta_destino):
        os.makedirs(ruta_destino, exist_ok=True)

    if bases_a_restaurar is None:
        bases_a_restaurar = bases_en_respaldo(ruta_respaldo)

    restauradas = []
    fallidas = []

    for archivo in bases_a_restaurar:
        origen = os.path.join(ruta_respaldo, archivo)
        destino = os.path.join(ruta_destino, archivo)

        if not os.path.isfile(origen):
            logging.warning(
                f"[RESTAURAR] Archivo no encontrado en backup: {origen}"
            )
            fallidas.append(archivo)
            continue

        try:
            shutil.copy2(origen, destino)
            restauradas.append(archivo)
            logging.info(f"[RESTAURAR] Restaurada: {archivo}")
        except PermissionError:
            logging.error(
                f"[RESTAURAR] Permiso denegado al restaurar {archivo}. "
                "Es posible que la base esté abierta por la aplicación."
            )
            fallidas.append(archivo)
        except Exception as e:
            logging.exception(f"[RESTAURAR] Error al restaurar {archivo}")
            fallidas.append(archivo)

    return {
        "restauradas": restauradas,
        "fallidas": fallidas,
    }