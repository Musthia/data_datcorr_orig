# controller/reportes_verificados.py
"""
Reportes de archivos verificados (movimientos posteriores al registro).

El estado VERIFICADO se normaliza para admitir variantes habituales de las
bases (mayúsculas/minúsculas, espacios, guiones y fecha incluida en el texto).
La fecha del movimiento se resuelve, en orden de preferencia, desde:
  1. auditoría MovimientosEstado (si está instalada y hay transición),
  2. columna egreso (la edición propone ahí la fecha/hora actual),
  3. fecha incluida en el propio texto del estado,
  4. columna registro (fecha de alta en la base).
"""

from __future__ import annotations

import os
import re
import sqlite3
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from typing import Any

from utils import obtener_ruta_db

PERIODOS = ("anual", "mensual", "semanal", "diario")

ETIQUETAS_PERIODO = {
    "anual": "Año",
    "mensual": "Mes",
    "semanal": "Semana (ISO, lunes)",
    "diario": "Día",
    "sin_fecha": "Sin fecha",
}

_VERIFICADO_RE = re.compile(r"^[\s\-\.\*]*VER(?:E)?IFICADO\b", re.IGNORECASE)
_ISO_RE = re.compile(r"(?<!\d)(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?!\d)")
_DMY_RE = re.compile(r"(?<!\d)(\d{1,2})[/-](\d{1,2})[/-](\d{4}|\d{2})(?!\d)")

_ORIGENES = ("auditoría", "egreso", "estado", "registro", "sin fecha")

# Filtro SQL temprano: reduce drásticamente las filas leídas en bases grandes.
# LTRIM admite variantes con espacios, guiones o puntos delante del estado.
_SQL_VERIFICADO = (
    "UPPER(LTRIM(COALESCE(estado, ''), ' -.*')) LIKE 'VERIFICADO%' "
    "OR UPPER(LTRIM(COALESCE(estado, ''), ' -.*')) LIKE 'VEREIFICADO%'"
)


def es_verificado(valor: Any) -> bool:
    """True para VERIFICADO y sus variantes (incluye el typo -VEREIFICADO)."""
    if valor is None:
        return False
    return bool(_VERIFICADO_RE.match(str(valor).strip()))


def extraer_fecha(valor: Any) -> datetime | None:
    """Extrae una fecha válida de textos como ISO, dd/mm/yyyy o '1- 27/03/2025'."""
    if valor is None:
        return None
    texto = str(valor).strip()
    if not texto or texto in {"-", "--", "SIN DATOS", "None"}:
        return None

    for patron, orden in ((_ISO_RE, "amd"), (_DMY_RE, "dmy")):
        match = patron.search(texto)
        if not match:
            continue
        a, b, c = (int(x) for x in match.groups())
        if orden == "amd":
            anio, mes, dia = a, b, c
        else:
            dia, mes, anio = a, b, c
        if anio < 100:
            anio += 2000 if anio < 70 else 1900
        try:
            return datetime(anio, mes, dia)
        except ValueError:
            continue
    return None


def etiqueta_periodo(periodo: str) -> str:
    return ETIQUETAS_PERIODO.get(periodo, str(periodo))


def columnas(base: str, ruta_db: str | None = None) -> list[str]:
    ruta = ruta_db or obtener_ruta_db(base)
    if not os.path.exists(ruta):
        return []
    conn = sqlite3.connect(ruta, timeout=15)
    try:
        return [str(fila[1]) for fila in conn.execute("PRAGMA table_info(Datcorr_database)")]
    finally:
        conn.close()


def _normalizar(texto: Any) -> str:
    descompuesto = unicodedata.normalize("NFD", "" if texto is None else str(texto).lower())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def _columna_id(cols: list[str]) -> str | None:
    return next((c for c in ("id_Datcorr_database", "id_datcorr_database", "id") if c in cols), None)


def _columna_identificador(cols: list[str]) -> str | None:
    candidatos = (
        "identificador", "expediente", "remito", "parte_num", "n_cuenta",
        "cuil_cuit", "documento", "denominacion", "denominaciones",
        "nombre_apellido", "legajo", "caja", "n_caja", "n_lote", "registro",
    )
    return next((c for c in candidatos if c in cols), None)


