# database/conexion.py
"""
Única puerta de acceso a SQLite para DATCORR (Plan Rector v11.0).
WAL verificado, manejo robusto para red (SMB/UNC) y diagnósticos disk I/O.
"""
import sqlite3
import logging
import os
import sys
from contextlib import contextmanager
from pathlib import Path

logger = logging.getLogger(__name__)

def _es_ruta_red(ruta: str) -> bool:
    r"""Detecta si la ruta está en red (UNC \\server\share o unidad mapeada de red)."""
    try:
        # UNC directo
        if ruta.startswith("\\\\"):
            return True
        # Unidad mapeada: verificar tipo de unidad en Windows
        if os.name == "nt":
            # Obtener letra de unidad si existe (ej C:\, Z:\)
            drive = os.path.splitdrive(os.path.abspath(ruta))[0]
            if drive:
                try:
                    import ctypes
                    # GetDriveTypeW: 0 Unknown, 1 NoRoot, 2 Removable, 3 Fixed, 4 Remote, 5 CD, 6 RAM
                    drive_type = ctypes.windll.kernel32.GetDriveTypeW(drive + "\\")
                    if drive_type == 4:  # DRIVE_REMOTE
                        return True
                except Exception:
                    pass
                # Fallback: verificar si la ruta contiene indicio de red via os.path.ismount? no fiable
                # Heurística: si la ruta absoluta contiene \\ al inicio ya capturada arriba
                pass
        # Heurística adicional: si el exe está en red, la DB también lo estará
        # No podemos detectar todo, pero WAL sobre SMB es problemático, así que si hay duda preferimos DELETE
        # Comprobar si la carpeta padre no es escribible para wal/shm ya es síntoma, no anticipamos
        return False
    except Exception:
        return False

def _diagnostico_io(ruta: str) -> str:
    """Genera mensaje de diagnóstico para disk I/O error."""
    msgs = []
    try:
        p = Path(ruta)
        parent = p.parent
        msgs.append(f"Ruta DB: {ruta}")
        msgs.append(f"Existe DB: {p.exists()} (tamaño: {p.stat().st_size if p.exists() else 'N/A'} bytes)")
        msgs.append(f"Carpeta padre: {parent} existe={parent.exists()}")
        # Permisos
        try:
            writable = os.access(str(parent), os.W_OK)
            msgs.append(f"Carpeta escribible: {writable}")
        except Exception as e:
            msgs.append(f"Error chequeando permisos carpeta: {e}")
        try:
            if p.exists():
                writable_file = os.access(str(p), os.W_OK)
                msgs.append(f"Archivo DB escribible: {writable_file}")
                # Atributo solo lectura en Windows
                try:
                    import stat
                    is_readonly = not (p.stat().st_mode & stat.S_IWRITE)
                    msgs.append(f"Solo lectura (atributo): {is_readonly}")
                except Exception:
                    pass
        except Exception as e:
            msgs.append(f"Error chequeando permisos archivo: {e}")
        # Espacio libre
        try:
            import shutil
            total, used, free = shutil.disk_usage(str(parent))
            msgs.append(f"Espacio libre: {free // (1024*1024)} MB / {total // (1024*1024)} MB total")
            if free < 10 * 1024 * 1024:
                msgs.append("¡ALERTA: Disco con poco espacio (<10MB) puede causar disk I/O error!")
        except Exception as e:
            msgs.append(f"Error chequeando espacio: {e}")
        # Archivos wal/shm
        try:
            wal = Path(str(ruta) + "-wal")
            shm = Path(str(ruta) + "-shm")
            msgs.append(f"WAL existe: {wal.exists()} ({wal.stat().st_size if wal.exists() else 'N/A'} bytes)")
            msgs.append(f"SHM existe: {shm.exists()} ({shm.stat().st_size if shm.exists() else 'N/A'} bytes)")
            if wal.exists():
                try:
                    wal_writable = os.access(str(wal), os.W_OK)
                    msgs.append(f"WAL escribible: {wal_writable}")
                except Exception:
                    pass
        except Exception as e:
            msgs.append(f"Error chequeando WAL/SHM: {e}")
        # Red?
        try:
            es_red = _es_ruta_red(ruta)
            msgs.append(f"Ruta en red (SMB/UNC): {es_red}")
            if es_red:
                msgs.append("NOTA: SQLite WAL sobre red SMB es inestable y causa disk I/O error. Se usará DELETE.")
        except Exception:
            pass
        # Proceso que bloquea (si hay lock)
        msgs.append("Sugerencias:")
        msgs.append("- Cierre otras instancias de la app en la red que usen la misma DB.")
        msgs.append("- Verifique que la carpeta NO esté en OneDrive/Dropbox sincronizando.")
        msgs.append("- Desactive antivirus que bloquee .db-wal")
        msgs.append("- Ejecute la app localmente (no desde \\\\server\\share) o copie bases_g a disco local.")
    except Exception as e:
        msgs.append(f"Error generando diagnóstico: {e}")
    return "\n".join(msgs)

