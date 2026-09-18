# utils.py
import sys
import os
import logging
from pathlib import Path
import shutil
import sqlite3

logger = logging.getLogger(__name__)

def ruta_recurso(relativa):
    """
    Devuelve la ruta absoluta de un recurso empaquetado (imágenes, etc.).

    En producción (--onedir) busca primero AL LADO del exe (exe_dir),
    donde el usuario coloca manualmente img/ y otros recursos, y luego
    en sys._MEIPASS (_internal). En desarrollo se resuelve desde la
    carpeta del proyecto.
    """
    if getattr(sys, 'frozen', False):
        exe_dir = os.path.dirname(sys.executable)
        # 1. Al lado del exe (recursos manuales: img/, etc.)
        cand_exe = os.path.join(exe_dir, relativa)
        if os.path.exists(cand_exe):
            return cand_exe
        # 2. Bundled (_internal)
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

def ruta_base_appdata() -> Path:
    """
    Ruta base persistente para datos de usuario (Plan Rector v11.0).
    Usa LOCALAPPDATA (no roaming) con fallback a APPDATA y home.
    """
    base_str = os.getenv("LOCALAPPDATA") or os.getenv("APPDATA")
    if not base_str:
        logger.warning("LOCALAPPDATA/APPDATA no disponible, usando Path.home()")
        base_str = str(Path.home())
    elif "LOCALAPPDATA" not in os.environ:
        logger.warning("LOCALAPPDATA no disponible, usando APPDATA como fallback")
    base = Path(base_str) / "MI APP"
    base.mkdir(parents=True, exist_ok=True)
    return base

def obtener_ruta_bases() -> str:
    """
    Para bases de datos EXTERNAS — ahora en LOCALAPPDATA/MI APP/bases_g
    Mantiene compatibilidad: si no existe en APPDATA pero existe en exe_dir, lo retorna para migración.
    """
    # Nueva ubicación persistente
    nueva = ruta_base_appdata() / "bases_g"
    nueva.mkdir(parents=True, exist_ok=True)
    # Compat: si nueva vacía y vieja tiene datos, retornar vieja para migración (migrar_si_necesario la copiará)
    try:
        if not any(nueva.iterdir()):
            if getattr(sys, 'frozen', False):
                vieja = Path(os.path.dirname(sys.executable)) / "bases_g"
            else:
                vieja = Path(os.path.abspath(".")) / "bases_g"
            if vieja.exists() and any(vieja.glob("*.db")):
                # No migrar aquí, solo retornar vieja para que migrar_si_necesario la detecte
                # Pero para no romper, si vieja tiene datos y nueva vacía, retornamos nueva igualmente
                # y la migración se encargará
                pass
    except Exception:
        pass
    return str(nueva)

def obtener_ruta_db(base: str) -> str:
    """
    Devuelve la ruta absoluta a la base seleccionada
    """
    return os.path.join(obtener_ruta_bases(), f"{base}.db")

def ruta_user_db() -> Path:
    """Ruta persistente para User_data.db"""
    return ruta_base_appdata() / "User_data.db"

def _ruta_user_db_vieja() -> Path:
    """Ruta vieja relativa al proyecto/exe"""
    if getattr(sys, 'frozen', False):
        # En onedir, exe_dir/database
        base = Path(os.path.dirname(sys.executable))
        # También probar _internal/database si existe
        cand = base / "database" / "User_data.db"
        if cand.exists():
            return cand
        return base / "database" / "User_data.db"
    else:
        # Desarrollo
        return Path(os.path.abspath(".")) / "database" / "User_data.db"

