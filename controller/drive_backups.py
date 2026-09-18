# controller/drive_backups.py
"""
Servicio de respaldo en Google Drive (Fase 1 del plan aprobado).

- Sin dependencias Qt: puede usarse desde workers QThread o scripts.
- Imports de Google diferidos: el módulo importa sin tener las
  bibliotecas instaladas; solo fallan las operaciones que las requieren.
- Subida SIEMPRE resumible (MediaFileUpload resumable=True), obligatoria
  porque los .db superan 5 MB (PEDIATRICO.db ~32 MB).
- Manifiesto `manifiesto.json` por backup con sha256 por archivo; un backup
  remoto solo es válido con manifiesto completo y hashes coincidentes.
- Idempotente: reutiliza carpeta raíz y subcarpetas existentes por nombre.
- Reintentos con backoff en errores transitorios.
- Logs con prefijo [DRIVE], nunca con secretos.

Rutas (Fase 2 / decisiones adoptadas):
    credenciales: %LOCALAPPDATA%/MI APP/drive/credentials.json
                  (fallback: exe_dir/drive/credentials.json)
    token:        %LOCALAPPDATA%/MI APP/drive/token.json
"""

import hashlib
import json
import logging
import os
import sys
import time
from datetime import datetime

logger = logging.getLogger(__name__)

# Imports de Google a nivel de módulo (Fase 5, robustez): NUNCA deben
# ejecutarse por primera vez dentro de un worker QThread (provoca
# violaciones de acceso por el import lock + shiboken). Si faltan las
# bibliotecas, solo fallan las operaciones que las requieren.
try:
    from google.auth.transport.requests import Request as _GoogleRequest
    from google.oauth2.credentials import Credentials as _GoogleCredentials
    from google_auth_oauthlib.flow import InstalledAppFlow as _InstalledAppFlow
    from googleapiclient.discovery import build as _drive_build
    from googleapiclient.http import MediaFileUpload as _MediaFileUpload
    from googleapiclient.http import MediaIoBaseDownload as _MediaIoBaseDownload
    _GOOGLE_OK = True
except ImportError:
    _GoogleRequest = _GoogleCredentials = _InstalledAppFlow = None
    _drive_build = _MediaFileUpload = _MediaIoBaseDownload = None
    _GOOGLE_OK = False


def _requerir_google():
    if not _GOOGLE_OK:
        raise DriveError(
            "Bibliotecas de Google no instaladas: google-api-python-client, "
            "google-auth-oauthlib"
        )

SCOPES = ["https://www.googleapis.com/auth/drive.file"]
NOMBRE_CARPETA_RAIZ = "DATCORR_backups"
NOMBRE_MANIFIESTO = "manifiesto.json"
FORMATO_FECHA = "%Y-%m-%d %H:%M:%S"

CHUNK_MB = 8
MAX_REINTENTOS = 5
BACKOFF_BASE_SEG = 2


class DriveError(Exception):
    """Error genérico de la operación en Drive."""


class DriveNoConectado(DriveError):
    """No hay credenciales/token válidos para operar."""


class DriveIntegrityError(DriveError):
    """El manifiesto o los hashes no validan."""


def _dir_drive_local():
    """Carpeta persistente para credenciales/token de Drive."""
    try:
        from utils import ruta_base_appdata
        ruta = os.path.join(str(ruta_base_appdata()), "drive")
    except Exception:
        base = os.getenv("LOCALAPPDATA") or os.getenv("APPDATA") or os.path.expanduser("~")
        ruta = os.path.join(base, "MI APP", "drive")
    os.makedirs(ruta, exist_ok=True)
    return ruta


def ruta_credentials():
    """Busca credentials.json: primero LOCALAPPDATA, luego exe_dir/drive."""
    candidatos = [os.path.join(_dir_drive_local(), "credentials.json")]
    try:
        if getattr(sys, "frozen", False):
            candidatos.append(
                os.path.join(os.path.dirname(sys.executable), "drive", "credentials.json")
            )
    except Exception:
        pass
    for p in candidatos:
        if os.path.isfile(p):
            return p
    return candidatos[0]


def ruta_token():
    """Ruta del token OAuth (solo LOCALAPPDATA, nunca en el repo)."""
    return os.path.join(_dir_drive_local(), "token.json")


def sha256_archivo(ruta, chunk=1024 * 1024):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        while True:
            bloque = f.read(chunk)
            if not bloque:
                break
            h.update(bloque)
    return h.hexdigest()


def construir_manifiesto(nombre_backup, archivos):
    """
    archivos: lista de dicts {nombre, ruta_local, tamano, sha256}.
    """
    return {
        "nombre": nombre_backup,
        "fecha": datetime.now().strftime(FORMATO_FECHA),
        "archivos": archivos,
    }