def _tiene_auditoria(conn: sqlite3.Connection) -> bool:
    return bool(
        conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='MovimientosEstado'"
        ).fetchone()
    )


def _mapa_auditoria_verificados(conn: sqlite3.Connection) -> dict[Any, datetime]:
    """Devuelve {id_registro: última fecha de transición a VERIFICADO}."""
    if not _tiene_auditoria(conn):
        return {}
    try:
        filas = conn.execute(
            "SELECT id_registro, estado_nuevo, ocurrido_en_utc FROM MovimientosEstado "
            "ORDER BY ocurrido_en_utc, id_movimiento"
        ).fetchall()
    except sqlite3.Error:
        return {}
    mapa: dict[Any, datetime] = {}
    for id_registro, estado, ocurrido in filas:
        if not es_verificado(estado):
            continue
        fecha = extraer_fecha(ocurrido)
        if fecha:
            mapa[id_registro] = fecha
    return mapa


def _resolver_fecha(
    fila: sqlite3.Row,
    cols: list[str],
    id_col: str | None,
    mapa_auditoria: dict[Any, datetime],
) -> tuple[datetime | None, str]:
    """Devuelve (fecha de movimiento, origen) según la jerarquía configurada."""
    fecha = None
    origen = "sin fecha"
    if id_col and mapa_auditoria:
        fecha = mapa_auditoria.get(fila[id_col])
        if fecha:
            origen = "auditoría"
    if not fecha and "egreso" in cols:
        fecha = extraer_fecha(fila["egreso"])
        if fecha:
            origen = "egreso"
    if not fecha:
        fecha = extraer_fecha(fila["estado"])
        if fecha:
            origen = "estado"
    if not fecha and "registro" in cols:
        fecha = extraer_fecha(fila["registro"])
        if fecha:
            origen = "registro"
    return fecha, origen


def _clave_periodo(fecha: datetime | None, periodo: str) -> str:
    if fecha is None:
        return "Sin fecha"
    if periodo == "anual":
        return f"{fecha.year:04d}"
    if periodo == "mensual":
        return f"{fecha.year:04d}-{fecha.month:02d}"
    if periodo == "semanal":
        anio, semana, _ = fecha.isocalendar()
        return f"{anio:04d}-S{semana:02d}"
    return fecha.strftime("%Y-%m-%d")


def _fecha_limite(valor: Any) -> date | None:
    if valor is None or valor == "":
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    dt = extraer_fecha(valor)
    return dt.date() if dt else None


def _coincide_busqueda(fila: sqlite3.Row, busqueda: str, campo: str) -> bool:
    if not busqueda:
        return True
    query = _normalizar(busqueda)
    if campo:
        texto = fila[campo] if campo in fila.keys() else None
        return query in _normalizar(texto)
    # Búsqueda libre por cualquier columna del registro.
    for valor in fila:
        if valor is not None and query in _normalizar(valor):
            return True
    return False


