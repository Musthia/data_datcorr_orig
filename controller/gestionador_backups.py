# controller/gestionador_backups.py
"""
Módulo de respaldo (backup) de las bases de datos SQLite de la carpeta
'<app>/bases_g'.

Los respaldos se guardan en la carpeta '<app>/backups_bases' y cada respaldo
genera una subcarpeta con la fecha y hora del momento en que se realizó:

    backups_bases/
        backup_20260820_153045_123/
            ESCRIBANIA.db
            IGPJ.db
            ...

Funcionalidades:
    * Respaldos MANUALES: llamar a realizar_backup() en cualquier momento.
    * Respaldos PERIÓDICOS AUTOMÁTICOS cada N días REALES (por defecto 3).
      El período se cuenta desde el PRIMER respaldo realizado: una vez hecho
      el primer respaldo, cada N días calendario se realiza uno automático,
      aunque la aplicación haya estado cerrada (se verifica al iniciar).
    * TODOS los respaldos se conservan: la eliminación es totalmente manual.
    * Configuración persistida en 'backups_bases/config_backups.json'.
"""

import os
import json
import shutil
import logging
import sqlite3
from database.conexion import get_conn, get_conn_raw
from datetime import datetime, timedelta

from PySide6.QtCore import QObject, QTimer, Signal

from utils import obtener_ruta_bases

# Extensiones consideradas bases de datos SQLite
EXTENSIONES_SQLITE = (".db", ".sqlite", ".sqlite3")

# Nombre por defecto del archivo de configuración
NOMBRE_CONFIG = "config_backups.json"

# Cantidad de días por defecto entre respaldos automáticos
PERIODO_DIAS_POR_DEFECTO = 3

# Formato de fecha usado en la configuración
FORMATO_FECHA = "%Y-%m-%d %H:%M:%S"


def obtener_ruta_backups():
    """
    Devuelve la ruta absoluta de la carpeta de respaldos
    (backups_bases, al lado de bases_g).
    """
    return os.path.join(os.path.dirname(obtener_ruta_bases()), "backups_bases")


def obtener_ruta_config():
    """
    Devuelve la ruta absoluta del archivo de configuración de respaldos.
    """
    return os.path.join(obtener_ruta_backups(), NOMBRE_CONFIG)


def listar_bases_origen():
    """
    Devuelve la lista de archivos .db (bases SQLite) dentro de bases_g.
    """
    ruta = obtener_ruta_bases()
    if not os.path.isdir(ruta):
        return []
    return [
        f for f in os.listdir(ruta)
        if os.path.isfile(os.path.join(ruta, f))
        and f.lower().endswith(EXTENSIONES_SQLITE)
    ]


def listar_respaldos():
    """
    Devuelve una lista ordenada (más reciente primero) de las carpetas de
    respaldo existentes en backups_bases.
    """
    ruta = obtener_ruta_backups()
    if not os.path.isdir(ruta):
        return []
    carpetas = [
        d for d in os.listdir(ruta)
        if os.path.isdir(os.path.join(ruta, d))
        and d.lower().startswith("backup_")
    ]
    carpetas.sort(reverse=True)
    return carpetas


