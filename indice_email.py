# -*- coding: utf-8 -*-
"""Índice SQLite sobre el manifiesto del particionador (paso 3).

El manifiesto (manifest.jsonl) ya trae por mensaje: id, offsets, fecha,
archivo, offset_parte y cabeceras. Este módulo:

1. construye indice.db con tabla `correos` (+ info de adjuntos, que
   requiere abrir solo la parte que contiene cada mensaje),
2. ofrece búsquedas LIKE instantáneas (FTS5 llega en el paso 4),
3. permite resolver (archivo, offset) para abrir únicamente el MBOX
   que contiene cada resultado.

Uso consola:
    python indice_email.py manifest.jsonl [--db indice.db]
    python indice_email.py manifest.jsonl --buscar "factura" [--limite 50]
"""

from __future__ import annotations

import argparse
import html as _html
import json
import os
import re
import sqlite3
import sys
from email import policy
from email.parser import BytesParser
from pathlib import Path


SCHEMA = """
CREATE TABLE IF NOT EXISTS correos(
    id INTEGER PRIMARY KEY,
    fecha TEXT,
    anio INTEGER,
    mes INTEGER,
    remitente TEXT DEFAULT '',
    destinatarios TEXT DEFAULT '',
    asunto TEXT DEFAULT '',
    message_id TEXT DEFAULT '',
    etiquetas TEXT DEFAULT '',
    archivo TEXT NOT NULL,
    offset_ini INTEGER,
    offset_fin INTEGER,
    offset_parte INTEGER,
    bytes INTEGER,
    tiene_adjuntos INTEGER DEFAULT 0,
    adjuntos TEXT DEFAULT '[]'
);
CREATE INDEX IF NOT EXISTS idx_correos_fecha ON correos(fecha);
CREATE INDEX IF NOT EXISTS idx_correos_remitente ON correos(remitente);
CREATE INDEX IF NOT EXISTS idx_correos_asunto ON correos(asunto);
CREATE INDEX IF NOT EXISTS idx_correos_archivo ON correos(archivo);
CREATE INDEX IF NOT EXISTS idx_correos_anio_mes ON correos(anio, mes);
CREATE TABLE IF NOT EXISTS meta(
    clave TEXT PRIMARY KEY,
    valor TEXT
);
"""

HEADER_PARSER = BytesParser(policy=policy.default)
LOTE_INSERT = 500
CUERPO_MAX = 100_000  # tope por mensaje para no inflar el FTS
ADJUNTO_TEXTO_MAX = 50_000  # tope por adjunto
ADJUNTO_BYTES_MAX = 64 * 1024 * 1024  # payloads mayores se omiten

# FTS5: búsqueda full-text en asunto/cuerpo/remitente/adjuntos.
# remove_diacritics 2 = insensible a tildes (mercaderia = mercadería).
SCHEMA_FTS = """
CREATE VIRTUAL TABLE IF NOT EXISTS correos_fts USING fts5(
    asunto, cuerpo, remitente, adjuntos, adjuntos_texto,
    id UNINDEXED,
    tokenize = "unicode61 remove_diacritics 2"
);
"""

SCHEMA_CACHE = """
CREATE TABLE IF NOT EXISTS adjuntos_cache(
    hash TEXT PRIMARY KEY,
    texto TEXT,
    tipo TEXT,
    bytes INTEGER
);
"""


class CanceladoError(RuntimeError):
    pass


def _conectar(db_path: str | os.PathLike) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
    except Exception:
        pass
    return conn


def _adjuntos_de(raw: bytes) -> list:
    """Nombres/tipos de adjuntos sin cargar payloads en RAM dos veces."""
    try:
        msg = HEADER_PARSER.parsebytes(raw)
    except Exception:
        return []
    info = []
    try:
        if not msg.is_multipart():
            return info
        for part in msg.iter_attachments():
            try:
                info.append({
                    "nombre": part.get_filename() or "(sin nombre)",
                    "tipo": part.get_content_type(),
                })
            except Exception:
                continue
    except Exception:
        pass
    return info