def generar_reporte_verificados(
    base: str,
    periodo: str = "anual",
    desde: Any = None,
    hasta: Any = None,
    busqueda: str = "",
    campo_busqueda: str = "",
    usar_auditoria: bool = True,
    ruta_db: str | None = None,
    limite_detalle: int = 10000,
) -> dict[str, Any]:
    """Genera el reporte de verificados agrupado por el periodo indicado."""
    if periodo not in PERIODOS:
        raise ValueError(f"Periodo no válido: {periodo}")

    ruta = ruta_db or obtener_ruta_db(base)
    if not os.path.exists(ruta):
        raise FileNotFoundError(ruta)

    cols = columnas(base, ruta)
    if "estado" not in cols:
        raise ValueError("La base no tiene columna 'estado'.")

    id_col = _columna_id(cols)
    doc_col = _columna_identificador(cols)
    limite_inf = _fecha_limite(desde)
    limite_sup = _fecha_limite(hasta)

    conn = sqlite3.connect(ruta, timeout=15)
    conn.row_factory = sqlite3.Row
    mapa_auditoria = _mapa_auditoria_verificados(conn) if usar_auditoria else {}
    resumen_conteos: dict[str, Counter] = defaultdict(Counter)
    detalle: list[dict[str, Any]] = []
    total = 0
    sin_egreso = 0
    truncado = False

    try:
        filas = conn.execute(
            f"SELECT * FROM Datcorr_database WHERE {_SQL_VERIFICADO}"
        ).fetchall()
        for fila in filas:
            if not es_verificado(fila["estado"]):
                continue
            if not _coincide_busqueda(fila, str(busqueda or "").strip(), campo_busqueda):
                continue

            fecha, origen = _resolver_fecha(fila, cols, id_col, mapa_auditoria)
            fecha_date = fecha.date() if fecha else None
            if limite_inf and (fecha_date is None or fecha_date < limite_inf):
                continue
            if limite_sup and (fecha_date is None or fecha_date > limite_sup):
                continue

            if "egreso" not in cols or not extraer_fecha(fila["egreso"]):
                sin_egreso += 1

            clave = _clave_periodo(fecha, periodo)
            total += 1
            resumen_conteos[clave]["total"] += 1
            resumen_conteos[clave][origen] += 1

            if len(detalle) < limite_detalle:
                detalle.append({
                    "id": fila[id_col] if id_col else total,
                    "identificador": (
                        str(fila[doc_col]) if doc_col and fila[doc_col] is not None else ""
                    ),
                    "estado": str(fila["estado"]),
                    "fecha": fecha.strftime("%d/%m/%Y") if fecha else "",
                    "origen": origen,
                    "periodo": clave,
                    "fila": {k: fila[k] for k in fila.keys()},
                })
            else:
                truncado = True
    finally:
        conn.close()

    claves = sorted(k for k in resumen_conteos if k != "Sin fecha")
    if "Sin fecha" in resumen_conteos:
        claves.append("Sin fecha")

    resumen = []
    for clave in claves:
        conteo = resumen_conteos[clave]
        item = {
            "periodo": clave,
            "total": conteo["total"],
            "porcentaje": round(conteo["total"] * 100 / total, 1) if total else 0.0,
        }
        for origen in _ORIGENES:
            item[origen] = conteo.get(origen, 0)
        resumen.append(item)

    por_origen = Counter()
    for conteo in resumen_conteos.values():
        for origen in _ORIGENES:
            por_origen[origen] += conteo.get(origen, 0)

    return {
        "modo": "periodo",
        "base": base,
        "periodo": periodo,
        "desde": desde,
        "hasta": hasta,
        "busqueda": busqueda,
        "campo_busqueda": campo_busqueda,
        "usar_auditoria": usar_auditoria,
        "columnas": cols,
        "total": total,
        "con_fecha": total - por_origen.get("sin fecha", 0),
        "sin_fecha": por_origen.get("sin fecha", 0),
        "sin_egreso": sin_egreso,
        "por_origen": dict(por_origen),
        "resumen": resumen,
        "detalle": detalle,
        "detalle_truncado": truncado,
    }


def _eventos_auditoria_por_id(conn: sqlite3.Connection) -> dict[Any, list[dict[str, Any]]]:
    """Carga en una sola consulta todos los movimientos de estado de la base."""
    if not _tiene_auditoria(conn):
        return {}
    try:
        filas = conn.execute(
            "SELECT id_registro, estado_anterior, estado_nuevo, ocurrido_en_utc, "
            "usuario_login, origen FROM MovimientosEstado "
            "ORDER BY ocurrido_en_utc, id_movimiento"
        ).fetchall()
    except sqlite3.Error:
        return {}
    eventos: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    for id_registro, anterior, nuevo, ocurrido, usuario, origen in filas:
        eventos[id_registro].append({
            "fecha": extraer_fecha(ocurrido),
            "origen": "auditoría",
            "tipo": "Cambio de estado",
            "estado_anterior": str(anterior or ""),
            "estado_nuevo": str(nuevo or ""),
            "usuario": str(usuario or ""),
            "detalle": f"{anterior or '(vacío)'} → {nuevo or '(vacío)'}",
            "origen_movimiento": str(origen or ""),
        })
    return dict(eventos)


