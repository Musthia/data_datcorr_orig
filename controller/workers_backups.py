# controller/workers_backups.py
"""
Workers QThread para backups (Fase 3).

- BackupLocalWorker: copia física del respaldo local sin tocar la UI.
- DriveUploadWorker: subida a Drive con un servicio propio por worker
  (no se comparten clientes ni credenciales OAuth entre threads).

Los workers solo emiten terminado/fallido; la configuración, los timers y
las señales del GestorBackups se actualizan en slots del hilo principal.
"""

from PySide6.QtCore import QThread, Signal

# Import top-level a propósito (Fase 5): los workers nunca deben ser los
# primeros en importar estos módulos (import en hilo no principal puede
# provocar violaciones de acceso).
from controller.drive_backups import DriveBackupService, preflight_restauracion


class BackupLocalWorker(QThread):
    terminado = Signal(dict)
    fallido = Signal(str)

    def __init__(self, gestor):
        super().__init__(gestor)
        self._gestor = gestor

    def run(self):
        try:
            info = self._gestor._copiar_respaldo_local()
            self.terminado.emit(info)
        except Exception as e:
            self.fallido.emit(str(e))


class DriveUploadWorker(QThread):
    terminado = Signal(dict)
    fallido = Signal(str)

    def __init__(self, gestor, carpeta_local):
        super().__init__(gestor)
        self._gestor = gestor
        self._carpeta_local = carpeta_local

    def run(self):
        try:
            servicio = self._gestor._drive_service()
            if getattr(servicio, "drive", None) is None:
                servicio.conectar()
            resultado = servicio.subir_carpeta_backup(self._carpeta_local)
            self.terminado.emit(resultado)
        except Exception as e:
            self.fallido.emit(str(e))


class DriveConnectWorker(QThread):
    """Conexión/verificación OAuth en hilo (abre el navegador si hace falta)."""

    terminado = Signal(str)
    fallido = Signal(str)
    url_lista = Signal(str)  # URL de autorización (si el navegador no se abre sola)

    def __init__(self, factory=None):
        super().__init__()
        self._factory = factory

    def run(self):
        try:
            servicio = _servicio_drive(self._factory)
            if getattr(servicio, "drive", None) is None:
                try:
                    servicio.conectar(on_auth_url=lambda u: self.url_lista.emit(u))
                except TypeError:
                    servicio.conectar()  # servicios antiguos sin callback
            email = ""
            try:
                email = servicio.obtener_email() or ""
            except Exception:
                email = ""
            self.terminado.emit(email)
        except Exception as e:
            self.fallido.emit(str(e))


def _servicio_drive(factory):
    if factory is not None:
        return factory()
    return DriveBackupService()


class DriveListWorker(QThread):
    """Lista respaldos remotos (usa IDs del listado, no solo nombres)."""

    terminado = Signal(list)
    fallido = Signal(str)

    def __init__(self, factory=None):
        super().__init__()
        self._factory = factory

    def run(self):
        try:
            servicio = _servicio_drive(self._factory)
            if getattr(servicio, "drive", None) is None:
                servicio.conectar()
            self.terminado.emit(servicio.listar_respaldos())
        except Exception as e:
            self.fallido.emit(str(e))


class DriveDownloadWorker(QThread):
    """Descarga un backup remoto a temporal y le hace preflight completo."""

    terminado = Signal(str)  # ruta temporal validada
    fallido = Signal(str)

    def __init__(self, nombre_remoto, destino, factory=None):
        super().__init__()
        self._nombre = nombre_remoto
        self._destino = destino
        self._factory = factory

    def run(self):
        try:
            servicio = _servicio_drive(self._factory)
            if getattr(servicio, "drive", None) is None:
                servicio.conectar()
            ruta = servicio.descargar_carpeta_backup(self._nombre, self._destino)
            preflight_restauracion(ruta)
            self.terminado.emit(ruta)
        except Exception as e:
            self.fallido.emit(str(e))
