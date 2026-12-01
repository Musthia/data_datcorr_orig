# utils.py - MODO PORTABLE: todo junto al exe (produccion) o proyecto (desarrollo)
import sys
import os
import logging
import threading
from pathlib import Path
import sqlite3

logger = logging.getLogger(__name__)

_permisos_bases_asegurados = False
_permisos_lock = threading.Lock()


def _validacion_completa_solicitada() -> bool:
    """Validación profunda opcional (quick_check/integrity_check), desactivada por defecto."""
    return os.environ.get("DATCORR_VALIDACION_COMPLETA", "").strip().lower() in {
        "1", "true", "si", "sí", "yes", "on"
    }

def _base_dir() -> Path:
    """
    Directorio base portable.
    - Produccion (frozen, onedir con _internal): exe_dir (dist/base_datcorr/)
    - Desarrollo: raiz del proyecto (os.path.abspath("."))
    Todas las carpetas de datos (bases_g, database, img, backups_bases, etc.)
    se crean junto a este directorio.
    """
    if getattr(sys, 'frozen', False):
        return Path(os.path.dirname(sys.executable))
    return Path(os.path.abspath("."))

class RecursoExternoError(RuntimeError):
    """Recurso requerido ausente, ilegible o dañado junto al ejecutable."""


def _ruta_carpeta_externa(nombre: str) -> Path:
    """Devuelve una carpeta externa sin crearla automáticamente."""
    return _base_dir() / nombre


def _exigir_carpeta(nombre: str) -> Path:
    """Valida una carpeta externa y evita ocultar errores creando recursos."""
    p = _ruta_carpeta_externa(nombre)
    if not p.is_dir():
        raise RecursoExternoError(
            f"Recurso faltante: no existe la carpeta '{nombre}' junto al ejecutable ({p})."
        )
    return p

def ruta_recurso(relativa):
    """
    Devuelve la ruta absoluta de un recurso empaquetado (imagenes, etc.).
    En produccion busca primero AL LADO del exe (exe_dir), luego en _MEIPASS (_internal).
    En desarrollo desde la carpeta del proyecto.
    """
    if getattr(sys, 'frozen', False):
        exe_dir = os.path.dirname(sys.executable)
        cand_exe = os.path.join(exe_dir, relativa)
        if os.path.exists(cand_exe):
            return cand_exe
        meipass = getattr(sys, '_MEIPASS', None)
        if meipass:
            cand_bundle = os.path.join(meipass, relativa)
            if os.path.exists(cand_bundle):
                return cand_bundle
            return cand_bundle
        return cand_exe
    else:
        base = os.path.abspath(".")
    return os.path.join(base, relativa)

# --- Compatibilidad: ruta_base_appdata ahora es alias portable (no crea MI APP) ---
def ruta_base_appdata() -> Path:
    """
    Alias portable para compatibilidad con codigo antiguo.
    Antes devolvia LOCALAPPDATA/MI APP; ahora devuelve base_dir sin subcarpeta MI APP.
    No crea MI APP ni ninguna carpeta de recursos.
    """
    return _base_dir()

def asegurar_permisos_bases(force: bool = False):
    """Quita atributo solo-lectura de bases_g/*.db y verifica escritura.

    En red (UNC/SMB) recorrer todas las bases es costoso: se hace una sola vez
    por proceso y desde el hilo de la migración en segundo plano.
    """
    global _permisos_bases_asegurados
    if not force and _permisos_bases_asegurados:
        return
    with _permisos_lock:
        if not force and _permisos_bases_asegurados:
            return
        try:
            bases = _base_dir() / "bases_g"
            if not bases.exists():
                return
            import stat
            for db in bases.glob("*.db"):
                try:
                    # Quitar solo lectura si lo tiene
                    mode = db.stat().st_mode
                    if not (mode & stat.S_IWRITE):
                        db.chmod(mode | stat.S_IWRITE)
                        logger.info(f"Permiso escritura restaurado: {db.name}")
                    # Verificar que wal/shm también si existen
                    for suffix in ["-wal", "-shm", "-journal"]:
                        extra = Path(str(db) + suffix)
                        if extra.exists():
                            try:
                                emode = extra.stat().st_mode
                                if not (emode & stat.S_IWRITE):
                                    extra.chmod(emode | stat.S_IWRITE)
                            except Exception:
                                pass
                except Exception as e:
                    logger.warning(f"No se pudo corregir permiso {db}: {e}")
            # Verificar carpeta escribible
            try:
                if not os.access(str(bases), os.W_OK):
                    logger.warning(f"Carpeta bases_g no escribible: {bases}")
            except Exception:
                pass
            _permisos_bases_asegurados = True
        except Exception as e:
            logger.warning(f"asegurar_permisos_bases fallo: {e}")