@contextmanager
def get_conn(ruta_db: str | Path):
    """
    Abre conexión SQLite con manejo robusto de WAL/DELETE y diagnóstico disk I/O.
    - En ruta local: intenta WAL (óptimo), verifica y falla si no persiste.
    - En ruta de red (UNC o unidad mapeada): usa DELETE directamente (WAL inestable sobre SMB).
    - Aumenta timeout/busy_timeout para red.
    - Ante disk I/O error, genera diagnóstico detallado y re-lanza con contexto.
    """
    ruta = str(ruta_db)
    es_red = _es_ruta_red(ruta)
    # Timeout más largo en red (10s) vs local (5s)
    timeout = 10.0 if es_red else 5.0
    conn = None
    try:
        conn = sqlite3.connect(ruta, timeout=timeout)
    except sqlite3.OperationalError as e:
        # Error al abrir (disk I/O al abrir)
        diag = _diagnostico_io(ruta)
        logger.error(f"sqlite connect failed para {ruta}: {e}\n{diag}")
        raise RuntimeError(f"Error al abrir DB (disk I/O): {e}\n\n{diag}") from e

    try:
        # Configuración base
        if es_red:
            # En red: DELETE es seguro, WAL falla
            try:
                mode = conn.execute("PRAGMA journal_mode=DELETE;").fetchone()[0]
                logger.info(f"Ruta en red detectada, journal_mode={mode} para {ruta}")
            except Exception as e:
                logger.warning(f"No se pudo setear DELETE para red {ruta}: {e}")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            conn.execute("PRAGMA busy_timeout=10000;")
            conn.execute("PRAGMA cache_size=-64000;")
            from controller.auditoria_movimientos import ensure_schema
            ensure_schema(conn)
            # No verificar persistencia estricta en red
            yield conn
        else:
            # Local: intentar WAL con diagnóstico
            try:
                mode = conn.execute("PRAGMA journal_mode=WAL;").fetchone()[0]
            except sqlite3.OperationalError as e:
                # Disk I/O al intentar WAL (permisos, red, etc.)
                diag = _diagnostico_io(ruta)
                logger.error(f"PRAGMA journal_mode=WAL falló para {ruta}: {e}\n{diag}")
                # Fallback a DELETE si WAL falla por I/O (mejor que crash)
                try:
                    logger.warning(f"Fallback a DELETE tras fallo WAL para {ruta}")
                    mode_fb = conn.execute("PRAGMA journal_mode=DELETE;").fetchone()[0]
                    conn.execute("PRAGMA synchronous=NORMAL;")
                    conn.execute("PRAGMA foreign_keys=ON;")
                    conn.execute("PRAGMA busy_timeout=5000;")
                    conn.execute("PRAGMA cache_size=-64000;")
                    from controller.auditoria_movimientos import ensure_schema
                    ensure_schema(conn)
                    yield conn
                    return
                except Exception:
                    raise RuntimeError(f"WAL no habilitado y fallback DELETE falló para {ruta}: {e}\n\n{diag}") from e
            if mode.lower() != "wal":
                # No es WAL, intentar diagnosticar pero permitir fallback en local si es necesario
                diag = _diagnostico_io(ruta)
                logger.warning(f"WAL no habilitado para {ruta}: devolvió {mode}\n{diag}")
                # Si no es WAL por I/O, fallback a DELETE
                if "disk" in str(mode).lower() or "error" in str(mode).lower():
                    raise RuntimeError(f"WAL no habilitado para {ruta}: SQLite devolvió {mode}\n\n{diag}")
                # Si simplemente no es WAL (ej. otra config), intentar forzar DELETE como fallback
                # Pero mantenemos fail-closed para local si realmente no es WAL y no hay error I/O
                # Permitimos DELETE solo si WAL explícitamente falla
                raise RuntimeError(f"WAL no habilitado para {ruta}: SQLite devolvió {mode}\n\n{diag}")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            conn.execute("PRAGMA busy_timeout=5000;")
            conn.execute("PRAGMA cache_size=-64000;")
            from controller.auditoria_movimientos import ensure_schema
            ensure_schema(conn)
            # Verificar persistencia
            try:
                mode2 = conn.execute("PRAGMA journal_mode;").fetchone()[0]
            except sqlite3.OperationalError as e:
                diag = _diagnostico_io(ruta)
                logger.error(f"PRAGMA journal_mode verify falló para {ruta}: {e}\n{diag}")
                raise RuntimeError(f"WAL no persistió para {ruta}: {e}\n\n{diag}") from e
            if mode2.lower() != "wal":
                diag = _diagnostico_io(ruta)
                raise RuntimeError(f"WAL no persistió para {ruta}: {mode2}\n\n{diag}")
            yield conn
    except sqlite3.OperationalError as e:
        # Capturar disk I/O / readonly / lock en cualquier PRAGMA o yield
        msg = str(e).lower()
        if any(k in msg for k in ["disk i/o", "disk", "readonly", "read-only", "attempt to write", "unable to open"]):
            diag = _diagnostico_io(ruta)
            logger.error(f"sqlite I/O error para {ruta}: {e}\n{diag}")
            raise RuntimeError(f"sqlite I/O error: {e}\n\n--- Diagnóstico ---\n{diag}\n\nSolución: verifique permisos de escritura en la carpeta, cierre otras PCs que tengan la DB abierta por red, y evite ejecutar la app desde una carpeta compartida \\\\server\\share. Copie la carpeta del exe a C:\\ local. Ejecute asegurar_permisos_bases() o quite el atributo solo-lectura.") from e
        raise
    finally:
        try:
            if conn:
                conn.close()
        except Exception:
            pass