def _cuerpo_de(raw: bytes) -> str:
    """Texto del cuerpo (plano; si solo hay HTML lo convierte a texto)."""
    try:
        msg = HEADER_PARSER.parsebytes(raw)
    except Exception:
        return ""
    plano, html_texto = "", ""
    try:
        if msg.is_multipart():
            for part in msg.walk():
                if part.is_multipart():
                    continue
                if (part.get_content_disposition() or "").lower() \
                        == "attachment":
                    continue
                try:
                    texto = part.get_content()
                except Exception:
                    continue
                if not isinstance(texto, str):
                    continue
                ctype = part.get_content_type()
                if ctype == "text/plain" and not plano:
                    plano = texto
                elif ctype == "text/html" and not html_texto:
                    html_texto = texto
        else:
            try:
                texto = msg.get_content()
                if isinstance(texto, str):
                    if msg.get_content_type() == "text/html":
                        html_texto = texto
                    else:
                        plano = texto
            except Exception:
                pass
    except Exception:
        pass
    texto = plano or ""
    if not texto and html_texto:
        try:
            t = re.sub(r"(?i)<(script|style)[^>]*>.*?</\1>", " ",
                       html_texto, flags=re.DOTALL)
            t = re.sub(r"(?i)<br\s*/?>", "\n", t)
            t = re.sub(r"(?i)</p\s*>", "\n\n", t)
            t = re.sub(r"<[^>]+>", "", t)
            texto = _html.unescape(t)
        except Exception:
            texto = ""
    return texto[:CUERPO_MAX]


def _analizar_raw(raw: bytes) -> tuple:
    """Un solo parseo del mensaje -> (adjuntos, cuerpo).

    Recorre el árbol una vez: separa adjuntos (nombre/tipo, sin
    payload) y el mejor texto (plano; si solo hay HTML lo convierte).
    """
    try:
        msg = HEADER_PARSER.parsebytes(raw)
    except Exception:
        return [], ""
    adjuntos, plano, html_texto = [], "", ""
    try:
        if msg.is_multipart():
            for part in msg.walk():
                if part.is_multipart():
                    continue
                try:
                    disp = (part.get_content_disposition() or "").lower()
                except Exception:
                    disp = ""
                if disp == "attachment":
                    try:
                        adjuntos.append({
                            "nombre": part.get_filename() or "(sin nombre)",
                            "tipo": part.get_content_type(),
                        })
                    except Exception:
                        continue
                    continue
                try:
                    texto = part.get_content()
                except Exception:
                    continue
                if not isinstance(texto, str):
                    continue
                ctype = part.get_content_type()
                if ctype == "text/plain" and not plano:
                    plano = texto
                elif ctype == "text/html" and not html_texto:
                    html_texto = texto
        else:
            try:
                texto = msg.get_content()
                if isinstance(texto, str):
                    if msg.get_content_type() == "text/html":
                        html_texto = texto
                    else:
                        plano = texto
            except Exception:
                pass
    except Exception:
        pass
    texto = plano or ""
    if not texto and html_texto:
        try:
            t = re.sub(r"(?i)<(script|style)[^>]*>.*?</\1>", " ",
                       html_texto, flags=re.DOTALL)
            t = re.sub(r"(?i)<br\s*/?>", "\n", t)
            t = re.sub(r"(?i)</p\s*>", "\n\n", t)
            t = re.sub(r"<[^>]+>", "", t)
            texto = _html.unescape(t)
        except Exception:
            texto = ""
    return adjuntos, texto[:CUERPO_MAX]


def _texto_txt(payload: bytes) -> str:
    try:
        return payload.decode("utf-8")
    except Exception:
        try:
            return payload.decode("latin-1")
        except Exception:
            return ""


def _texto_pdf(payload: bytes) -> str:
    try:
        import pymupdf
    except ImportError:
        return ""
    try:
        doc = pymupdf.open(stream=bytes(payload), filetype="pdf")
        try:
            return "\n".join(p.get_text("text") or "" for p in doc)
        finally:
            doc.close()
    except Exception:
        return ""


def _texto_docx(payload: bytes) -> str:
    """Texto de Word sin dependencias: zip + w:t."""
    import io
    import zipfile
    import xml.etree.ElementTree as ET
    try:
        with zipfile.ZipFile(io.BytesIO(bytes(payload))) as z:
            try:
                xml_data = z.read("word/document.xml")
            except KeyError:
                return ""
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        root = ET.fromstring(xml_data)
        paras = []
        for p in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
            txt = "".join(
                t.text or "" for t in p.iter(
                    "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"))
            if txt.strip():
                paras.append(txt)
        del ns
        return "\n".join(paras)
    except Exception:
        return ""


