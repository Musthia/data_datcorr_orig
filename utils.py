# utils.py - MODO PORTABLE: todo junto al exe (produccion) o proyecto (desarrollo)
import sys
import os
import logging
from pathlib import Path
import shutil
import sqlite3

logger = logging.getLogger(__name__)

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

def _asegurar_carpeta(nombre: str) -> Path:
    """Crea (si no existe) y retorna Path(base_dir / nombre)."""
    p = _base_dir() / nombre
    try:
        p.mkdir(parents=True, exist_ok=True)
    except Exception as e:
        logger.warning(f"No se pudo crear carpeta {p}: {e}")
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
    No crea MI APP. Cada funcion debe usar _asegurar_carpeta para su carpeta especifica.
    """
    return _base_dir()

def asegurar_permisos_bases():
    """Quita atributo solo-lectura de bases_g/*.db y verifica escritura (fix disk I/O en prod)."""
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
    except Exception as e:
        logger.warning(f"asegurar_permisos_bases fallo: {e}")

def obtener_ruta_bases() -> str:
    """
    Ruta portable para bases de datos externas: base_dir/bases_g
    Crea la carpeta si no existe y corrige permisos (disk I/O fix).
    """
    p = _asegurar_carpeta("bases_g")
    try:
        asegurar_permisos_bases()
    except Exception:
        pass
    return str(p)

def obtener_ruta_db(base: str) -> str:
    """Devuelve la ruta absoluta a la base seleccionada"""
    return os.path.join(obtener_ruta_bases(), f"{base}.db")

def _crear_user_db_vacia(ruta: Path):
    """Crea User_data.db con esquema minimo si no existe."""
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(ruta))
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS "Usuarios_database"(
                id_Usuarios_database INTEGER PRIMARY KEY,
                nombre TEXT,
                apellido TEXT,
                usuario TEXT UNIQUE,
                contrasena TEXT,
                rol TEXT,
                nivel_de_seguridad TEXT,
                registro DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()
        try:
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute("PRAGMA synchronous=NORMAL;")
        except Exception:
            pass
        conn.close()
        logger.info(f"User_data.db creado vacio en {ruta}")
        return True
    except Exception as e:
        logger.exception(f"No se pudo crear User_data.db {ruta}: {e}")
        return False

def ruta_user_db() -> Path:
    """Ruta portable para User_data.db: base_dir/database/User_data.db - crea si no existe"""
    p = _base_dir() / "database" / "User_data.db"
    if not p.exists():
        # Si existe plantilla en _internal, copiarla; si no, crear vacia
        plantilla = None
        if getattr(sys, 'frozen', False):
            cand = Path(getattr(sys, '_MEIPASS', '')) / "database" / "User_data.db"
            if cand.exists():
                plantilla = cand
            else:
                cand2 = _base_dir() / "database" / "User_data.db"
                # ya estamos chequeando p, asi que no
                pass
        if plantilla and plantilla.exists():
            try:
                p.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(str(plantilla), str(p))
                logger.info(f"User_data.db copiado desde plantilla {plantilla} -> {p}")
            except Exception as e:
                logger.warning(f"No se pudo copiar plantilla User_data: {e}")
                _crear_user_db_vacia(p)
        else:
            _crear_user_db_vacia(p)
            try:
                conn = sqlite3.connect(str(p))
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.close()
            except Exception:
                pass
    else:
        # asegurar WAL
        try:
            conn = sqlite3.connect(str(p))
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='Usuarios_database'")
            if not cur.fetchone():
                conn.close()
                _crear_user_db_vacia(p)
            else:
                conn.close()
        except Exception:
            pass
    return p

def _ruta_user_db_vieja() -> Path:
    """Compat: ruta vieja portable (igual que nueva ahora)"""
    return _base_dir() / "database" / "User_data.db"

def migrar_si_necesario():
    """
    MODO PORTABLE: ya no migra a APPDATA ni crea MI APP.
    Solo asegura que existan las carpetas necesarias junto al exe
    y que User_data.db tenga esquema valido.
    Mantiene compatibilidad: si detecta datos antiguos en LOCALAPPDATA/MI APP,
    los importa una vez a base_dir si base_dir esta vacio (opcional).
    """
    try:
        base = _base_dir()
        # Asegurar estructura portable junto al exe
        for sub in ["bases_g", "database", "backups_bases", "archivados_bd", "img", "copias", "anexion", "guia_anexion"]:
            (base / sub).mkdir(parents=True, exist_ok=True)
        # Asegurar User_data
        p = base / "database" / "User_data.db"
        if not p.exists():
            _crear_user_db_vacia(p)
        else:
            # validar tabla
            try:
                conn = sqlite3.connect(str(p))
                cur = conn.cursor()
                cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='Usuarios_database'")
                if not cur.fetchone():
                    conn.close()
                    _crear_user_db_vacia(p)
                else:
                    # verificar journal
                    try:
                        cur.execute("PRAGMA journal_mode;")
                        cur.fetchone()
                    except Exception:
                        pass
                    conn.close()
            except Exception:
                pass

        # Import opcional desde antigua ubicacion MI APP si portable vacio
        try:
            old_base_str = os.getenv("LOCALAPPDATA") or os.getenv("APPDATA")
            if old_base_str:
                old_base = Path(old_base_str) / "MI APP"
                if old_base.exists():
                    # solo si portable vacio
                    portable_bases = base / "bases_g"
                    portable_user = base / "database" / "User_data.db"
                    # importar bases si portable vacio y viejo tiene datos
                    try:
                        if old_base.exists() and (old_base / "bases_g").exists():
                            viejo_bases = old_base / "bases_g"
                            if any(viejo_bases.glob("*.db")) and not any(portable_bases.glob("*.db")):
                                logger.info(f"Importando bases desde antigua ubicacion {viejo_bases} -> {portable_bases}")
                                for db in viejo_bases.glob("*.db"):
                                    dest = portable_bases / db.name
                                    if not dest.exists():
                                        try:
                                            shutil.copy2(str(db), str(dest))
                                        except Exception:
                                            pass
                    except Exception:
                        pass
                    # importar User_data si portable vacio o solo con tabla vacia
                    try:
                        viejo_user = old_base / "User_data.db"
                        if viejo_user.exists() and viejo_user.stat().st_size > 0:
                            # si portable recien creado y viejo tiene usuarios, importar si portable tiene 0 usuarios
                            try:
                                conn = sqlite3.connect(str(portable_user))
                                cur = conn.cursor()
                                cur.execute("SELECT count(*) FROM Usuarios_database")
                                cnt = cur.fetchone()[0]
                                conn.close()
                                if cnt == 0:
                                    # verificar viejo tiene usuarios
                                    conn2 = sqlite3.connect(str(viejo_user))
                                    cur2 = conn2.cursor()
                                    cur2.execute("SELECT count(*) FROM Usuarios_database")
                                    cnt2 = cur2.fetchone()[0]
                                    conn2.close()
                                    if cnt2 > 0:
                                        logger.info(f"Importando User_data desde {viejo_user} -> {portable_user}")
                                        # backup portable vacio
                                        try:
                                            shutil.copy2(str(portable_user), str(portable_user) + ".bak")
                                        except Exception:
                                            pass
                                        shutil.copy2(str(viejo_user), str(portable_user))
                            except Exception:
                                pass
                    except Exception:
                        pass
        except Exception:
            pass

        # Crear carpetas auxiliares (ya hecho arriba)
    except Exception as e:
        logger.warning(f"migrar_si_necesario portable fallo: {e}")

def _migrar_db_file(origen: Path, destino: Path, force: bool = False):
    """Copiado simple portable con validacion"""
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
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

# Helpers adicionales para carpetas especificas junto al exe
def obtener_ruta_backups() -> str:
    return str(_asegurar_carpeta("backups_bases"))

def obtener_ruta_archivados() -> str:
    return str(_asegurar_carpeta("archivados_bd"))

def obtener_ruta_img() -> str:
    return str(_asegurar_carpeta("img"))

def obtener_ruta_database() -> str:
    return str(_asegurar_carpeta("database"))