def validar_manifiesto(manifiesto, carpeta_local):
    """
    Verifica que cada archivo del manifiesto exista en carpeta_local con
    igual tamaño y sha256. Lanza DriveIntegrityError si algo no coincide.
    """
    if not isinstance(manifiesto, dict) or "archivos" not in manifiesto:
        raise DriveIntegrityError("Manifiesto ausente o con formato inválido")
    for item in manifiesto["archivos"]:
        ruta = os.path.join(carpeta_local, item["nombre"])
        if not os.path.isfile(ruta):
            raise DriveIntegrityError(f"Falta archivo del manifiesto: {item['nombre']}")
        if os.path.getsize(ruta) != item["tamano"]:
            raise DriveIntegrityError(f"Tamaño distinto en {item['nombre']}")
        if sha256_archivo(ruta) != item["sha256"]:
            raise DriveIntegrityError(f"Hash distinto en {item['nombre']}")
    return True


def _integrity_check_sqlite(ruta):
    """PRAGMA integrity_check en solo lectura. True si responde 'ok'."""
    import sqlite3
    conn = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True)
    try:
        fila = conn.execute("PRAGMA integrity_check;").fetchone()
        return fila is not None and fila[0] == "ok"
    finally:
        try:
            conn.close()
        except Exception:
            pass


def preflight_restauracion(carpeta_local):
    """
    Validación previa obligatoria antes de restaurar una carpeta descargada:
    1. manifiesto presente, con tamaños y sha256 coincidentes;
    2. solo archivos con extensión SQLite válida;
    3. PRAGMA integrity_check en cada .db.

    Retorna {"bases": [...nombres .db...], "manifiesto": dict}.
    Lanza DriveIntegrityError si algo no valida (no se debe restaurar).
    """
    from controller.gestionador_backups import EXTENSIONES_SQLITE  # lazy: evita circulares

    man_path = os.path.join(carpeta_local, NOMBRE_MANIFIESTO)
    if not os.path.isfile(man_path):
        raise DriveIntegrityError("Carpeta sin manifiesto: no es un backup válido")
    with open(man_path, "r", encoding="utf-8") as f:
        manifiesto = json.load(f)

    validar_manifiesto(manifiesto, carpeta_local)

    bases = []
    for item in manifiesto.get("archivos", []):
        nombre = item.get("nombre", "")
        if not nombre.lower().endswith(EXTENSIONES_SQLITE):
            raise DriveIntegrityError(f"Archivo no permitido en backup: {nombre}")
        bases.append(nombre)

    if not bases:
        raise DriveIntegrityError("El manifiesto no contiene bases de datos")

    for base in bases:
        ruta = os.path.join(carpeta_local, base)
        try:
            ok = _integrity_check_sqlite(ruta)
        except Exception as e:
            raise DriveIntegrityError(f"No se pudo verificar {base}: {e}")
        if not ok:
            raise DriveIntegrityError(f"integrity_check falló en {base}")

    logger.info(f"[DRIVE] preflight OK: {len(bases)} base(s) íntegras")
    return {"bases": bases, "manifiesto": manifiesto}


def dir_temporal_drive():
    """Carpeta temporal para descargas de Drive (se limpia tras restaurar)."""
    try:
        from utils import ruta_base_appdata
        base = os.path.join(str(ruta_base_appdata()), "drive_tmp")
    except Exception:
        base = os.path.join(
            os.getenv("LOCALAPPDATA") or os.getenv("APPDATA") or os.path.expanduser("~"),
            "MI APP", "drive_tmp",
        )
    os.makedirs(base, exist_ok=True)
    return base