def generar_historial_verificados(
    base: str,
    busqueda: str,
    campo_busqueda: str = "",
    desde: Any = None,
    hasta: Any = None,
    usar_auditoria: bool = True,
    ruta_db: str | None = None,
    limite: int = 500,
) -> dict[str, Any]:
    """Historial de uno o varios archivos verificados usando los mismos criterios.

    Para cada fila verificada que coincida con la búsqueda se construyen los
    eventos conocidos: alta (registro), movimiento (egreso), fecha incluida en
    el estado y cambios de estado de la auditoría. Si no hay auditoría (bases
    migradas), el historial se compone con los datos disponibles de la fila.
    """
    busqueda = str(busqueda or "").strip()
    if not busqueda:
        raise ValueError("Ingrese un identificador, nombre o ID para buscar el archivo.")

    ruta = ruta_db or obtener_ruta_db(base)
    if not os.path.exists(ruta):
        raise FileNotFoundError(ruta)
    cols = columnas(base, ruta)
    if "estado" not in cols:
        raise ValueError("La base no tiene columna 'estado'.")

    id_col = _columna_id(cols)
    doc_col = _columna_identificador(cols)
    limite_inf = _fecha_limite(desde)
    limite_sup = _fecha_limite(hasta)

    conn = sqlite3.connect(ruta, timeout=15)
    conn.row_factory = sqlite3.Row
    eventos_aud = _eventos_auditoria_por_id(conn) if usar_auditoria else {}
    mapa_auditoria: dict[Any, datetime] = {}
    for id_registro, eventos in eventos_aud.items():
        for evento in eventos:
            if es_verificado(evento["estado_nuevo"]) and evento["fecha"]:
                anterior = mapa_auditoria.get(id_registro)
                if anterior is None or evento["fecha"] > anterior:
                    mapa_auditoria[id_registro] = evento["fecha"]

    coincidencias: list[dict[str, Any]] = []
    eventos: list[dict[str, Any]] = []
    total = 0
    truncado = False

    try:
        filas = conn.execute(
            f"SELECT * FROM Datcorr_database WHERE {_SQL_VERIFICADO}"
        ).fetchall()
        for fila in filas:
            if not es_verificado(fila["estado"]):
                continue
            if not _coincide_busqueda(fila, busqueda, campo_busqueda):
                continue

            fecha_mov, origen = _resolver_fecha(fila, cols, id_col, mapa_auditoria)
            fecha_date = fecha_mov.date() if fecha_mov else None
            if limite_inf and (fecha_date is None or fecha_date < limite_inf):
                continue
            if limite_sup and (fecha_date is None or fecha_date > limite_sup):
                continue

            total += 1
            if len(coincidencias) >= limite:
                truncado = True
                continue

            id_valor = fila[id_col] if id_col else total
            identificador = (
                str(fila[doc_col]) if doc_col and fila[doc_col] is not None else str(id_valor)
            )
            estado_actual = str(fila["estado"])
            coincidencias.append({
                "id": id_valor,
                "identificador": identificador,
                "estado": estado_actual,
                "fecha": fecha_mov.strftime("%d/%m/%Y") if fecha_mov else "",
                "origen": origen,
                "fila": {k: fila[k] for k in fila.keys()},
            })

            eventos_fila: list[dict[str, Any]] = []
            if "registro" in cols:
                fecha_alta = extraer_fecha(fila["registro"])
                if fecha_alta:
                    eventos_fila.append({
                        "fecha": fecha_alta, "origen": "registro", "tipo": "Alta en base",
                        "estado_anterior": "", "estado_nuevo": "", "usuario": "",
                        "detalle": "Registro inicial en la base", "orden": 0,
                    })
            if "egreso" in cols:
                fecha_egreso = extraer_fecha(fila["egreso"])
                if fecha_egreso:
                    eventos_fila.append({
                        "fecha": fecha_egreso, "origen": "egreso", "tipo": "Movimiento / verificación",
                        "estado_anterior": "", "estado_nuevo": estado_actual, "usuario": "",
                        "detalle": f"Egreso registrado: {fila['egreso']}", "orden": 1,
                    })
            fecha_estado = extraer_fecha(fila["estado"])
            if fecha_estado:
                eventos_fila.append({
                    "fecha": fecha_estado, "origen": "estado", "tipo": "Fecha en el estado",
                    "estado_anterior": "", "estado_nuevo": estado_actual, "usuario": "",
                    "detalle": str(fila["estado"]), "orden": 2,
                })
            for evento in eventos_aud.get(id_valor, []):
                copia = dict(evento)
                copia["orden"] = 3
                eventos_fila.append(copia)

            for evento in eventos_fila:
                evento["id"] = id_valor
                evento["identificador"] = identificador
                evento["estado_actual"] = estado_actual
            eventos.extend(eventos_fila)
    finally:
        conn.close()

    eventos.sort(key=lambda e: (e["fecha"] or datetime.max, e["orden"], str(e["id"])))

    return {
        "modo": "historial",
        "base": base,
        "desde": desde,
        "hasta": hasta,
        "busqueda": busqueda,
        "campo_busqueda": campo_busqueda,
        "usar_auditoria": usar_auditoria,
        "columnas": cols,
        "total": total,
        "coincidencias": coincidencias,
        "eventos": eventos,
        "eventos_truncado": truncado,
    }


