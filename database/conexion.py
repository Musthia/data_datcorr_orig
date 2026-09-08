# database/conexion.py
"""
Única puerta de acceso a SQLite para DATCORR (Plan Rector v11.0).
WAL verificado, sin check_same_thread, fail-closed, con contexto.
"""
import sqlite3
import logging
from contextlib import contextmanager
from pathlib import Path

logger = logging.getLogger(__name__)

@contextmanager
def get_conn(ruta_db: str | Path):
    """
    Abre conexión SQLite con WAL verificado.
    Uso: with get_conn(str(ruta)) as conn: conn.execute(...); conn.commit()
    - No usa check_same_thread=False (1 hilo → 1 conexión)
    - Verifica que journal_mode sea wal, si no raise
    """
    ruta = str(ruta_db)
    conn = sqlite3.connect(ruta, timeout=5.0)
    try:
        # Habilitar y VERIFICAR WAL (fail-closed, no fallback silencioso)
        mode = conn.execute("PRAGMA journal_mode=WAL;").fetchone()[0]
        if mode.lower() != "wal":
            raise RuntimeError(f"WAL no habilitado para {ruta}: SQLite devolvió {mode}")
        conn.execute("PRAGMA synchronous=NORMAL;")  # documentado: FULL si datos críticos
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA busy_timeout=5000;")
        conn.execute("PRAGMA cache_size=-64000;")
        # Verificar que quedó en WAL
        mode2 = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        if mode2.lower() != "wal":
            raise RuntimeError(f"WAL no persistió para {ruta}: {mode2}")
        yield conn
        # commit lo hace el caller; no autocommit aquí
    finally:
        try:
            conn.close()
        except Exception:
            pass

def get_conn_raw(ruta_db: str | Path) -> sqlite3.Connection:
    """Compat: retorna conn ya configurada (caller debe cerrar). Preferir contextmanager."""
    ruta = str(ruta_db)
    conn = sqlite3.connect(ruta, timeout=5.0)
    mode = conn.execute("PRAGMA journal_mode=WAL;").fetchone()[0]
    if mode.lower() != "wal":
        conn.close()
        raise RuntimeError(f"WAL no habilitado para {ruta}: {mode}")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn
