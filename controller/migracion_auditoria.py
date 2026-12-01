"""Migración segura de auditoría para bases externas descubiertas en producción."""
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import logging
import os
import sqlite3

from controller.auditoria_movimientos import ensure_schema

log = logging.getLogger(__name__)


def _validacion_completa_solicitada() -> bool:
    """``PRAGMA quick_check`` lee todo el archivo; sólo se usa si se pide explícitamente."""
    return os.environ.get("DATCORR_VALIDACION_COMPLETA", "").strip().lower() in {
        "1", "true", "si", "sí", "yes", "on"
    }


def _backup_db(origen: Path, carpeta: Path) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    destino = carpeta / f"{origen.stem}.pre_auditoria_{stamp}.db"
    # Evita colisiones en el improbable caso de dos migraciones en el mismo segundo.
    n = 1
    while destino.exists():
        destino = carpeta / f"{origen.stem}.pre_auditoria_{stamp}_{n}.db"
        n += 1
    src = sqlite3.connect(str(origen), timeout=30)
    dst = sqlite3.connect(str(destino), timeout=30)
    try:
        src.backup(dst)
    finally:
        dst.close(); src.close()
    return destino


def migrar_base(ruta: Path, *, crear_backup: bool = True, carpeta_respaldos: Path | None = None,
                validacion_completa: bool | None = None) -> dict:
    resultado = {'ruta': str(ruta), 'estado': 'omitida', 'backup': None, 'detalle': ''}
    if not ruta.is_file() or ruta.name.startswith('.'):
        resultado['detalle'] = 'No es un archivo de base válido'
        return resultado
    if validacion_completa is None:
        validacion_completa = _validacion_completa_solicitada()
    conn = sqlite3.connect(str(ruta), timeout=30)
    try:
        if validacion_completa:
            check = conn.execute('PRAGMA quick_check').fetchone()
            if not check or str(check[0]).lower() != 'ok':
                resultado.update(estado='error', detalle='quick_check no OK')
                return resultado
        # Sin quick_check: la consulta a sqlite_master ya detecta cabeceras
        # corruptas o esquemas incompatibles leyendo sólo páginas de esquema.
        tabla = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='Datcorr_database'").fetchone()
        if not tabla:
            resultado['detalle'] = 'No contiene Datcorr_database'
            return resultado
        cols = {r[1] for r in conn.execute('PRAGMA table_info(Datcorr_database)')}
        if 'estado' not in cols:
            resultado['detalle'] = 'Datcorr_database no contiene estado'
            return resultado
        # Una fila de muestra detecta daño evidente sin escanear la base completa.
        conn.execute('SELECT 1 FROM Datcorr_database LIMIT 1').fetchone()
        ya = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='MovimientosEstado'").fetchone()
        if not ya and crear_backup:
            backup = _backup_db(ruta, carpeta_respaldos or ruta.parent.parent / 'backups_bases')
            resultado['backup'] = str(backup)
        ensure_schema(conn)
        resultado.update(estado='actualizada' if not ya else 'vigente', detalle='Auditoría instalada; no se generó historial previo')
        return resultado
    except Exception as exc:
        conn.rollback()
        resultado.update(estado='error', detalle=str(exc))
        log.exception('No se pudo migrar %s', ruta)
        return resultado
    finally:
        conn.close()


def migrar_bases_auditoria(carpeta: str | Path, *, crear_backup: bool = True,
                           carpeta_respaldos: str | Path | None = None,
                           validacion_completa: bool | None = None) -> list[dict]:
    """Descubre y migra todos los .db; guarda respaldos fuera de la carpeta de bases."""
    raiz = Path(carpeta)
    respaldos = Path(carpeta_respaldos) if carpeta_respaldos else raiz.parent / 'backups_bases'
    if not raiz.is_dir():
        raise FileNotFoundError(f'No existe la carpeta de bases: {raiz}')
    resultados = []
    for ruta in sorted(raiz.glob('*.db')):
        # No tocar copias de migración creadas por este proceso.
        if '.pre_auditoria_' in ruta.name:
            continue
        resultados.append(migrar_base(
            ruta,
            crear_backup=crear_backup,
            carpeta_respaldos=respaldos,
            validacion_completa=validacion_completa,
        ))
    return resultados