def _exportar_periodo_xlsx(path: str, reporte: dict[str, Any]) -> str:
    """Exporta el reporte por periodo con hojas Resumen, Detalle e Información."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    encabezado_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    encabezado_fill = PatternFill("solid", fgColor="2A2A2A")

    def preparar(ws, headers: list[str], filas: list[list[Any]]) -> None:
        ws.append(headers)
        for celda in ws[1]:
            celda.font = encabezado_font
            celda.fill = encabezado_fill
            celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for fila in filas:
            ws.append(fila)
        for idx, header in enumerate(headers, 1):
            ancho = max([len(str(header))] + [len(str(f[idx - 1] or "")) for f in filas]) + 3
            ws.column_dimensions[get_column_letter(idx)].width = min(60, max(12, ancho))
        ws.freeze_panes = "A2"
        if filas:
            ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(filas) + 1}"

    # Resumen por periodo
    ws = wb.active
    ws.title = "Resumen por periodo"
    headers = [
        etiqueta_periodo(reporte["periodo"]), "Verificados", "Porcentaje",
        "Auditoría", "Egreso", "Estado", "Registro", "Sin fecha",
    ]
    filas = [
        [
            item["periodo"], item["total"], f"{item['porcentaje']}%",
            item["auditoría"], item["egreso"], item["estado"],
            item["registro"], item["sin fecha"],
        ]
        for item in reporte["resumen"]
    ]
    preparar(ws, headers, filas)

    # Detalle (todas las columnas originales + datos calculados)
    ws = wb.create_sheet("Detalle")
    columnas_orig = reporte.get("columnas", [])
    headers = [
        "N°", etiqueta_periodo(reporte["periodo"]), "Fecha movimiento",
        "Origen fecha", "Estado", "Identificador", "ID",
    ] + [f"BD: {c}" for c in columnas_orig]
    filas = []
    for numero, item in enumerate(reporte["detalle"], 1):
        fila = [
            numero, item["periodo"], item["fecha"], item["origen"],
            item["estado"], item["identificador"], item["id"],
        ]
        fila += [item["fila"].get(c) for c in columnas_orig]
        filas.append(fila)
    preparar(ws, headers, filas)

    # Información / trazabilidad del reporte
    ws = wb.create_sheet("Información")
    filtros = [
        ("Base", reporte["base"]),
        ("Generado UTC", datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")),
        ("Periodo", etiqueta_periodo(reporte["periodo"])),
        ("Desde", str(reporte["desde"] or "")),
        ("Hasta", str(reporte["hasta"] or "")),
        ("Búsqueda", reporte["busqueda"] or "(ninguna)"),
        ("Buscar en", reporte["campo_busqueda"] or "Todos los campos"),
        ("Usar auditoría", "Sí" if reporte["usar_auditoria"] else "No"),
        ("Total verificados", reporte["total"]),
        ("Con fecha", reporte["con_fecha"]),
        ("Sin fecha", reporte["sin_fecha"]),
        ("Sin egreso con fecha", reporte.get("sin_egreso", 0)),
        ("Detalle truncado", "Sí" if reporte["detalle_truncado"] else "No"),
        ("Origen de fecha", "auditoría > egreso > texto del estado > registro"),
        ("Criterio VERIFICADO", "Estado que empieza con VERIFICADO (admite variantes y typo VEREIFICADO)"),
        ("Alcance", "Filas actualmente verificadas. La auditoría solo cubre cambios desde su instalación."),
    ]
    preparar(ws, ["Campo", "Valor"], [[k, v] for k, v in filtros])

    directorio = os.path.dirname(os.path.abspath(path))
    if directorio and not os.path.isdir(directorio):
        os.makedirs(directorio, exist_ok=True)
    wb.save(path)
    return path


def _exportar_historial_xlsx(path: str, reporte: dict[str, Any]) -> str:
    """Exporta el historial de archivos verificados a Excel."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    fuente = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    relleno = PatternFill("solid", fgColor="2A2A2A")

    def preparar(ws, headers: list[str], filas: list[list[Any]]) -> None:
        ws.append(headers)
        for celda in ws[1]:
            celda.font = fuente
            celda.fill = relleno
            celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for fila in filas:
            ws.append(fila)
        for idx, header in enumerate(headers, 1):
            ancho = max([len(str(header))] + [len(str(f[idx - 1] or "")) for f in filas]) + 3
            ws.column_dimensions[get_column_letter(idx)].width = min(60, max(12, ancho))
        ws.freeze_panes = "A2"
        if filas:
            ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(filas) + 1}"

    ws = wb.active
    ws.title = "Historial de movimientos"
    headers = [
        "N°", "ID", "Identificador", "Fecha", "Origen", "Tipo de evento",
        "Estado anterior", "Estado nuevo", "Estado actual", "Usuario", "Detalle",
    ]
    filas = []
    for numero, evento in enumerate(reporte["eventos"], 1):
        filas.append([
            numero, evento["id"], evento["identificador"],
            evento["fecha"].strftime("%d/%m/%Y") if evento["fecha"] else "Sin fecha",
            evento["origen"], evento["tipo"], evento["estado_anterior"],
            evento["estado_nuevo"], evento["estado_actual"], evento["usuario"],
            evento["detalle"],
        ])
    preparar(ws, headers, filas)

    ws = wb.create_sheet("Archivos encontrados")
    columnas_orig = reporte.get("columnas", [])
    headers = ["N°", "ID", "Identificador", "Estado", "Fecha movimiento", "Origen"] + [
        f"BD: {c}" for c in columnas_orig
    ]
    filas = []
    for numero, item in enumerate(reporte["coincidencias"], 1):
        fila = [
            numero, item["id"], item["identificador"], item["estado"],
            item["fecha"], item["origen"],
        ]
        fila += [item["fila"].get(c) for c in columnas_orig]
        filas.append(fila)
    preparar(ws, headers, filas)

    ws = wb.create_sheet("Información")
    filtros = [
        ("Base", reporte["base"]),
        ("Generado UTC", datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")),
        ("Modo", "Historial de archivo"),
        ("Desde", str(reporte["desde"] or "")),
        ("Hasta", str(reporte["hasta"] or "")),
        ("Búsqueda", reporte["busqueda"]),
        ("Buscar en", reporte["campo_busqueda"] or "Todos los campos"),
        ("Usar auditoría", "Sí" if reporte["usar_auditoria"] else "No"),
        ("Archivos encontrados", reporte["total"]),
        ("Eventos", len(reporte["eventos"])),
        ("Resultado truncado", "Sí" if reporte["eventos_truncado"] else "No"),
        ("Criterio VERIFICADO", "Estado que empieza con VERIFICADO (admite variantes y typo VEREIFICADO)"),
        ("Alcance", "Alta + egreso + fecha del estado + auditoría disponible. Sin auditoría, el historial usa los datos de la fila."),
    ]
    preparar(ws, ["Campo", "Valor"], [[k, v] for k, v in filtros])

    directorio = os.path.dirname(os.path.abspath(path))
    if directorio and not os.path.isdir(directorio):
        os.makedirs(directorio, exist_ok=True)
    wb.save(path)
    return path


def exportar_reporte_xlsx(path: str, reporte: dict[str, Any]) -> str:
    """Despacha la exportación según el modo del reporte."""
    if reporte.get("modo") == "historial":
        return _exportar_historial_xlsx(path, reporte)
    return _exportar_periodo_xlsx(path, reporte)