def _texto_xlsx(payload: bytes) -> str:
    """Texto y números de Excel sin dependencias: sharedStrings + celdas."""
    import io
    import re as _re
    import zipfile
    import xml.etree.ElementTree as ET
    try:
        with zipfile.ZipFile(io.BytesIO(bytes(payload))) as z:
            nombres = z.namelist()
            compartidas: list[str] = []
            for n in nombres:
                if n == "xl/sharedStrings.xml":
                    try:
                        root = ET.fromstring(z.read(n))
                        for si in root.iter():
                            if si.tag.endswith("}t"):
                                compartidas.append(si.text or "")
                    except Exception:
                        pass
                    break
            trozos: list[str] = []
            for n in sorted(nombres):
                if not (n.startswith("xl/worksheets/sheet") and n.endswith(".xml")):
                    continue
                try:
                    root = ET.fromstring(z.read(n))
                except Exception:
                    continue
                for c in root.iter():
                    tag = c.tag
                    if not (tag.endswith("}c") or tag == "c"):
                        continue
                    tipo = c.attrib.get("t", "")
                    v = None
                    t_inl = None
                    for h in c:
                        if h.tag.endswith("}v") or h.tag == "v":
                            v = h.text
                        if h.tag.endswith("}is") or h.tag == "is":
                            t_inl = "".join(
                                x.text or "" for x in h.iter()
                                if x.tag.endswith("}t") or x.tag == "t")
                    if tipo == "s" and v is not None:
                        try:
                            trozos.append(compartidas[int(v)])
                        except Exception:
                            pass
                    elif t_inl:
                        trozos.append(t_inl)
                    elif v:
                        trozos.append(v)
            texto = " ".join(t for t in trozos if t and t.strip())
            return _re.sub(r"\s+", " ", texto)
    except Exception:
        return ""


def _extraer_texto_adjunto(nombre: str, tipo: str,
                           payload: bytes) -> str:
    """Texto extraíble según tipo. '' si el formato no se procesa."""
    nl = (nombre or "").lower()
    tl = (tipo or "").lower()
    if tl.startswith("text/") or nl.endswith(
            (".txt", ".csv", ".log", ".md", ".eml", ".json")):
        texto = _texto_txt(payload)
    elif tl == "application/pdf" or nl.endswith(".pdf"):
        texto = _texto_pdf(payload)
    elif nl.endswith(".docx") or tl.endswith(
            ".wordprocessingml.document"):
        texto = _texto_docx(payload)
    elif nl.endswith(".xlsx") or tl.endswith(".spreadsheetml.sheet"):
        texto = _texto_xlsx(payload)
    else:
        return ""
    return (texto or "")[:ADJUNTO_TEXTO_MAX]


def _texto_adjuntos(raw: bytes, conn=None) -> str:
    """Texto concatenado de adjuntos con caché por hash (persistida).

    conn: conexión sqlite con tabla adjuntos_cache (o None = sin caché).
    No reprocesa un payload cuyo hash ya está cacheado.
    """
    import hashlib
    try:
        msg = HEADER_PARSER.parsebytes(raw)
    except Exception:
        return ""
    if not msg.is_multipart():
        return ""
    partes = []
    try:
        for part in msg.iter_attachments():
            try:
                nombre = part.get_filename() or "(sin nombre)"
                tipo = part.get_content_type()
                data = part.get_content()
            except Exception:
                continue
            if isinstance(data, str):
                payload = data.encode("utf-8", "replace")
            elif isinstance(data, (bytes, bytearray)):
                payload = bytes(data)
            else:
                continue
            if not payload or len(payload) > ADJUNTO_BYTES_MAX:
                continue
            h = hashlib.sha256(payload).hexdigest()
            texto = None
            if conn is not None:
                try:
                    r = conn.execute(
                        "SELECT texto FROM adjuntos_cache WHERE hash=?",
                        (h,)).fetchone()
                    if r is not None:
                        texto = r[0] or ""
                except Exception:
                    texto = None
            if texto is None:
                texto = _extraer_texto_adjunto(nombre, tipo, payload)
                if conn is not None:
                    try:
                        conn.execute(
                            "INSERT OR IGNORE INTO adjuntos_cache"
                            "(hash, texto, tipo, bytes) VALUES(?,?,?,?)",
                            (h, texto, tipo, len(payload)))
                    except Exception:
                        pass
            if texto and texto.strip():
                partes.append(texto)
    except Exception:
        pass
    return "\n\n".join(partes)[:CUERPO_MAX]