class DriveBackupService:
    """
    Operaciones contra Google Drive. Acepta un cliente ya construido
    (inyección para tests) o lo crea vía OAuth con `conectar()`.
    """

    def __init__(self, drive=None):
        self.drive = drive
        self.carpeta_raiz_id = None

    # ------------------------------------------------------------------
    # Conexión
    # ------------------------------------------------------------------
    def conectar(self, on_auth_url=None):
        """Autentica con OAuth (token guardado o flujo instalado) y crea el cliente.

        on_auth_url: callback opcional url->None. Se invoca con la URL de
        autorización cuando hay que abrir el navegador (p. ej. para
        mostrarla en la UI si el navegador no se abre solo en el exe).
        """
        _requerir_google()

        creds = None
        token_path = ruta_token()
        if os.path.isfile(token_path):
            try:
                creds = _GoogleCredentials.from_authorized_user_file(token_path, SCOPES)
            except Exception:
                logger.warning("[DRIVE] token.json inválido, se pedirá login nuevo")
                creds = None

        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(_GoogleRequest())
            except Exception as e:
                logger.warning(f"[DRIVE] refresh falló, login nuevo: {e}")
                creds = None

        if not creds or not creds.valid:
            cred_path = ruta_credentials()
            if not os.path.isfile(cred_path):
                raise DriveNoConectado(
                    f"Falta credentials.json (colóquelo en {_dir_drive_local()}). "
                    "Debe colocarse manualmente, nunca va en git."
                )
            flow = _InstalledAppFlow.from_client_secrets_file(cred_path, SCOPES)
            if on_auth_url is not None:
                import webbrowser as _wb
                _orig_open = _wb.open

                def _open_capturado(url, *args, **kwargs):
                    try:
                        on_auth_url(url)
                    except Exception:
                        pass
                    try:
                        return _orig_open(url, *args, **kwargs)
                    except Exception:
                        return False

                _wb.open = _open_capturado
                try:
                    creds = flow.run_local_server(port=0)
                finally:
                    _wb.open = _orig_open
            else:
                creds = flow.run_local_server(port=0)
            with open(token_path, "w", encoding="utf-8") as f:
                f.write(creds.to_json())
            logger.info("[DRIVE] token guardado")

        self.drive = _drive_build("drive", "v3", credentials=creds)
        try:
            about = self.drive.about().get(fields="user(emailAddress)").execute()
            logger.info(f"[DRIVE] conectado: {about.get('user', {}).get('emailAddress', '?')}")
        except Exception:
            logger.info("[DRIVE] conectado (sin email)")
        return True

    def obtener_email(self):
        """Email de la cuenta conectada, o None si no se puede obtener."""
        drive = self._requerir_cliente()
        try:
            about = drive.about().get(fields="user(emailAddress)").execute()
            return (about.get("user") or {}).get("emailAddress")
        except Exception:
            logger.warning("[DRIVE] no se pudo obtener el email de la cuenta")
            return None

    def desconectar(self, borrar_token=True):
        """Cierra el cliente y opcionalmente borra el token local."""
        self.drive = None
        self.carpeta_raiz_id = None
        if borrar_token:
            try:
                if os.path.isfile(ruta_token()):
                    os.remove(ruta_token())
                    logger.info("[DRIVE] token local eliminado")
            except Exception:
                logger.exception("[DRIVE] no se pudo borrar el token")
        return True

    def _requerir_cliente(self):
        if self.drive is None:
            raise DriveNoConectado("Sin conexión a Drive: llame a conectar() primero")
        return self.drive

    # ------------------------------------------------------------------
    # Carpetas (idempotentes por nombre)
    # ------------------------------------------------------------------
    def _buscar_carpeta(self, nombre, padre_id=None):
        drive = self._requerir_cliente()
        q = (
            f"name = '{nombre}' and mimeType = 'application/vnd.google-apps.folder' "
            "and trashed = false"
        )
        if padre_id:
            q += f" and '{padre_id}' in parents"
        resp = drive.files().list(q=q, fields="files(id, name)", pageSize=10).execute()
        archivos = resp.get("files", [])
        return archivos[0]["id"] if archivos else None

    def asegurar_carpeta_raiz(self):
        if self.carpeta_raiz_id:
            return self.carpeta_raiz_id
        drive = self._requerir_cliente()
        existente = self._buscar_carpeta(NOMBRE_CARPETA_RAIZ)
        if existente:
            self.carpeta_raiz_id = existente
            return existente
        meta = {"name": NOMBRE_CARPETA_RAIZ, "mimeType": "application/vnd.google-apps.folder"}
        creada = drive.files().create(body=meta, fields="id").execute()
        self.carpeta_raiz_id = creada["id"]
        logger.info(f"[DRIVE] carpeta raíz creada: {NOMBRE_CARPETA_RAIZ}")
        return self.carpeta_raiz_id

    def asegurar_subcarpeta(self, nombre, padre_id):
        drive = self._requerir_cliente()
        existente = self._buscar_carpeta(nombre, padre_id)
        if existente:
            return existente
        meta = {
            "name": nombre,
            "mimeType": "application/vnd.google-apps.folder",
            "parents": [padre_id],
        }
        creada = drive.files().create(body=meta, fields="id").execute()
        return creada["id"]

    # ------------------------------------------------------------------
    # Subida resumible con reintentos
    # ------------------------------------------------------------------
    def _subir_archivo(self, ruta_local, nombre_remoto, carpeta_id):
        _requerir_google()
        drive = self._requerir_cliente()
        meta = {"name": nombre_remoto, "parents": [carpeta_id]}
        ultimo_error = None
        for intento in range(1, MAX_REINTENTOS + 1):
            try:
                media = _MediaFileUpload(
                    ruta_local, resumable=True, chunksize=CHUNK_MB * 1024 * 1024
                )
                req = drive.files().create(body=meta, media_body=media, fields="id,size")
                resp = None
                while resp is None:
                    _prog, resp = req.next_chunk()
                logger.info(f"[DRIVE] subido {nombre_remoto} ({os.path.getsize(ruta_local)} B)")
                return resp.get("id")
            except Exception as e:
                ultimo_error = e
                espera = BACKOFF_BASE_SEG * (2 ** (intento - 1))
                logger.warning(f"[DRIVE] intento {intento} falló ({nombre_remoto}): {e}; reintento en {espera}s")
                time.sleep(espera)
        raise DriveError(f"No se pudo subir {nombre_remoto}: {ultimo_error}")

    def subir_carpeta_backup(self, carpeta_local):
        """
        Sube una carpeta local backup_... con manifiesto+hashes.
        Retorna dict {nombre, carpeta_id, archivos, manifiesto_id}.
        Solo se considera completo si manifiesto y todos los .db quedaron arriba.
        """
        from controller.gestionador_backups import EXTENSIONES_SQLITE

        if not os.path.isdir(carpeta_local):
            raise DriveError(f"Carpeta local inexistente: {carpeta_local}")
        nombre = os.path.basename(os.path.normpath(carpeta_local))
        archivos_db = sorted(
            f for f in os.listdir(carpeta_local)
            if os.path.isfile(os.path.join(carpeta_local, f))
            and f.lower().endswith(EXTENSIONES_SQLITE)
        )
        if not archivos_db:
            raise DriveError(f"Sin bases .db en {carpeta_local}")

        raiz = self.asegurar_carpeta_raiz()
        sub_id = self.asegurar_subcarpeta(nombre, raiz)

        items = []
        for arc in archivos_db:
            ruta = os.path.join(carpeta_local, arc)
            file_id = self._subir_archivo(ruta, arc, sub_id)
            items.append({
                "nombre": arc,
                "tamano": os.path.getsize(ruta),
                "sha256": sha256_archivo(ruta),
                "drive_id": file_id,
            })

        manifiesto = construir_manifiesto(nombre, items)
        tmp_man = os.path.join(carpeta_local, NOMBRE_MANIFIESTO + ".tmp")
        with open(tmp_man, "w", encoding="utf-8") as f:
            json.dump(manifiesto, f, indent=2, ensure_ascii=False)
        man_id = self._subir_archivo(tmp_man, NOMBRE_MANIFIESTO, sub_id)
        try:
            os.remove(tmp_man)
        except Exception:
            pass

        logger.info(f"[DRIVE] backup completo en Drive: {nombre} ({len(items)} bases)")
        return {"nombre": nombre, "carpeta_id": sub_id, "archivos": items, "manifiesto_id": man_id}

    # ------------------------------------------------------------------
    # Listado y descarga con validación
    # ------------------------------------------------------------------
    def listar_respaldos(self):
        """Lista subcarpetas backup_* de la raíz con id y fecha de modificación."""
        drive = self._requerir_cliente()
        raiz = self.asegurar_carpeta_raiz()
        resp = drive.files().list(
            q=f"'{raiz}' in parents and mimeType = 'application/vnd.google-apps.folder' and trashed = false",
            fields="files(id, name, modifiedTime)",
            pageSize=100,
            orderBy="name desc",
        ).execute()
        return resp.get("files", [])

    def descargar_carpeta_backup(self, nombre_remoto, destino_local):
        """
        Descarga un backup remoto a destino_local y valida manifiesto+hashes.
        Retorna la ruta destino. Lanza DriveIntegrityError si no valida.
        """
        drive = self._requerir_cliente()
        raiz = self.asegurar_carpeta_raiz()
        sub_id = self._buscar_carpeta(nombre_remoto, raiz)
        if not sub_id:
            raise DriveError(f"Backup remoto no encontrado: {nombre_remoto}")

        os.makedirs(destino_local, exist_ok=True)
        resp = drive.files().list(
            q=f"'{sub_id}' in parents and trashed = false",
            fields="files(id, name, size)",
            pageSize=100,
        ).execute()
        for item in resp.get("files", []):
            req = drive.files().get_media(fileId=item["id"])
            dest = os.path.join(destino_local, item["name"])
            with open(dest, "wb") as f:
                downloader = self._downloader(req, f)
                done = False
                while not done:
                    _st, done = downloader.next_chunk()

        man_path = os.path.join(destino_local, NOMBRE_MANIFIESTO)
        if not os.path.isfile(man_path):
            raise DriveIntegrityError("Backup remoto sin manifiesto")
        with open(man_path, "r", encoding="utf-8") as f:
            manifiesto = json.load(f)
        validar_manifiesto(manifiesto, destino_local)
        logger.info(f"[DRIVE] descarga validada: {nombre_remoto}")
        return destino_local

    @staticmethod
    def _downloader(request, fh):
        _requerir_google()
        return _MediaIoBaseDownload(fh, request)