class GestorBackups(QObject):
    """
    Gestiona los respaldos de las bases de datos de la aplicación.

    El respaldo automático se realiza cada N días reales (por defecto 3),
    contando desde el primer respaldo realizado. La cuenta de días se hace
    por fecha de calendario: si la aplicación estuvo cerrada y ya venció el
    plazo, el respaldo se realiza apenas se abre de nuevo.

    Señales:
        backup_iniciado   -> se emite al comenzar un respaldo
        backup_completado -> se emite al terminar (recibe dict con info)
        backup_fallido    -> se emite si ocurre un error (recibe str)
    """

    backup_iniciado = Signal()
    backup_completado = Signal(dict)
    backup_fallido = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.config_path = obtener_ruta_config()

        self.config = {
            "automatico": False,          # respaldo periódico activo
            "periodo_dias": PERIODO_DIAS_POR_DEFECTO,  # cada cuántos días
            "ultimo_backup": None,        # info del último respaldo
        }

        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._verificar_automatico)

        self._cargar_config()
        self._aplicar_config()

    # ------------------------------------------------------------------
    # Configuración
    # ------------------------------------------------------------------
    def _cargar_config(self):
        if not os.path.exists(self.config_path):
            return

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                datos = json.load(f)

            for clave in ("automatico", "periodo_dias", "ultimo_backup"):
                if clave in datos:
                    self.config[clave] = datos[clave]

            #logging.info(f"[BACKUP] Configuración cargada desde {self.config_path}")
        except Exception:
            logging.exception("[BACKUP] No se pudo leer la configuración")

    def _guardar_config(self):
        try:
            carpeta = os.path.dirname(self.config_path)
            if not os.path.isdir(carpeta):
                os.makedirs(carpeta, exist_ok=True)

            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self.config, f, indent=4, ensure_ascii=False)

            logging.info(f"[BACKUP] Configuración guardada en {self.config_path}")
        except Exception:
            logging.exception("[BACKUP] No se pudo guardar la configuración")

    def _aplicar_config(self):
        if self.config.get("automatico"):
            # Al abrir la aplicación se verifica si ya venció el plazo
            self._verificar_automatico()
        else:
            self.detener_backup_automatico()

    # ------------------------------------------------------------------
    # Respaldo automático (periódico por días)
    # ------------------------------------------------------------------
    def iniciar_backup_automatico(self, periodo_dias=None):
        """
        Activa el respaldo periódico automático cada N días reales.
        Si se pasa periodo_dias, se actualiza la configuración.
        La cuenta de días comienza desde el primer respaldo realizado.
        """
        if periodo_dias is not None:
            try:
                periodo_dias = max(1, int(periodo_dias))
            except (TypeError, ValueError):
                periodo_dias = PERIODO_DIAS_POR_DEFECTO

            self.config["periodo_dias"] = periodo_dias

        self.config["automatico"] = True
        logging.info(
            f"[BACKUP] Respaldo automático activado cada "
            f"{self.config['periodo_dias']} día(s) reales"
        )
        self._guardar_config()

        self._verificar_automatico()

    def detener_backup_automatico(self):
        """Desactiva el respaldo periódico automático."""
        self.config["automatico"] = False
        self.timer.stop()
        logging.info("[BACKUP] Respaldo automático desactivado")
        self._guardar_config()

    def periodo_actual(self):
        return int(self.config.get("periodo_dias", PERIODO_DIAS_POR_DEFECTO))

    def respaldo_automatico_activo(self):
        return bool(self.config.get("automatico", False))

    def _fecha_ultimo_backup(self):
        """
        Devuelve el datetime del último respaldo realizado, o None si aún
        no se realizó ningún respaldo.
        """
        ultimo = self.config.get("ultimo_backup")
        if not ultimo:
            return None

        fecha_str = ultimo.get("fecha")
        if not fecha_str:
            return None

        try:
            return datetime.strptime(fecha_str, FORMATO_FECHA)
        except (TypeError, ValueError):
            return None

    def proxima_fecha_respaldo(self):
        """
        Devuelve el datetime del próximo respaldo automático, o None si no
        se puede calcular (falta el primer respaldo o el período no es válido).
        """
        fecha_ultimo = self._fecha_ultimo_backup()
        if fecha_ultimo is None:
            return None

        try:
            periodo = timedelta(days=self.periodo_actual())
        except (TypeError, ValueError):
            return None

        return fecha_ultimo + periodo

    def _verificar_automatico(self):
        """
        Verifica si ya pasó el plazo de N días desde el último respaldo.
        Si es así, realiza el respaldo automático. Luego reprograma el
        temporizador para la próxima fecha.
        """
        if not self.config.get("automatico"):
            self.timer.stop()
            return

        if self._es_tiempo_de_respaldar():
            self.realizar_backup()

        self._armar_timer()

    def _es_tiempo_de_respaldar(self):
        """
        True si ya transcurrieron N días reales desde el último respaldo.
        Si no existe el primer respaldo aún, devuelve False (la cuenta
        empieza recién cuando se realiza el primer respaldo).
        """
        proxima = self.proxima_fecha_respaldo()
        if proxima is None:
            return False

        return datetime.now() >= proxima

    def _armar_timer(self):
        """
        Programa el temporizador para que avise en la próxima fecha de
        respaldo (o en un mínimo de 1 minuto si ya venció).
        """
        proxima = self.proxima_fecha_respaldo()

        if proxima is None:
            self.timer.stop()
            return

        segundos = (proxima - datetime.now()).total_seconds()

        if segundos < 60:
            segundos = 60  # mínimo para evitar verificaciones continuas

        self.timer.start(int(segundos * 1000))

    # ------------------------------------------------------------------
    # Respaldo
    # ------------------------------------------------------------------
    def realizar_backup(self):
        """
        Realiza un respaldo completo de las bases de bases_g.

        Crea una carpeta 'backup_YYYYMMDD_HHMMSS_MMM' dentro de backups_bases
        y copia allí cada base SQLite. Todos los respaldos se conservan.

        Devuelve un dict con la información del respaldo o None si falla.
        """
        self.backup_iniciado.emit()

        try:
            ruta_origen = obtener_ruta_bases()

            if not os.path.isdir(ruta_origen):
                raise FileNotFoundError(
                    f"No existe la carpeta de bases: {ruta_origen}"
                )

            bases = listar_bases_origen()

            if not bases:
                raise FileNotFoundError(
                    "No se encontraron bases de datos SQLite en "
                    f"{ruta_origen}"
                )

            carpeta_backup = os.path.join(
                obtener_ruta_backups(),
                datetime.now().strftime("backup_%Y%m%d_%H%M%S_%f")[:-3],
            )
            os.makedirs(carpeta_backup, exist_ok=True)

            copiadas = 0
            tamano_total = 0

            for archivo in bases:
                origen = os.path.join(ruta_origen, archivo)
                destino = os.path.join(carpeta_backup, archivo)
                self._copiar_base(origen, destino)
                tamano_total += os.path.getsize(destino)
                copiadas += 1

            info = {
                "carpeta": carpeta_backup,
                "fecha": datetime.now().strftime(FORMATO_FECHA),
                "bases": copiadas,
                "tamano_bytes": tamano_total,
            }

            self.config["ultimo_backup"] = info
            self._guardar_config()

            # Reprogramar el próximo respaldo a partir de este
            self._armar_timer()

            logging.info(
                f"[BACKUP] Respaldo completado: {copiadas} base(s) en "
                f"{carpeta_backup}"
            )
            self.backup_completado.emit(info)

            return info

        except Exception as e:
            logging.exception("[BACKUP] Error al realizar el respaldo")
            self.backup_fallido.emit(str(e))
            return None

    def _copiar_base(self, origen, destino):
        """
        Copia una base SQLite de forma segura usando la API de backup de
        SQLite (válida aunque la base esté abierta por la aplicación).
        Si la base no puede abrirse como SQLite, copia el archivo tal cual.
        """
        try:
            src = get_conn_raw(origen)
            try:
                dst = get_conn_raw(destino)
                try:
                    with dst:
                        src.backup(dst)
                finally:
                    dst.close()
            finally:
                src.close()
        except sqlite3.Error:
            logging.warning(
                f"[BACKUP] La base {origen} no se pudo respaldar por "
                "SQLite, se copia el archivo directamente"
            )
            shutil.copy2(origen, destino)