def construir_indice(manifest_path: str | os.PathLike,
                     db_path: str | os.PathLike | None = None,
                     callback_progreso=None,
                     cancelar=None,
                     con_fts: bool = True,
                     con_adjuntos_texto: bool = True) -> dict:
    """Crea indice.db desde manifest.jsonl. Devuelve stats.

    callback_progreso(actual, total). Abre cada parte una sola vez y
    lee los mensajes en orden de offset (secuencial). Con con_fts
    también puebla correos_fts (cuerpo/asunto) en la misma pasada.
    """
    manifest_path = Path(manifest_path).expanduser().resolve()
    if not manifest_path.exists():
        raise FileNotFoundError(f"No existe el manifiesto: {manifest_path}")
    base = manifest_path.parent
    if db_path is None:
        db_path = base / "indice.db"
    db_path = Path(db_path).expanduser().resolve()

    # 1) leer manifiesto y agrupar por archivo (ordenado por offset)
    por_archivo: dict[str, list] = {}
    total = 0
    with manifest_path.open("r", encoding="utf-8") as fh:
        for linea in fh:
            linea = linea.strip()
            if not linea:
                continue
            reg = json.loads(linea)
            por_archivo.setdefault(reg.get("archivo", ""), []).append(reg)
            total += 1
    for regs in por_archivo.values():
        regs.sort(key=lambda r: (r.get("offset_parte") or 0))

    if db_path.exists():
        db_path.unlink()
    conn = _conectar(db_path)
    try:
        conn.executescript(SCHEMA)
        conn.executescript(SCHEMA_CACHE)
        if con_fts:
            conn.executescript(SCHEMA_FTS)
            conn.execute("DELETE FROM correos_fts")
        lote = []
        lote_fts = []
        hechos = 0
        con_adjuntos = 0

        def _volcar():
            tocado = False
            if lote:
                conn.executemany(
                    """INSERT INTO correos(id, fecha, anio, mes, remitente,
                       destinatarios, asunto, message_id, etiquetas, archivo,
                       offset_ini, offset_fin, offset_parte, bytes,
                       tiene_adjuntos, adjuntos)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", lote)
                lote.clear()
                tocado = True
            if lote_fts:
                conn.executemany(
                    "INSERT INTO correos_fts(id, asunto, cuerpo, remitente,"
                    " adjuntos, adjuntos_texto) VALUES(?,?,?,?,?,?)",
                    lote_fts)
                lote_fts.clear()
                tocado = True
            if tocado:
                conn.commit()

        for archivo, regs in sorted(por_archivo.items()):
            parte = base / archivo
            if not parte.exists():
                raise FileNotFoundError(
                    f"No existe la parte del manifiesto: {parte}")
            with parte.open("rb") as fh:
                for reg in regs:
                    if cancelar and cancelar():
                        raise CanceladoError("Índice cancelado.")
                    off = int(reg.get("offset_parte") or 0)
                    tam = int(reg.get("bytes") or 0)
                    adjuntos: list = []
                    cuerpo = ""
                    texto_adj = ""
                    if tam > 0:
                        try:
                            fh.seek(off)
                            raw = fh.read(tam)
                            adjuntos, cuerpo = _analizar_raw(raw)
                            if con_fts and con_adjuntos_texto and adjuntos:
                                texto_adj = _texto_adjuntos(raw, conn)
                        except Exception:
                            adjuntos, cuerpo = [], ""
                    etiquetas = reg.get("labels") or []
                    nombres_adj = " ".join(
                        a.get("nombre", "") for a in adjuntos)
                    lote.append((
                        int(reg.get("id")),
                        reg.get("fecha"),
                        reg.get("anio"),
                        reg.get("mes"),
                        reg.get("from", ""),
                        reg.get("to", ""),
                        reg.get("subject", ""),
                        reg.get("message_id", ""),
                        ",".join(etiquetas),
                        archivo,
                        reg.get("offset_ini"),
                        reg.get("offset_fin"),
                        off,
                        tam,
                        1 if adjuntos else 0,
                        json.dumps(adjuntos, ensure_ascii=False),
                    ))
                    if con_fts:
                        lote_fts.append((
                            int(reg.get("id")),
                            reg.get("subject", ""),
                            cuerpo,
                            reg.get("from", ""),
                            nombres_adj,
                            texto_adj,
                        ))
                    if adjuntos:
                        con_adjuntos += 1
                    hechos += 1
                    if len(lote) >= LOTE_INSERT:
                        _volcar()
                    if callback_progreso and (hechos % 25 == 0
                                             or hechos == total):
                        callback_progreso(hechos, total)
        _volcar()
        conn.execute("INSERT OR REPLACE INTO meta(clave, valor) VALUES"
                     "('version','1'),('manifiesto',?),('mensajes',?),"
                     "('fts',?),('adjuntos_texto',?)",
                     (str(manifest_path), str(hechos),
                      "1" if con_fts else "0",
                      "1" if (con_fts and con_adjuntos_texto) else "0"))
        conn.commit()
    finally:
        conn.close()

    return {"db": str(db_path), "mensajes": hechos,
            "con_adjuntos": con_adjuntos, "partes": len(por_archivo),
            "fts": bool(con_fts),
            "adjuntos_texto": bool(con_fts and con_adjuntos_texto)}


def contar(db_path: str | os.PathLike) -> int:
    conn = _conectar(db_path)
    try:
        return conn.execute("SELECT COUNT(*) FROM correos").fetchone()[0]
    finally:
        conn.close()


def buscar(db_path: str | os.PathLike, texto: str, limite: int = 5000,
           ambito_archivo: str | None = None) -> list:
    """Búsqueda LIKE en remitente/destinatarios/asunto/etiquetas.

    ambito_archivo: prefijo de archivo, ej '2024/01' (carpeta del árbol).
    Devuelve lista de dicts (id, fecha, remitente, asunto, archivo...).
    """
    q = f"%{texto}%"
    sql = ("""SELECT id, fecha, remitente, destinatarios, asunto,
                     etiquetas, archivo, offset_parte
              FROM correos
              WHERE (remitente LIKE ? OR destinatarios LIKE ?
                     OR asunto LIKE ? OR etiquetas LIKE ?)""")
    params: list = [q, q, q, q]
    if ambito_archivo:
        sql += " AND archivo LIKE ?"
        params.append(f"{ambito_archivo}%")
    sql += " ORDER BY fecha, id LIMIT ?"
    params.append(int(limite))
    conn = _conectar(db_path)
    try:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def tiene_fts(db_path: str | os.PathLike) -> bool:
    """True si el índice trae tabla FTS con contenido."""
    conn = _conectar(db_path)
    try:
        r = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name='correos_fts'").fetchone()
        if not r:
            return False
        n = conn.execute("SELECT COUNT(*) FROM correos_fts").fetchone()[0]
        return n > 0
    except Exception:
        return False
    finally:
        conn.close()


def consulta_fts(texto: str) -> str:
    """Escapa texto libre a consulta FTS5 (tokens literales en AND)."""
    toks = []
    for t in str(texto or "").split():
        t = t.replace('"', '""')
        if t:
            toks.append(f'"{t}"')
    return " ".join(toks) if toks else '""'


def buscar_fts(db_path: str | os.PathLike, texto: str,
               limite: int = 5000,
               ambito_archivo: str | None = None) -> list:
    """Full-text en asunto/cuerpo/remitente/adjuntos, rankeado por bm25.

    Devuelve dicts con snippet (fragmento con «» en la coincidencia).
    """
    q = consulta_fts(texto)
    if not q.strip('"'):
        return []
    sql = ("""SELECT c.id, c.fecha, c.remitente, c.destinatarios, c.asunto,
                     c.etiquetas, c.archivo, c.offset_parte,
                     snippet(correos_fts, 1, '«', '»', ' … ', 24) AS fragmento,
                     snippet(correos_fts, 4, '«', '»', ' … ', 24)
                       AS fragmento_adj,
                     bm25(correos_fts) AS rank
              FROM correos_fts
              JOIN correos c ON c.id = correos_fts.id
              WHERE correos_fts MATCH ?""")
    params: list = [q]
    if ambito_archivo:
        sql += " AND c.archivo LIKE ?"
        params.append(f"{ambito_archivo}%")
    sql += " ORDER BY rank LIMIT ?"
    params.append(int(limite))
    conn = _conectar(db_path)
    try:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def _fts_columnas(conn) -> list:
    try:
        return [r[1] for r in conn.execute(
            "PRAGMA table_info(correos_fts)").fetchall()]
    except Exception:
        return []


def construir_fts(db_path: str | os.PathLike,
                  callback_progreso=None,
                  cancelar=None,
                  con_adjuntos_texto: bool = True) -> dict:
    """Crea/reconstruye correos_fts en un indice.db existente (sin FTS).

    Lee los bytes de cada mensaje desde sus partes (una sola pasada).
    Si la tabla FTS es de un esquema anterior, se recrea.
    """
    db_path = Path(db_path).expanduser().resolve()
    base = db_path.parent
    conn = _conectar(db_path)
    try:
        n = conn.execute("SELECT COUNT(*) FROM correos").fetchone()[0]
        cols = _fts_columnas(conn)
        if "correos_fts" not in [
                r[0] for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'")]:
            cols = []
        if cols and "adjuntos_texto" not in cols:
            conn.execute("DROP TABLE correos_fts")
            cols = []
        if not cols:
            conn.executescript(SCHEMA_FTS)
        conn.executescript(SCHEMA_CACHE)
        conn.execute("DELETE FROM correos_fts")
        conn.commit()
        filas = conn.execute(
            "SELECT id, asunto, remitente, archivo, offset_parte, bytes,"
            " adjuntos FROM correos ORDER BY id").fetchall()
    finally:
        conn.close()

    conn = _conectar(db_path)
    hechos = 0
    try:
        lote = []
        parte_actual = None
        fh = None
        try:
            for f in filas:
                if cancelar and cancelar():
                    raise CanceladoError("FTS cancelado.")
                if f["archivo"] != parte_actual:
                    if fh is not None:
                        fh.close()
                    parte_actual = f["archivo"]
                    fh = (base / parte_actual).open("rb")
                cuerpo, nombres, cuerpo_adj = "", "", ""
                try:
                    tam = int(f["bytes"] or 0)
                    if tam > 0:
                        fh.seek(int(f["offset_parte"] or 0))
                        raw = fh.read(tam)
                        _adj, cuerpo = _analizar_raw(raw)
                        nombres = " ".join(a.get("nombre", "")
                                           for a in _adj)
                        if con_adjuntos_texto and _adj:
                            cuerpo_adj = _texto_adjuntos(raw, conn)
                    elif f["adjuntos"]:
                        try:
                            nombres = " ".join(
                                a.get("nombre", "")
                                for a in json.loads(f["adjuntos"]))
                        except Exception:
                            pass
                except Exception:
                    pass
                lote.append((int(f["id"]), f["asunto"] or "", cuerpo,
                             f["remitente"] or "", nombres, cuerpo_adj))
                hechos += 1
                if len(lote) >= LOTE_INSERT:
                    conn.executemany(
                        "INSERT INTO correos_fts(id, asunto, cuerpo,"
                        " remitente, adjuntos, adjuntos_texto)"
                        " VALUES(?,?,?,?,?,?)", lote)
                    conn.commit()
                    lote = []
                if callback_progreso and (hechos % 25 == 0 or hechos == n):
                    callback_progreso(hechos, n)
            if lote:
                conn.executemany(
                    "INSERT INTO correos_fts(id, asunto, cuerpo, remitente,"
                    " adjuntos, adjuntos_texto) VALUES(?,?,?,?,?,?)", lote)
                conn.commit()
        finally:
            if fh is not None:
                fh.close()
        conn.execute("INSERT OR REPLACE INTO meta(clave, valor) "
                     "VALUES('fts','1'),('adjuntos_texto','1')")
        conn.commit()
    finally:
        conn.close()
    return {"db": str(db_path), "fts_mensajes": hechos}


def obtener(db_path: str | os.PathLike, ident: int) -> dict | None:
    conn = _conectar(db_path)
    try:
        r = conn.execute("SELECT * FROM correos WHERE id=?",
                         (int(ident),)).fetchone()
        return dict(r) if r else None
    finally:
        conn.close()


def carpetas(db_path: str | os.PathLike) -> list:
    """[(carpeta 'YYYY/MM'|'sin_fecha', cantidad)] para el árbol."""
    conn = _conectar(db_path)
    try:
        filas = conn.execute(
            """SELECT COALESCE(anio, ''), COALESCE(mes, ''), COUNT(*)
               FROM correos GROUP BY anio, mes ORDER BY anio, mes""",
        ).fetchall()
        out = []
        for anio, mes, n in filas:
            if anio == "" or anio is None:
                out.append(("sin_fecha", n))
            else:
                out.append((f"{int(anio):04d}/{int(mes or 1):02d}", n))
        return out
    finally:
        conn.close()


def listar(db_path: str | os.PathLike, limite: int = 20000,
           desde: int = 0) -> list:
    conn = _conectar(db_path)
    try:
        return [dict(r) for r in conn.execute(
            """SELECT id, fecha, remitente, destinatarios, asunto,
                      etiquetas, archivo, offset_parte
               FROM correos ORDER BY id LIMIT ? OFFSET ?""",
            (int(limite), int(desde))).fetchall()]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Registro de sets (mbox original <-> particionado + índice)
# ---------------------------------------------------------------------------
# Permite usar SOLO el particionado/indexado sin releer jamás el .mbox
# original, dar de alta nuevos mbox y eliminar el original cuando el
# set está verificado completo.

NOMBRE_REGISTRO = "email_sets.json"


def ruta_registro(base_dir: str | os.PathLike | None = None) -> str:
    """Ruta de email_sets.json (junto a recursos/ del proyecto o exe)."""
    if base_dir is None:
        import sys as _sys
        if getattr(_sys, 'frozen', False):
            import os as _os
            base_dir = _os.path.dirname(_sys.executable)
        else:
            base_dir = Path(__file__).resolve().parent
    return str(Path(base_dir) / "recursos" / NOMBRE_REGISTRO)


def cargar_sets(base_dir=None) -> list:
    try:
        ruta = ruta_registro(base_dir)
        if not os.path.exists(ruta):
            return []
        with open(ruta, "r", encoding="utf-8") as fh:
            datos = json.load(fh)
        return datos if isinstance(datos, list) else []
    except Exception:
        return []


def guardar_sets(sets: list, base_dir=None) -> str:
    ruta = ruta_registro(base_dir)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as fh:
        json.dump(sets, fh, ensure_ascii=False, indent=2)
    return ruta


def estado_set(s: dict) -> dict:
    """Estado calculado: existe original / particionado / índice."""
    base = s.get("base") or ""
    mbox = s.get("mbox") or ""
    db = os.path.join(base, "indice.db") if base else ""
    manifest = os.path.join(base, "manifest.jsonl") if base else ""
    return {
        "nombre": s.get("nombre", ""),
        "mbox_existe": bool(mbox) and os.path.exists(mbox),
        "base_existe": bool(base) and os.path.isdir(base),
        "manifest_existe": bool(manifest) and os.path.exists(manifest),
        "db_existe": bool(db) and os.path.exists(db),
        "base": base,
        "mbox": mbox,
        "db": db,
    }


def verificar_set_rapida(base: str, db: str) -> dict:
    """Verifica particionado completo SIN releer los 5 GB.

    Compara: líneas de manifiesto == filas del índice y suma de bytes
    del manifiesto == suma de tamaños de las partes en disco.
    """
    manifest = os.path.join(base, "manifest.jsonl")
    if not os.path.exists(manifest):
        return {"ok": False, "motivo": "sin manifest.jsonl"}
    if not os.path.exists(db):
        return {"ok": False, "motivo": "sin indice.db"}
    n_man, suma_bytes = 0, 0
    archivos = set()
    with open(manifest, "r", encoding="utf-8") as fh:
        for linea in fh:
            linea = linea.strip()
            if not linea:
                continue
            try:
                reg = json.loads(linea)
            except Exception:
                return {"ok": False, "motivo": "manifiesto corrupto"}
            n_man += 1
            suma_bytes += int(reg.get("bytes") or 0)
            archivos.add(reg.get("archivo", ""))
    try:
        n_db = contar(db)
    except Exception as e:
        return {"ok": False, "motivo": f"índice ilegible: {e}"}
    if n_man != n_db:
        return {"ok": False,
                "motivo": f"manifiesto {n_man} != índice {n_db}"}
    suma_partes = 0
    faltan = []
    for a in archivos:
        p = os.path.join(base, a)
        if not os.path.exists(p):
            faltan.append(a)
        else:
            suma_partes += os.path.getsize(p)
    if faltan:
        return {"ok": False, "motivo": f"faltan {len(faltan)} partes"}
    if suma_partes != suma_bytes:
        return {"ok": False,
                "motivo": f"bytes partes {suma_partes} != manifiesto "
                          f"{suma_bytes}"}
    return {"ok": True, "mensajes": n_man, "bytes": suma_bytes,
            "partes": len(archivos)}


def eliminar_original_verificado(set_entry: dict) -> dict:
    """Elimina el .mbox original solo si el set está verificado completo.

    Además comprueba que el original actual coincide con el que generó
    el particionado (manifest_info.json: origen + bytes).
    Devuelve {eliminado, bytes_liberados, ...}. Lanza RuntimeError si no.
    """
    mbox = set_entry.get("mbox") or ""
    base = set_entry.get("base") or ""
    if not mbox or not os.path.exists(mbox):
        raise RuntimeError("El original ya no existe.")
    ver = verificar_set_rapida(base, os.path.join(base, "indice.db"))
    if not ver.get("ok"):
        raise RuntimeError(f"Set no verificado: {ver.get('motivo')}")
    try:
        with open(os.path.join(base, "manifest_info.json"),
                  "r", encoding="utf-8") as fh:
            info = json.load(fh)
    except Exception:
        raise RuntimeError("Sin manifest_info.json: no se puede validar.")
    origen = os.path.abspath(info.get("origen", ""))
    if os.path.abspath(mbox) != origen:
        raise RuntimeError("El original no es el que generó este set.")
    tam_actual = os.path.getsize(mbox)
    if tam_actual != int(info.get("bytes_original", -1)):
        raise RuntimeError(
            f"El original cambió ({tam_actual} != "
            f"{info.get('bytes_original')} bytes).")
    os.remove(mbox)
    return {"eliminado": mbox, "bytes_liberados": tam_actual,
            "mensajes": ver["mensajes"]}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Índice SQLite desde manifest.jsonl del particionador.")
    parser.add_argument("manifiesto", help="Ruta a manifest.jsonl.")
    parser.add_argument("--db", default=None,
                        help="Destino (por defecto: indice.db junto al manifiesto).")
    parser.add_argument("--buscar", default=None,
                        help="Texto a buscar tras construir (prueba rápida).")
    parser.add_argument("--limite", type=int, default=50)
    parser.add_argument("--sin-fts", action="store_true",
                        help="No construir la tabla FTS (solo SQLite base).")
    parser.add_argument("--sin-adjuntos-texto", action="store_true",
                        help="No extraer texto de adjuntos al FTS.")
    args = parser.parse_args()
    try:
        info = construir_indice(args.manifiesto, args.db,
                                callback_progreso=lambda a, t: print(
                                    f"\rIndexando: {a:,}/{t:,}", end="",
                                    flush=True),
                                con_fts=not args.sin_fts,
                                con_adjuntos_texto=not args.sin_adjuntos_texto)
        print(f"\nOK: {info['mensajes']:,} mensajes, "
              f"{info['con_adjuntos']:,} con adjuntos, "
              f"FTS={'sí' if info['fts'] else 'no'}, "
              f"adj.texto={'sí' if info.get('adjuntos_texto') else 'no'} "
              f"-> {info['db']}")
        if args.buscar:
            if tiene_fts(info["db"]):
                res = buscar_fts(info["db"], args.buscar,
                                 limite=args.limite)
                print(f"FTS5 para '{args.buscar}': {len(res)}")
                for r in res[:args.limite]:
                    print(f"  #{r['id']} | {r['asunto'][:60]} "
                          f"| {r['fragmento'][:100]}")
            else:
                res = buscar(info["db"], args.buscar, limite=args.limite)
                print(f"LIKE para '{args.buscar}': {len(res)}")
                for r in res[:args.limite]:
                    print(f"  #{r['id']} {r['fecha'] or ''} | "
                          f"{r['remitente'][:40]} | {r['asunto'][:60]} "
                          f"[{r['archivo']}]")
        return 0
    except CanceladoError as e:
        print(f"\nCANCELADO: {e}")
        return 130
    except Exception as e:
        print(f"\nERROR: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