def get_conn_raw(ruta_db: str | Path) -> sqlite3.Connection:
    """Compat: retorna conn ya configurada (caller debe cerrar). Maneja red con DELETE."""
    ruta = str(ruta_db)
    es_red = _es_ruta_red(ruta)
    timeout = 10.0 if es_red else 5.0
    try:
        conn = sqlite3.connect(ruta, timeout=timeout)
    except sqlite3.OperationalError as e:
        diag = _diagnostico_io(ruta)
        raise RuntimeError(f"Error al abrir DB (disk I/O): {e}\n\n{diag}") from e

    try:
        if es_red:
            conn.execute("PRAGMA journal_mode=DELETE;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            conn.execute("PRAGMA busy_timeout=10000;")
        else:
            mode = conn.execute("PRAGMA journal_mode=WAL;").fetchone()[0]
            if mode.lower() != "wal":
                # Intentar fallback a DELETE si WAL falla por I/O, sino error
                diag = _diagnostico_io(ruta)
                # Si es red mal detectada, fallback silencioso
                try:
                    conn.execute("PRAGMA journal_mode=DELETE;")
                    logger.warning(f"get_conn_raw WAL falló ({mode}), fallback DELETE para {ruta}")
                except Exception:
                    conn.close()
                    raise RuntimeError(f"WAL no habilitado para {ruta}: {mode}\n\n{diag}")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            conn.execute("PRAGMA busy_timeout=5000;")
        from controller.auditoria_movimientos import ensure_schema
        ensure_schema(conn)
        return conn
    except sqlite3.OperationalError as e:
        msg = str(e).lower()
        if any(k in msg for k in ["disk i/o", "disk", "readonly", "read-only", "attempt to write", "unable to open"]):
            diag = _diagnostico_io(ruta)
            try:
                conn.close()
            except Exception:
                pass
            raise RuntimeError(f"sqlite I/O error: {e}\n\n--- Diagnóstico ---\n{diag}") from e
        try:
            conn.close()
        except Exception:
            pass
        raise
