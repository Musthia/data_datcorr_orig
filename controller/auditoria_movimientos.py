"""Auditoría transaccional de cambios del campo estado."""
from __future__ import annotations
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

_CTX = threading.local()

def set_current_user(login: str | None):
    _CTX.login = (str(login).strip() if login else "sistema")

def current_user() -> str:
    return getattr(_CTX, "login", None) or "sistema"

def _register(conn):
    conn.create_function("dsh_current_user", 0, current_user)

def ensure_schema(conn):
    _register(conn)
    cols = {str(r[1]) for r in conn.execute("PRAGMA table_info(Datcorr_database)").fetchall()}
    if "estado" not in cols:
        return
    conn.execute("""CREATE TABLE IF NOT EXISTS MovimientosEstado (
      id_movimiento INTEGER PRIMARY KEY AUTOINCREMENT,
      id_registro INTEGER NOT NULL,
      tipo_identificador TEXT NOT NULL DEFAULT 'id_Datcorr_database',
      identificador_documental TEXT,
      estado_anterior TEXT, estado_nuevo TEXT,
      ocurrido_en_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
      usuario_login TEXT NOT NULL, origen TEXT NOT NULL DEFAULT 'sqlite-trigger')""")
    for sql in (
      "CREATE INDEX IF NOT EXISTS ix_mov_estado_fecha ON MovimientosEstado(ocurrido_en_utc)",
      "CREATE INDEX IF NOT EXISTS ix_mov_estado_registro ON MovimientosEstado(id_registro, ocurrido_en_utc)",
      "CREATE INDEX IF NOT EXISTS ix_mov_estado_usuario ON MovimientosEstado(usuario_login)",
      "CREATE INDEX IF NOT EXISTS ix_mov_estado_nuevo ON MovimientosEstado(estado_nuevo)"):
        conn.execute(sql)
    idcol = next((c for c in ('id_Datcorr_database', 'id_datcorr_database', 'id') if c in cols), None)
    if not idcol:
        return
    doccol = next((c for c in ('expediente', 'remito', 'parte_num', 'n_cuenta', 'registro') if c in cols), idcol)
    qid, qdoc = '"'+idcol.replace('"','""')+'"', '"'+doccol.replace('"','""')+'"'
    conn.execute("DROP TRIGGER IF EXISTS trg_datcorr_estado_auditoria")
    conn.execute(f"""CREATE TRIGGER trg_datcorr_estado_auditoria
      AFTER UPDATE OF estado ON Datcorr_database
      WHEN NOT (OLD.estado IS NEW.estado)
      BEGIN INSERT INTO MovimientosEstado
      (id_registro, identificador_documental, estado_anterior, estado_nuevo, usuario_login)
      VALUES (NEW.{qid}, CAST(NEW.{qdoc} AS TEXT), OLD.estado, NEW.estado, dsh_current_user()); END""")
    conn.commit()

def ensure_database(path):
    with sqlite3.connect(str(path), timeout=10) as conn: ensure_schema(conn)

def consultar_movimientos(base, *, inicio=None, fin=None, identificador=None, estado=None, usuario=None, limite=10000, mes=None, ano=None):
    from utils import obtener_ruta_db
    conn = sqlite3.connect(obtener_ruta_db(base), timeout=15); conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA busy_timeout=15000')
    try:
        ensure_schema(conn); where=[]; args=[]
        if inicio: where.append("ocurrido_en_utc >= ?"); args.append(inicio)
        if fin: where.append("ocurrido_en_utc < ?"); args.append(fin)
        if ano: where.append("substr(ocurrido_en_utc,1,4) = ?"); args.append(f"{int(ano):04d}")
        if mes: where.append("substr(ocurrido_en_utc,1,7) = ?"); args.append(str(mes) if isinstance(mes, str) else f"{int(ano):04d}-{int(mes):02d}")
        if identificador: where.append("(identificador_documental LIKE ? OR CAST(id_registro AS TEXT) LIKE ?)"); args += [f"%{identificador}%"]*2
        if estado: where.append("(estado_anterior = ? OR estado_nuevo = ?)"); args += [estado,estado]
        if usuario: where.append("usuario_login = ?"); args.append(usuario)
        sql="SELECT * FROM MovimientosEstado" + ((" WHERE "+" AND ".join(where)) if where else "") + " ORDER BY ocurrido_en_utc,id_movimiento LIMIT ?"
        args.append(int(limite)); return [dict(r) for r in conn.execute(sql,args)]
    finally: conn.close()

def movimientos_registro(base, id_registro): return consultar_movimientos(base, identificador=str(id_registro), limite=100000)

def resumen_movimientos(rows):
    from collections import Counter
    return {"total_movimientos":len(rows),"registros_unicos":len({r['id_registro'] for r in rows}),"por_usuario":dict(Counter(r['usuario_login'] for r in rows)),"por_estado_nuevo":dict(Counter(str(r['estado_nuevo'] or '') for r in rows)),"por_transicion":dict(Counter(f"{r['estado_anterior'] or ''} → {r['estado_nuevo'] or ''}" for r in rows))}

def exportar_movimientos_xlsx(path, base, rows, filtros=None):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb=Workbook(); ws=wb.active; ws.title='Detalle'; headers=['ID movimiento','ID registro','Identificador','Estado anterior','Estado nuevo','Fecha/hora UTC','Usuario','Origen']; ws.append(headers)
    for c in ws[1]: c.font=Font(bold=True)
    for r in rows: ws.append([r.get('id_movimiento'),r.get('id_registro'),r.get('identificador_documental'),r.get('estado_anterior'),r.get('estado_nuevo'),r.get('ocurrido_en_utc'),r.get('usuario_login'),r.get('origen')])
    s=resumen_movimientos(rows); wr=wb.create_sheet('Resumen estadístico'); wr.append(['Métrica','Valor']); wr.append(['Base',base]); wr.append(['Movimientos',s['total_movimientos']]); wr.append(['Registros únicos',s['registros_unicos']])
    for title,data in [('Por usuario',s['por_usuario']),('Por estado nuevo',s['por_estado_nuevo']),('Por transición',s['por_transicion'])]: wr.append([]); wr.append([title,'Cantidad']); [wr.append([k,v]) for k,v in data.items()]
    wi=wb.create_sheet('Información del reporte'); wi.append(['Campo','Valor']); wi.append(['Base',base]); wi.append(['Generado UTC',datetime.utcnow().isoformat()+'Z']); wi.append(['Filtros',str(filtros or {})]); wi.append(['Alcance','Movimientos registrados desde la instalación; no se inventó historial previo.'])
    for sh in wb.worksheets:
        sh.freeze_panes='A2'
        for col in sh.columns:
            col[0].parent.column_dimensions[col[0].column_letter].width=min(60,max(12,max(len(str(x.value or '')) for x in col)+2))
    wb.save(path); return path