def obtener_ruta_bases(*, asegurar_permisos: bool = True) -> str:
    """Ruta de las bases externas; nunca crea la carpeta ni archivos DB."""
    p = _exigir_carpeta("bases_g")
    if asegurar_permisos:
        try:
            asegurar_permisos_bases()
        except Exception:
            pass
    return str(p)

def obtener_ruta_db(base: str) -> str:
    """Devuelve la ruta absoluta a la base seleccionada"""
    return os.path.join(obtener_ruta_bases(), f"{base}.db")

def ruta_user_db(*, validacion_completa: bool | None = None) -> Path:
    """Valida la base de usuarios externa sin crearla, copiarla ni repararla.

    Por defecto solo comprueba cabecera/esquema SQLite (lectura de unas pocas
    páginas). ``PRAGMA quick_check`` recorre todo el archivo y en una ruta UNC
    puede tardar decenas de segundos; se habilita sólo con
    ``DATCORR_VALIDACION_COMPLETA=1`` para diagnóstico.
    """
    carpeta = _exigir_carpeta("database")
    p = carpeta / "User_data.db"
    if not p.is_file():
        raise RecursoExternoError(
            f"Recurso faltante: coloque 'database/User_data.db' junto al ejecutable ({p})."
        )
    if validacion_completa is None:
        validacion_completa = _validacion_completa_solicitada()
    try:
        # No convertir a file://...: SQLite rechaza algunas autoridades UNC,
        # especialmente rutas como \\192.168.109.120\c\... ("invalid uri authority").
        # Se abre la ruta nativa y se fuerza query_only antes de validar; esta
        # función no crea, repara ni modifica la base.
        with sqlite3.connect(str(p), uri=False, timeout=10.0) as conn:
            conn.execute("PRAGMA query_only=ON;")
            if validacion_completa:
                resultado = conn.execute("PRAGMA quick_check;").fetchone()
                if not resultado or str(resultado[0]).lower() != "ok":
                    raise RecursoExternoError(f"Recurso dañado: {p} no supera la validación SQLite.")
            tabla = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='Usuarios_database'"
            ).fetchone()
            if not tabla:
                raise RecursoExternoError(
                    f"Recurso dañado: {p} no contiene la tabla Usuarios_database."
                )
            # Lectura de una sola fila/página: detecta daño evidente sin recorrer
            # todo el archivo (lo que hacía quick_check en cada inicio).
            conn.execute("SELECT 1 FROM Usuarios_database LIMIT 1").fetchone()
    except RecursoExternoError:
        raise
    except (OSError, sqlite3.DatabaseError) as e:
        raise RecursoExternoError(f"Recurso inexistente, ilegible o dañado: {p}. Detalle: {e}") from e
    return p

def _ruta_user_db_vieja() -> Path:
    """Compat: ruta vieja portable (igual que nueva ahora)"""
    return _base_dir() / "database" / "User_data.db"

def migrar_si_necesario():
    """Compatibilidad: valida recursos externos y no migra ni crea archivos."""
    faltantes = []
    for sub in ("bases_g", "database"):
        p = _base_dir() / sub
        if not p.is_dir():
            faltantes.append(str(p))
    if faltantes:
        raise RecursoExternoError(
            "Recursos externos faltantes junto al ejecutable: " + ", ".join(faltantes)
        )
    ruta_user_db()

def _migrar_db_file(origen: Path, destino: Path, force: bool = False):
    """Copia entre rutas existentes con validación; no crea carpetas."""
    try:
        if not destino.parent.is_dir():
            raise RecursoExternoError(f"Carpeta de destino faltante: {destino.parent}")
        if not _validar_db(origen):
            logger.error(f"Origen corrupto, no se migra: {origen}")
            return
        import sqlite3 as _sqlite
        src = _sqlite.connect(str(origen))
        dst = _sqlite.connect(str(destino))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        logger.info(f"Backup API ok {origen.name}")
        if not _validar_db(destino):
            logger.error(f"Destino corrupto tras migracion: {destino}")
            return
    except Exception as e:
        logger.exception(f"Error migrando {origen} -> {destino}: {e}")

def _validar_db(ruta: Path) -> bool:
    """Valida con PRAGMA integrity_check"""
    try:
        conn = sqlite3.connect(str(ruta))
        cur = conn.cursor()
        ic = cur.execute("PRAGMA integrity_check;").fetchone()[0]
        conn.close()
        return ic == "ok"
    except Exception as e:
        logger.warning(f"Validacion fallo {ruta}: {e}")
        return False

# Helpers de recursos externos: solo resuelven rutas, no crean carpetas.
def obtener_ruta_backups() -> str:
    return str(_ruta_carpeta_externa("backups_bases"))

def obtener_ruta_archivados() -> str:
    return str(_ruta_carpeta_externa("archivados_bd"))

def obtener_ruta_img() -> str:
    return str(_ruta_carpeta_externa("img"))

def obtener_ruta_database() -> str:
    return str(_exigir_carpeta("database"))
