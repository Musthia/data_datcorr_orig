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

# Período por defecto para la subida automática a Drive (Fase 2, independiente)
PERIODO_DIAS_DRIVE_POR_DEFECTO = 7

# Defaults de la sección Drive (configs antiguas no la traen: se fusiona al cargar)
DRIVE_CONFIG_POR_DEFECTO = {
    "activo": False,
    "periodo_dias": PERIODO_DIAS_DRIVE_POR_DEFECTO,
    "carpeta_id": None,
    "ultimo_backup_drive": None,
}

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

    # Fase 3: señales de la subida a Drive (el fallo de Drive nunca
    # invalida un backup local correcto).
    backup_drive_iniciado = Signal()
    backup_drive_completado = Signal(dict)
    backup_drive_fallido = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.config_path = obtener_ruta_config()

        self.config = {
            "automatico": False,          # respaldo periódico activo
            "periodo_dias": PERIODO_DIAS_POR_DEFECTO,  # cada cuántos días
            "ultimo_backup": None,        # info del último respaldo
            "drive": dict(DRIVE_CONFIG_POR_DEFECTO),  # Fase 2: subida a Drive
        }

        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._verificar_automatico)

        # Fase 3: scheduler independiente para Drive + workers retenidos
        # (evita "QThread destroyed while running" al cerrar).
        self.timer_drive = QTimer(self)
        self.timer_drive.setSingleShot(True)
        self.timer_drive.timeout.connect(self._verificar_drive)

        self._backup_local_en_curso = False
        self._subida_drive_en_curso = False
        self._workers_backup = []
        self._drive_service_factory = None  # inyectable en tests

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

            # Fase 2: fusionar sección drive (configs antiguas no la traen)
            drive_guardado = datos.get("drive")
            if isinstance(drive_guardado, dict):
                fusion = dict(DRIVE_CONFIG_POR_DEFECTO)
                fusion.update(drive_guardado)
                self.config["drive"] = fusion

            #logging.info(f"[BACKUP] Configuración cargada desde {self.config_path}")
        except Exception:
            logging.exception("[BACKUP] No se pudo leer la configuración")

    def _guardar_config(self):
        try:
            carpeta = os.path.dirname(self.config_path)
            if not os.path.isdir(carpeta):
                os.makedirs(carpeta, exist_ok=True)

            # Escritura atómica (Fase 2): tmp + replace para no corromper el JSON
            tmp_path = self.config_path + ".tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(self.config, f, indent=4, ensure_ascii=False)
            os.replace(tmp_path, self.config_path)

            logging.info(f"[BACKUP] Configuración guardada en {self.config_path}")
        except Exception:
            logging.exception("[BACKUP] No se pudo guardar la configuración")

    def _aplicar_config(self):
        if self.config.get("automatico"):
            # Al abrir la aplicación se verifica si ya venció el plazo
            self._verificar_automatico()
        else:
            self.detener_backup_automatico()

        # Fase 3: scheduler de Drive independiente del local
        if self._cfg_drive().get("activo"):
            self._verificar_drive()
        else:
            self.timer_drive.stop()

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

    # ------------------------------------------------------------------
    # Drive (Fase 2: configuración; la subida vive en Fase 3)
    # ------------------------------------------------------------------
    def _cfg_drive(self):
        drive = self.config.get("drive")
        if not isinstance(drive, dict):
            drive = dict(DRIVE_CONFIG_POR_DEFECTO)
            self.config["drive"] = drive
        return drive

    def drive_activo(self):
        return bool(self._cfg_drive().get("activo", False))

    def set_drive_activo(self, activo):
        self._cfg_drive()["activo"] = bool(activo)
        self._guardar_config()
        # Fase 3: al activar, verificar de inmediato si corresponde subir
        if activo:
            self._verificar_drive()
        else:
            self.timer_drive.stop()

    def periodo_drive(self):
        try:
            return max(1, int(self._cfg_drive().get(
                "periodo_dias", PERIODO_DIAS_DRIVE_POR_DEFECTO)))
        except (TypeError, ValueError):
            return PERIODO_DIAS_DRIVE_POR_DEFECTO

    def set_periodo_drive(self, dias):
        try:
            dias = max(1, int(dias))
        except (TypeError, ValueError):
            dias = PERIODO_DIAS_DRIVE_POR_DEFECTO
        self._cfg_drive()["periodo_dias"] = dias
        self._guardar_config()
        # Fase 4: reprogramar de inmediato si el envío automático está activo
        if self.drive_activo():
            self._verificar_drive()

    def drive_cuenta(self):
        """Email de la cuenta de Drive vinculada (Fase 4, solo display)."""
        return self._cfg_drive().get("cuenta")

    def set_drive_cuenta(self, email):
        self._cfg_drive()["cuenta"] = email or None
        self._guardar_config()

    def registrar_backup_drive(self, info):
        """Guarda info del último backup subido a Drive (sin secretos)."""
        self._cfg_drive()["ultimo_backup_drive"] = info
        if info and info.get("carpeta_id"):
            self._cfg_drive()["carpeta_id"] = info["carpeta_id"]
        self._guardar_config()

    def proxima_fecha_drive(self):
        """Próxima subida automática a Drive, o None si no corresponde."""
        if not self.drive_activo():
            return None
        ultimo = self._cfg_drive().get("ultimo_backup_drive") or {}
        fecha_str = ultimo.get("fecha")
        if not fecha_str:
            return None
        try:
            return datetime.strptime(fecha_str, FORMATO_FECHA) + timedelta(
                days=self.periodo_drive())
        except (TypeError, ValueError):
            return None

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
        Realiza un respaldo completo de las bases de bases_g (síncrono).

        Crea una carpeta 'backup_YYYYMMDD_HHMMSS_MMM' dentro de backups_bases
        y copia allí cada base SQLite. Todos los respaldos se conservan.

        Devuelve un dict con la información del respaldo o None si falla.
        """
        self.backup_iniciado.emit()

        try:
            info = self._copiar_respaldo_local()
            self._registrar_backup_local(info)

            logging.info(
                f"[BACKUP] Respaldo completado: {info['bases']} base(s) en "
                f"{info['carpeta']}"
            )
            self.backup_completado.emit(info)
            self._programar_subida_drive()

            return info

        except Exception as e:
            logging.exception("[BACKUP] Error al realizar el respaldo")
            self.backup_fallido.emit(str(e))
            return None

    def _copiar_respaldo_local(self):
        """
        Copia física del respaldo local. Sin señales, config ni timers:
        apta para ejecutarse dentro de un worker (Fase 3).

        Retorna el dict info o lanza excepción.
        """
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

        return {
            "carpeta": carpeta_backup,
            "fecha": datetime.now().strftime(FORMATO_FECHA),
            "bases": copiadas,
            "tamano_bytes": tamano_total,
        }

    def _registrar_backup_local(self, info):
        """Actualiza config con el último respaldo y reprograma el timer."""
        self.config["ultimo_backup"] = info
        self._guardar_config()

        # Reprogramar el próximo respaldo a partir de este
        self._armar_timer()

    # ------------------------------------------------------------------
    # Respaldo local asíncrono (Fase 3)
    # ------------------------------------------------------------------
    def realizar_backup_async(self):
        """
        Lanza el respaldo local en un worker. Retorna True si se lanzó,
        False si ya había uno en curso.
        """
        if self._backup_local_en_curso:
            return False

        from controller.workers_backups import BackupLocalWorker

        self._backup_local_en_curso = True
        self.backup_iniciado.emit()

        worker = BackupLocalWorker(self)
        self._workers_backup.append(worker)
        worker.terminado.connect(self._on_backup_local_ok)
        worker.fallido.connect(self._on_backup_local_fail)
        worker.finished.connect(self._retirar_worker_terminado)
        # El QThread se libera en el hilo principal, nunca mientras corre.
        worker.finished.connect(worker.deleteLater)
        worker.start()
        return True

    def _on_backup_local_ok(self, info):
        self._backup_local_en_curso = False
        try:
            self._registrar_backup_local(info)
        except Exception:
            logging.exception("[BACKUP] no se pudo registrar el respaldo")
        logging.info(
            f"[BACKUP] Respaldo completado: {info.get('bases')} base(s) en "
            f"{info.get('carpeta')}"
        )
        self.backup_completado.emit(info)
        self._programar_subida_drive()

    def _on_backup_local_fail(self, mensaje):
        self._backup_local_en_curso = False
        logging.error(f"[BACKUP] respaldo asíncrono fallido: {mensaje}")
        self.backup_fallido.emit(mensaje)

    def _retirar_worker(self, worker):
        try:
            if worker in self._workers_backup:
                self._workers_backup.remove(worker)
        except Exception:
            pass

    def _retirar_worker_terminado(self):
        # Slot con receptor (corre en el hilo principal): retirar con
        # lambda sin receptor ejecutaba en el hilo worker y corrompía la lista.
        try:
            self._retirar_worker(self.sender())
        except Exception:
            pass

    def esperar_workers(self, timeout_ms=15000):
        """Espera a que terminen los workers activos (cierre seguro).

        El slot de terminado corre en el hilo principal antes de que el
        QThread haya salido de run(); destruir el gestor en ese hueco
        provoca 'QThread destroyed while running'. Llamar al cerrar.
        """
        try:
            pendientes = list(self._workers_backup)
        except Exception:
            return
        for worker in pendientes:
            try:
                if not worker.isFinished():
                    worker.wait(timeout_ms)
            except Exception:
                continue

    # ------------------------------------------------------------------
    # Subida a Drive asíncrona (Fase 3)
    # ------------------------------------------------------------------
    def _drive_service(self):
        """Crea el servicio Drive (fábrica inyectable en tests)."""
        if self._drive_service_factory is not None:
            return self._drive_service_factory()
        from controller.drive_backups import DriveBackupService
        return DriveBackupService()

    def _drive_vencido(self):
        """True si corresponde subir a Drive (activo y plazo cumplido)."""
        if not self.drive_activo():
            return False
        proxima = self.proxima_fecha_drive()
        if proxima is None:
            return True  # nunca se subió: corresponde subir
        return datetime.now() >= proxima

    def subir_ultimo_a_drive_async(self, manual=False):
        """
        Sube el último respaldo local a Drive en un worker.

        manual=True omite el chequeo de vencimiento (reintento sin repetir
        el backup local). Retorna True si se lanzó la subida.
        """
        if self._subida_drive_en_curso:
            return False

        try:
            from controller.restore_backups import ruta_ultimo_respaldo
        except Exception as e:
            self.backup_drive_fallido.emit(f"No se pudo resolver respaldos: {e}")
            return False

        carpeta = ruta_ultimo_respaldo()
        if not carpeta:
            self.backup_drive_fallido.emit("Sin respaldo local para subir a Drive")
            return False

        if not manual and not self._drive_vencido():
            return False

        from controller.workers_backups import DriveUploadWorker

        self._subida_drive_en_curso = True
        self.backup_drive_iniciado.emit()

        worker = DriveUploadWorker(self, carpeta)
        self._workers_backup.append(worker)
        worker.terminado.connect(self._on_drive_ok)
        worker.fallido.connect(self._on_drive_fail)
        worker.finished.connect(self._retirar_worker_terminado)
        worker.start()
        return True

    def _on_drive_ok(self, resultado):
        self._subida_drive_en_curso = False
        try:
            archivos = resultado.get("archivos", [])
            self.registrar_backup_drive({
                "nombre": resultado.get("nombre"),
                "fecha": datetime.now().strftime(FORMATO_FECHA),
                "bases": len(archivos),
                "carpeta_id": resultado.get("carpeta_id"),
            })
        except Exception:
            logging.exception("[DRIVE] no se pudo registrar la subida")
        logging.info(f"[DRIVE] subida completada: {resultado.get('nombre')}")
        self.backup_drive_completado.emit(resultado)
        self._armar_timer_drive()

    def _on_drive_fail(self, mensaje):
        self._subida_drive_en_curso = False
        logging.error(f"[DRIVE] subida fallida: {mensaje}")
        self.backup_drive_fallido.emit(mensaje)
        self._armar_timer_drive()

    def _programar_subida_drive(self):
        """Tras un backup local OK, subir a Drive si corresponde."""
        try:
            if self.drive_activo() and self._drive_vencido():
                self.subir_ultimo_a_drive_async()
        except Exception:
            logging.exception("[DRIVE] no se pudo programar la subida")

    def _verificar_drive(self):
        """Scheduler Drive: subir si venció y reprogramar el timer."""
        if not self.drive_activo():
            self.timer_drive.stop()
            return
        if self._drive_vencido():
            self.subir_ultimo_a_drive_async()
        self._armar_timer_drive()

    def _armar_timer_drive(self):
        proxima = self.proxima_fecha_drive()
        if proxima is None:
            self.timer_drive.stop()
            return
        segundos = (proxima - datetime.now()).total_seconds()
        if segundos < 60:
            segundos = 60
        self.timer_drive.start(int(segundos * 1000))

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