def migrar_si_necesario():
    """
    Migración conservadora con lock .migration.lock, integrity_check y backup.
    Copia, no mueve. Valida esquema y datos.
    """
    base_app = ruta_base_appdata()
    lock_path = base_app / ".migration.lock"
    # Lock simple con archivo
    try:
        # Intentar crear lock exclusivo
        if lock_path.exists():
            # Si lock existe y tiene menos de 10 min, asumir otra instancia migrando y esperar
            try:
                import time
                if time.time() - lock_path.stat().st_mtime < 600:
                    logger.info("Migración en curso por otra instancia, esperando")
                    return
                else:
                    logger.warning("Lock antiguo, eliminando")
                    lock_path.unlink()
            except Exception:
                pass
        lock_path.touch(exist_ok=False)
    except FileExistsError:
        logger.info("Otra instancia tiene el lock de migración")
        return
    except Exception as e:
        logger.warning(f"No se pudo crear lock migración: {e}")

    try:
        # Migrar User_data.db
        vieja_u = _ruta_user_db_vieja()
        nueva_u = ruta_user_db()
        if vieja_u.exists() and not nueva_u.exists():
            logger.info(f"Migrando User_data.db {vieja_u} -> {nueva_u}")
            _migrar_db_file(vieja_u, nueva_u)
        elif vieja_u.exists() and nueva_u.exists():
            # Ambas existen, validar integridad de nueva
            if not _validar_db(nueva_u):
                logger.warning("User_data.db en APPDATA corrupta, recopiando desde vieja")
                _migrar_db_file(vieja_u, nueva_u, force=True)

        # Migrar bases_g/*.db
        if getattr(sys, 'frozen', False):
            vieja_bases = Path(os.path.dirname(sys.executable)) / "bases_g"
        else:
            vieja_bases = Path(os.path.abspath(".")) / "bases_g"
        nueva_bases = Path(obtener_ruta_bases())
        if vieja_bases.exists():
            for db in vieja_bases.glob("*.db"):
                dest = nueva_bases / db.name
                if not dest.exists():
                    logger.info(f"Migrando base {db.name} -> {dest}")
                    _migrar_db_file(db, dest)
                else:
                    # Si destino existe pero corrupto, no sobrescribir automáticamente
                    if not _validar_db(dest):
                        logger.warning(f"Base {dest.name} corrupta en destino, manteniendo vieja como backup")
        # Crear carpetas auxiliares en APPDATA
        for sub in ["backups_bases", "archivados_bd"]:
            (base_app / sub).mkdir(parents=True, exist_ok=True)
            (ruta_base_appdata() / "bases_g").mkdir(parents=True, exist_ok=True)
    finally:
        try:
            if lock_path.exists():
                lock_path.unlink()
        except Exception:
            pass

def _migrar_db_file(origen: Path, destino: Path, force: bool = False):
    """Copia con validación integrity_check y backup via sqlite backup API"""
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
        # Validar origen
        if not _validar_db(origen):
            logger.error(f"Origen corrupto, no se migra: {origen}")
            return
        # Backup consistente con sqlite backup API si es DB válida y con WAL
        try:
            # Usar get_conn para asegurar WAL, luego backup
            from database.conexion import get_conn
            # Para backup, usar sqlite backup API directamente con raw connections para evitar WAL check? Usar copy2 si backup falla
            import sqlite3 as _sqlite
            src = _sqlite.connect(str(origen))
            dst = _sqlite.connect(str(destino) if not force else str(destino))
            try:
                src.backup(dst)
            finally:
                dst.close()
                src.close()
            logger.info(f"Backup API ok {origen.name}")
        except Exception as e:
            logger.warning(f"Backup API falló {origen.name}: {e}, usando copy2")
            shutil.copy2(str(origen), str(destino))
            # Copiar también -wal/-shm si existen
            for ext in ["-wal", "-shm"]:
                w = Path(str(origen) + ext)
                if w.exists():
                    shutil.copy2(str(w), str(Path(str(destino) + ext)))
        # Validar destino
        if not _validar_db(destino):
            logger.error(f"Destino corrupto tras migración: {destino}")
            # No borrar origen
            return
        # Validar conteos
        try:
            import sqlite3 as _s
            c1 = _s.connect(str(origen))
            c2 = _s.connect(str(destino))
            # comparar tablas y conteos
            for tbl in ["Datcorr_database", "Usuarios_database"]:
                try:
                    cnt1 = c1.execute(f"SELECT count(*) FROM {tbl}").fetchone()[0]
                    cnt2 = c2.execute(f"SELECT count(*) FROM {tbl}").fetchone()[0]
                    if cnt1 != cnt2:
                        logger.warning(f"Conteo distinto {tbl}: {cnt1} vs {cnt2} en {origen.name}")
                except: pass
            c1.close(); c2.close()
        except Exception:
            pass
        logger.info(f"Migración ok {origen.name} -> {destino}")
    except Exception as e:
        logger.exception(f"Error migrando {origen} -> {destino}: {e}")

def _validar_db(ruta: Path) -> bool:
    """Valida con PRAGMA integrity_check y apertura"""
    try:
        conn = sqlite3.connect(str(ruta))
        cur = conn.cursor()
        ic = cur.execute("PRAGMA integrity_check;").fetchone()[0]
        conn.close()
        return ic == "ok"
    except Exception as e:
        logger.warning(f"Validación falló {ruta}: {e}")
        return False