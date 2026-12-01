# controller/estadisticas.py
"""
Módulo de estadísticas con promedios y datos agregados por base.

Cada función devuelve un diccionario con métricas promedio y porcentajes,
adaptado a las columnas específicas de cada base de datos.
"""

import os
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime

from utils import obtener_ruta_db


def _conexion(base):
    ruta = obtener_ruta_db(base)
    if not os.path.exists(ruta):
        return None
    return sqlite3.connect(ruta)


def _columnas(base):
    conn = _conexion(base)
    if not conn:
        return []
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(Datcorr_database)")
    cols = [row[1] for row in cur.fetchall()]
    conn.close()
    return cols


def _ejecutar(base, sql, params=None):
    conn = _conexion(base)
    if not conn:
        return []
    cur = conn.cursor()
    cur.execute(sql, params or [])
    rows = cur.fetchall()
    conn.close()
    return rows


def _parsear_fecha(valor):
    if not valor or not isinstance(valor, str):
        return None
    texto = valor.strip()
    # El campo registro ahora guarda "fecha/hora - nombre de sesión"; se prueba
    # primero el texto completo (compatibilidad) y luego sólo la fecha.
    candidatos = [texto]
    if " - " in texto:
        candidatos.append(texto.split(" - ", 1)[0].strip())
    for candidato in candidatos:
        for fmt in (
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%d/%m/%Y %H:%M:%S",
            "%d/%m/%Y %H:%M",
            "%d/%m/%Y",
            "%d-%m-%Y",
            "%Y-%m-%d",
            "%d/%m/%y",
            "%d-%m-%y",
        ):
            try:
                return datetime.strptime(candidato, fmt)
            except ValueError:
                continue
    return None


def lista_bases():
    from utils import obtener_ruta_bases
    carpeta = obtener_ruta_bases()
    if not os.path.isdir(carpeta):
        return []
    return sorted(
        f.replace(".db", "")
        for f in os.listdir(carpeta)
        if f.endswith(".db")
    )


# ======================================================================
# Resumen general de una base
# ======================================================================

def resumen_base(base):
    """Devuelve un dict con el resumen completo de la base."""
    cols = _columnas(base)
    total = _ejecutar(base, "SELECT COUNT(*) FROM Datcorr_database")[0][0]

    resultado = {
        "base": base,
        "total_registros": total,
        "columnas": cols,
        "tiene_estado": "estado" in cols,
        "tiene_caja": "caja" in cols,
        "tiene_ingreso": "ingreso" in cols,
        "tiene_egreso": "egreso" in cols,
        "tiene_registro": "registro" in cols,
        "tiene_fecha": "fecha" in cols,
        "tiene_ultimo_movimiento": "ultimo_movimiento" in cols,
    }

    # Estadísticas de campos de fecha
    for campo in ["ingreso", "egreso", "registro", "fecha", "ultimo_movimiento"]:
        if campo in cols:
            resultado[f"stats_{campo}"] = _stats_fecha(base, campo)

    # Conteo de estados
    if "estado" in cols:
        resultado["estados"] = _conteo_con_porcentaje(base, "estado")

    # Conteo de cajas
    if "caja" in cols:
        resultado["cajas"] = _conteo_con_porcentaje(base, "caja")

    return resultado


# ======================================================================
# Funciones auxiliares
# ======================================================================

def _conteo_con_porcentaje(base, campo):
    """Devuelve lista de (valor, cantidad, porcentaje) ordenada por cantidad."""
    total = _ejecutar(base, "SELECT COUNT(*) FROM Datcorr_database")[0][0]
    if total == 0:
        return []
    rows = _ejecutar(
        base,
        f'SELECT "{campo}", COUNT(*) FROM Datcorr_database '
        f'GROUP BY "{campo}" ORDER BY COUNT(*) DESC',
    )
    return [
        (str(r[0]) if r[0] else "(vacío)", r[1], round(r[1] * 100 / total, 1))
        for r in rows
    ]


def _stats_fecha(base, campo):
    """Estadísticas de un campo de fecha: registros con fecha, rango, promedio mensual."""
    rows = _ejecutar(
        base,
        f'SELECT "{campo}" FROM Datcorr_database '
        f'WHERE "{campo}" IS NOT NULL AND "{campo}" != ""',
    )
    fechas = []
    for (val,) in rows:
        dt = _parsear_fecha(val)
        if dt:
            fechas.append(dt)

    if not fechas:
        return {
            "con_fecha": 0,
            "porcentaje": 0.0,
            "min": None,
            "max": None,
            "dias_rango": 0,
            "promedio_por_mes": 0.0,
            "por_anio": {},
        }

    fechas_ordenadas = sorted(fechas)
    min_f = fechas_ordenadas[0]
    max_f = fechas_ordenadas[-1]
    dias_rango = (max_f - min_f).days

    # Conteo por año
    por_anio = Counter()
    for f in fechas:
        por_anio[f.year] += 1

    # Promedio mensual (registros por mes en el rango)
    meses_total = max(1, dias_rango / 30.44)
    promedio_mensual = len(fechas) / meses_total

    # Promedio por año
    promedio_anual = {}
    anios = sorted(por_anio.keys())
    if len(anios) > 1:
        # Calcular promedio de registros por mes para cada año
        for anio in anios:
            registros = por_anio[anio]
            meses_con_datos = max(1, registros / 12) if registros < 12 else 12
            promedio_anual[anio] = round(registros / 12, 1)

    total = _ejecutar(base, "SELECT COUNT(*) FROM Datcorr_database")[0][0]

    return {
        "con_fecha": len(fechas),
        "porcentaje": round(len(fechas) * 100 / total, 1) if total else 0,
        "min": min_f.strftime("%d/%m/%Y"),
        "max": max_f.strftime("%d/%m/%Y"),
        "dias_rango": dias_rango,
        "promedio_por_mes": round(promedio_mensual, 1),
        "por_anio": dict(sorted(por_anio.items())),
        "promedio_anual": promedio_anual,
    }


# ======================================================================
# Funciones de distribución para gráficos (agrupadas por año)
# ======================================================================

def _distribucion_por_anio(base, campo):
    """Devuelve [(anio_str, registros), ...] para gráfico de barras por año."""
    cols = _columnas(base)
    if campo not in cols:
        return []
    rows = _ejecutar(
        base,
        f'SELECT "{campo}" FROM Datcorr_database '
        f'WHERE "{campo}" IS NOT NULL AND "{campo}" != ""',
    )
    contador = Counter()
    for (val,) in rows:
        dt = _parsear_fecha(val)
        if dt:
            contador[str(dt.year)] += 1
    return sorted(contador.items())


def _distribucion_por_anio_mes(base, campo):
    """Devuelve [(anio, mes, promedio), ...] para gráfico de líneas."""
    cols = _columnas(base)
    if campo not in cols:
        return []
    rows = _ejecutar(
        base,
        f'SELECT "{campo}" FROM Datcorr_database '
        f'WHERE "{campo}" IS NOT NULL AND "{campo}" != ""',
    )
    conteo = defaultdict(lambda: defaultdict(int))
    for (val,) in rows:
        dt = _parsear_fecha(val)
        if dt:
            conteo[str(dt.year)][dt.month] += 1

    resultado = []
    for anio in sorted(conteo.keys()):
        for mes in range(1, 13):
            if conteo[anio][mes] > 0:
                resultado.append((anio, mes, conteo[anio][mes]))
    return resultado


def distribucion_ingreso_anual(base):
    return _distribucion_por_anio(base, "ingreso")


def distribucion_egreso_anual(base):
    return _distribucion_por_anio(base, "egreso")


def distribucion_registro_anual(base):
    return _distribucion_por_anio(base, "registro")


def distribucion_fecha_anual(base):
    return _distribucion_por_anio(base, "fecha")


def distribucion_ultimo_movimiento_anual(base):
    return _distribucion_por_anio(base, "ultimo_movimiento")


def distribucion_ingreso_mensual(base):
    return _distribucion_por_anio_mes(base, "ingreso")


def distribucion_egreso_mensual(base):
    return _distribucion_por_anio_mes(base, "egreso")


def distribucion_registro_mensual(base):
    return _distribucion_por_anio_mes(base, "registro")


# ======================================================================
# Estadísticas de una caja / estado específicos (normalización)
# ======================================================================

def lista_cajas(base):
    """Devuelve lista de valores de caja únicos ordenados por cantidad descendente."""
    rows = _ejecutar(
        base,
        'SELECT "caja", COUNT(*) FROM Datcorr_database '
        'GROUP BY "caja" ORDER BY COUNT(*) DESC',
    )
    total = _ejecutar(base, "SELECT COUNT(*) FROM Datcorr_database")[0][0]
    return [
        (str(r[0]) if r[0] else "(vacío)", r[1], round(r[1] * 100 / total, 1))
        for r in rows
    ]


def lista_estados(base):
    """Devuelve lista de valores de estado únicos ordenados por cantidad descendente."""
    rows = _ejecutar(
        base,
        'SELECT "estado", COUNT(*) FROM Datcorr_database '
        'GROUP BY "estado" ORDER BY COUNT(*) DESC',
    )
    total = _ejecutar(base, "SELECT COUNT(*) FROM Datcorr_database")[0][0]
    return [
        (str(r[0]) if r[0] else "(vacío)", r[1], round(r[1] * 100 / total, 1))
        for r in rows
    ]


def _distribucion_por_anio_filtrado(base, campo, filtro_col, filtro_val):
    """Distribución anual filtrada por un valor de columna (caja/estado)."""
    cols = _columnas(base)
    if campo not in cols or filtro_col not in cols:
        return []
    rows = _ejecutar(
        base,
        f'SELECT "{campo}" FROM Datcorr_database '
        f'WHERE "{campo}" IS NOT NULL AND "{campo}" != "" AND "{filtro_col}" = ?',
        (filtro_val,),
    )
    contador = Counter()
    for (val,) in rows:
        dt = _parsear_fecha(val)
        if dt:
            contador[str(dt.year)] += 1
    return sorted(contador.items())


def _stats_fecha_filtrado(base, campo, filtro_col, filtro_val):
    """Estadísticas de fecha filtradas por caja o estado."""
    rows = _ejecutar(
        base,
        f'SELECT "{campo}" FROM Datcorr_database '
        f'WHERE "{campo}" IS NOT NULL AND "{campo}" != "" AND "{filtro_col}" = ?',
        (filtro_val,),
    )
    fechas = []
    for (val,) in rows:
        dt = _parsear_fecha(val)
        if dt:
            fechas.append(dt)

    if not fechas:
        return {
            "con_fecha": 0,
            "porcentaje": 0.0,
            "min": None,
            "max": None,
            "dias_rango": 0,
            "promedio_por_mes": 0.0,
            "por_anio": {},
        }

    fechas_ordenadas = sorted(fechas)
    min_f = fechas_ordenadas[0]
    max_f = fechas_ordenadas[-1]
    dias_rango = (max_f - min_f).days

    por_anio = Counter()
    for f in fechas:
        por_anio[f.year] += 1

    meses_total = max(1, dias_rango / 30.44)
    promedio_mensual = len(fechas) / meses_total

    total = _ejecutar(base, "SELECT COUNT(*) FROM Datcorr_database")[0][0]

    return {
        "con_fecha": len(fechas),
        "porcentaje": round(len(fechas) * 100 / total, 1) if total else 0,
        "min": min_f.strftime("%d/%m/%Y"),
        "max": max_f.strftime("%d/%m/%Y"),
        "dias_rango": dias_rango,
        "promedio_por_mes": round(promedio_mensual, 1),
        "por_anio": dict(sorted(por_anio.items())),
    }


def stats_caja(base, caja):
    """
    Estadísticas detalladas de una caja específica.
    - Total de registros de esa caja
    - Distribución por estado
    - Distribución temporal anual filtrada por caja
    """
    cols = _columnas(base)
    if "caja" not in cols:
        return None
    total_base = _ejecutar(base, "SELECT COUNT(*) FROM Datcorr_database")[0][0]
    total_caja = _ejecutar(
        base, 'SELECT COUNT(*) FROM Datcorr_database WHERE "caja" = ?', (caja,)
    )[0][0]
    if total_caja == 0:
        return {
            "caja": caja,
            "total_caja": 0,
            "porcentaje_base": 0.0,
            "total_base": total_base,
            "estados": [],
            "distribucion_anual": [],
            "stats_temporal": None,
            "campo_temporal": None,
        }
    estados = []
    if "estado" in cols:
        rows = _ejecutar(
            base,
            'SELECT "estado", COUNT(*) FROM Datcorr_database '
            'WHERE "caja" = ? GROUP BY "estado" ORDER BY COUNT(*) DESC',
            (caja,),
        )
        estados = [
            (str(r[0]) if r[0] else "(vacío)", r[1], round(r[1] * 100 / total_caja, 1))
            for r in rows
        ]
    campo_temporal = None
    for candidato in ["ingreso", "fecha", "registro", "egreso", "ultimo_movimiento"]:
        if candidato in cols:
            campo_temporal = candidato
            break
    distribucion_anual = []
    stats_temporal = None
    if campo_temporal:
        distribucion_anual = _distribucion_por_anio_filtrado(base, campo_temporal, "caja", caja)
        stats_temporal = _stats_fecha_filtrado(base, campo_temporal, "caja", caja)
    return {
        "caja": caja,
        "total_caja": total_caja,
        "porcentaje_base": round(total_caja * 100 / total_base, 1) if total_base else 0.0,
        "total_base": total_base,
        "estados": estados,
        "distribucion_anual": distribucion_anual,
        "stats_temporal": stats_temporal,
        "campo_temporal": campo_temporal,
    }


def stats_estado(base, estado):
    """
    Estadísticas detalladas de un estado específico.
    - Total de registros de ese estado
    - Distribución por caja
    - Distribución temporal anual filtrada por estado
    """
    cols = _columnas(base)
    if "estado" not in cols:
        return None
    total_base = _ejecutar(base, "SELECT COUNT(*) FROM Datcorr_database")[0][0]
    total_estado = _ejecutar(
        base, 'SELECT COUNT(*) FROM Datcorr_database WHERE "estado" = ?', (estado,)
    )[0][0]
    if total_estado == 0:
        return {
            "estado": estado,
            "total_estado": 0,
            "porcentaje_base": 0.0,
            "total_base": total_base,
            "cajas": [],
            "distribucion_anual": [],
            "stats_temporal": None,
            "campo_temporal": None,
        }
    cajas = []
    if "caja" in cols:
        rows = _ejecutar(
            base,
            'SELECT "caja", COUNT(*) FROM Datcorr_database '
            'WHERE "estado" = ? GROUP BY "caja" ORDER BY COUNT(*) DESC',
            (estado,),
        )
        cajas = [
            (str(r[0]) if r[0] else "(vacío)", r[1], round(r[1] * 100 / total_estado, 1))
            for r in rows
        ]
    campo_temporal = None
    for candidato in ["ingreso", "fecha", "registro", "egreso", "ultimo_movimiento"]:
        if candidato in cols:
            campo_temporal = candidato
            break
    distribucion_anual = []
    stats_temporal = None
    if campo_temporal:
        distribucion_anual = _distribucion_por_anio_filtrado(base, campo_temporal, "estado", estado)
        stats_temporal = _stats_fecha_filtrado(base, campo_temporal, "estado", estado)
    return {
        "estado": estado,
        "total_estado": total_estado,
        "porcentaje_base": round(total_estado * 100 / total_base, 1) if total_base else 0.0,
        "total_base": total_base,
        "cajas": cajas,
        "distribucion_anual": distribucion_anual,
        "stats_temporal": stats_temporal,
        "campo_temporal": campo_temporal,
    }


# --- Campo dinámico (genérico) ---

def lista_valores(base, campo, limite=500):
    """Lista de valores distintos de un campo con conteo y porcentaje."""
    cols = _columnas(base)
    if campo not in cols:
        return []
    total = _ejecutar(base, "SELECT COUNT(*) FROM Datcorr_database")[0][0]
    if total == 0:
        return []
    rows = _ejecutar(
        base,
        f'SELECT "{campo}", COUNT(*) FROM Datcorr_database '
        f'GROUP BY "{campo}" ORDER BY COUNT(*) DESC LIMIT ?',
        (limite,),
    )
    return [
        (str(r[0]) if r[0] is not None and str(r[0]).strip() != "" else "(vacío)", r[1], round(r[1] * 100 / total, 1))
        for r in rows
    ]


def columnas_dinamicas(base):
    """Devuelve lista de columnas aptas para análisis dinámico."""
    cols = _columnas(base)
    # Excluir PK y registro interno si se desea, pero incluir todo excepto id
    excluir = {"id_Datcorr_database", "id_datcorr_database"}
    return [c for c in cols if c not in excluir]


def stats_campo(base, campo, valor):
    """
    Estadísticas detalladas de un valor específico de un campo dinámico.
    - Total y porcentaje sobre la base
    - Distribución por caja y estado (si existen y son distintos al campo filtrado)
    - Distribución temporal anual filtrada
    """
    cols = _columnas(base)
    if campo not in cols:
        return None

    # Normalizar "(vacío)" a valor real NULL/"" para query
    valor_query = None if valor == "(vacío)" else valor

    total_base = _ejecutar(base, "SELECT COUNT(*) FROM Datcorr_database")[0][0]
    if valor_query is None:
        total_valor = _ejecutar(
            base,
            f'SELECT COUNT(*) FROM Datcorr_database WHERE "{campo}" IS NULL OR "{campo}" = ""',
        )[0][0]
    else:
        total_valor = _ejecutar(
            base, f'SELECT COUNT(*) FROM Datcorr_database WHERE "{campo}" = ?', (valor_query,)
        )[0][0]

    if total_valor == 0:
        return {
            "campo": campo,
            "valor": valor,
            "total_valor": 0,
            "porcentaje_base": 0.0,
            "total_base": total_base,
            "cajas": [],
            "estados": [],
            "distribucion_anual": [],
            "stats_temporal": None,
            "campo_temporal": None,
        }

    # Distribución por caja (si no es el mismo campo)
    cajas = []
    if "caja" in cols and campo != "caja":
        if valor_query is None:
            rows = _ejecutar(
                base,
                'SELECT "caja", COUNT(*) FROM Datcorr_database '
                'WHERE "caja" IS NOT NULL AND "caja" != "" AND ("{}" IS NULL OR "{}" = "") '
                'GROUP BY "caja" ORDER BY COUNT(*) DESC'.format(campo, campo),
            )
        else:
            rows = _ejecutar(
                base,
                'SELECT "caja", COUNT(*) FROM Datcorr_database '
                'WHERE "caja" IS NOT NULL AND "caja" != "" AND "{}" = ? GROUP BY "caja" ORDER BY COUNT(*) DESC'.format(campo),
                (valor_query,),
            )
        # Filtrar valores vacíos si aparecen y calcular porcentaje sobre total_valor
        cajas = [
            (str(r[0]) if r[0] else "(vacío)", r[1], round(r[1] * 100 / total_valor, 1))
            for r in rows
        ]

    # Distribución por estado (si no es el mismo campo)
    estados = []
    if "estado" in cols and campo != "estado":
        if valor_query is None:
            rows = _ejecutar(
                base,
                'SELECT "estado", COUNT(*) FROM Datcorr_database '
                'WHERE "{}" IS NULL OR "{}" = "" GROUP BY "estado" ORDER BY COUNT(*) DESC'.format(campo, campo),
            )
        else:
            rows = _ejecutar(
                base,
                'SELECT "estado", COUNT(*) FROM Datcorr_database '
                'WHERE "{}" = ? GROUP BY "estado" ORDER BY COUNT(*) DESC'.format(campo),
                (valor_query,),
            )
        estados = [
            (str(r[0]) if r[0] else "(vacío)", r[1], round(r[1] * 100 / total_valor, 1))
            for r in rows
        ]

    campo_temporal = None
    for candidato in ["ingreso", "fecha", "registro", "egreso", "ultimo_movimiento"]:
        if candidato in cols and candidato != campo:
            campo_temporal = candidato
            break
    # Si todos los candidatos son el mismo campo, usar el campo filtrado si es fecha
    if not campo_temporal and campo in ["ingreso", "fecha", "registro", "egreso", "ultimo_movimiento"]:
        campo_temporal = campo

    distribucion_anual = []
    stats_temporal = None
    if campo_temporal:
        if valor_query is None:
            # Distribución anual para vacío
            rows = _ejecutar(
                base,
                f'SELECT "{campo_temporal}" FROM Datcorr_database '
                f'WHERE "{campo_temporal}" IS NOT NULL AND "{campo_temporal}" != "" '
                f'AND ("{campo}" IS NULL OR "{campo}" = "")',
            )
            contador = Counter()
            for (val,) in rows:
                dt = _parsear_fecha(val)
                if dt:
                    contador[str(dt.year)] += 1
            distribucion_anual = sorted(contador.items())
            # Stats para vacío
            fechas = []
            for (val,) in [r for r in rows]:
                dt = _parsear_fecha(val)
                if dt:
                    fechas.append(dt)
            # Re-ejecutar para stats (reusar rows ya parseadas)
            # Ya tenemos fechas lista, reutilizar
            if fechas:
                fechas_ordenadas = sorted(fechas)
                min_f = fechas_ordenadas[0]
                max_f = fechas_ordenadas[-1]
                dias_rango = (max_f - min_f).days
                por_anio = Counter(f.year for f in fechas)
                meses_total = max(1, dias_rango / 30.44)
                stats_temporal = {
                    "con_fecha": len(fechas),
                    "porcentaje": round(len(fechas) * 100 / total_base, 1) if total_base else 0,
                    "min": min_f.strftime("%d/%m/%Y"),
                    "max": max_f.strftime("%d/%m/%Y"),
                    "dias_rango": dias_rango,
                    "promedio_por_mes": round(len(fechas) / meses_total, 1),
                    "por_anio": dict(sorted(por_anio.items())),
                }
            else:
                stats_temporal = {
                    "con_fecha": 0,
                    "porcentaje": 0.0,
                    "min": None,
                    "max": None,
                    "dias_rango": 0,
                    "promedio_por_mes": 0.0,
                    "por_anio": {},
                }
        else:
            distribucion_anual = _distribucion_por_anio_filtrado(base, campo_temporal, campo, valor_query)
            stats_temporal = _stats_fecha_filtrado(base, campo_temporal, campo, valor_query)

    return {
        "campo": campo,
        "valor": valor,
        "total_valor": total_valor,
        "porcentaje_base": round(total_valor * 100 / total_base, 1) if total_base else 0.0,
        "total_base": total_base,
        "cajas": cajas,
        "estados": estados,
        "distribucion_anual": distribucion_anual,
        "stats_temporal": stats_temporal,
        "campo_temporal": campo_temporal,
    }


def tabla_registros_ordenados(base, campo, valor, limite=500):
    """Fechas de entrada (campo registro) ordenadas para campo=valor."""
    cols = _columnas(base)
    if "registro" not in cols or campo not in cols:
        return []
    valor_query = None if valor == "(vacío)" else valor
    if valor_query is None:
        rows = _ejecutar(
            base,
            f'SELECT "registro" FROM Datcorr_database '
            f'WHERE "registro" IS NOT NULL AND "registro" != "" '
            f'AND ("{campo}" IS NULL OR "{campo}" = "")',
        )
    else:
        rows = _ejecutar(
            base,
            f'SELECT "registro" FROM Datcorr_database '
            f'WHERE "registro" IS NOT NULL AND "registro" != "" AND "{campo}" = ?',
            (valor_query,),
        )
    pares = []
    for (v,) in rows:
        dt = _parsear_fecha(v)
        if dt:
            pares.append((dt, v))
    pares.sort(key=lambda x: x[0])
    # Devolver solo strings con fecha válida, limitados
    return [p[1] for p in pares[:limite]]


def tabla_combinada_entrada_egreso(base, campo, valor, limite=500):
    """Tabla combinada registro (entrada) + egreso (salida) + estado, ordenada por fecha ascendente."""
    cols = _columnas(base)
    if campo not in cols:
        return []
    has_registro = "registro" in cols
    has_egreso = "egreso" in cols
    has_estado = "estado" in cols
    if not has_registro and not has_egreso:
        return []

    select_parts = []
    if has_registro:
        select_parts.append('"registro"')
    if has_egreso:
        select_parts.append('"egreso"')
    if has_estado:
        select_parts.append('"estado"')

    valor_query = None if valor == "(vacío)" else valor
    if valor_query is None:
        sql = 'SELECT ' + ', '.join(select_parts) + f' FROM Datcorr_database WHERE "{campo}" IS NULL OR "{campo}" = ""'
        rows = _ejecutar(base, sql)
    else:
        sql = 'SELECT ' + ', '.join(select_parts) + f' FROM Datcorr_database WHERE "{campo}" = ?'
        rows = _ejecutar(base, sql, (valor_query,))

    combinada = []
    for row in rows:
        idx = 0
        registro = str(row[idx]).strip() if has_registro and row[idx] is not None else ""
        if has_registro:
            idx += 1
        egreso = str(row[idx]).strip() if has_egreso and row[idx] is not None else ""
        if has_egreso:
            idx += 1
        estado = str(row[idx]).strip() if has_estado and idx < len(row) and row[idx] is not None else ""
        # Filtrar placeholders vacíos
        if registro in ("", "-", "SIN DATOS"):
            registro = ""
        if egreso in ("", "-", "SIN DATOS"):
            egreso = ""
        if not registro and not egreso:
            continue
        dt_reg = _parsear_fecha(registro) if registro else None
        dt_egr = _parsear_fecha(egreso) if egreso else None
        sort_key = dt_reg if dt_reg else (dt_egr if dt_egr else datetime.max)
        combinada.append((sort_key, registro, egreso, estado))

    combinada.sort(key=lambda x: x[0])
    return [(c[1], c[2], c[3]) for c in combinada[:limite]]


def datos_campo_completos(base, campo, valor, limite=500):
    """Retorna dict con stats_campo + registros + egresos + combinada para worker conjunto."""
    info = stats_campo(base, campo, valor)
    regs = tabla_registros_ordenados(base, campo, valor, limite=limite)
    egrs = tabla_egresos_ordenados(base, campo, valor, limite=limite)
    comb = tabla_combinada_entrada_egreso(base, campo, valor, limite=limite)
    return {"info": info, "registros": regs, "egresos": egrs, "combinada": comb}


def tabla_egresos_ordenados(base, campo, valor, limite=500):
    """Cambios de estado (campo egreso + estado) ordenados para campo=valor."""
    cols = _columnas(base)
    if "egreso" not in cols or campo not in cols:
        return []
    tiene_estado = "estado" in cols
    valor_query = None if valor == "(vacío)" else valor
    if tiene_estado:
        if valor_query is None:
            rows = _ejecutar(
                base,
                f'SELECT "egreso", "estado" FROM Datcorr_database '
                f'WHERE "egreso" IS NOT NULL AND "egreso" != "" '
                f'AND ("{campo}" IS NULL OR "{campo}" = "")',
            )
        else:
            rows = _ejecutar(
                base,
                f'SELECT "egreso", "estado" FROM Datcorr_database '
                f'WHERE "egreso" IS NOT NULL AND "egreso" != "" AND "{campo}" = ?',
                (valor_query,),
            )
        pares = []
        for egreso, estado in rows:
            dt = _parsear_fecha(egreso)
            if dt:
                pares.append((dt, egreso, estado))
        pares.sort(key=lambda x: x[0])
        return [(p[1], str(p[2]) if p[2] else "(vacío)") for p in pares[:limite]]
    else:
        if valor_query is None:
            rows = _ejecutar(
                base,
                f'SELECT "egreso" FROM Datcorr_database '
                f'WHERE "egreso" IS NOT NULL AND "egreso" != "" '
                f'AND ("{campo}" IS NULL OR "{campo}" = "")',
            )
        else:
            rows = _ejecutar(
                base,
                f'SELECT "egreso" FROM Datcorr_database '
                f'WHERE "egreso" IS NOT NULL AND "egreso" != "" AND "{campo}" = ?',
                (valor_query,),
            )
        pares = []
        for (egreso,) in rows:
            dt = _parsear_fecha(egreso)
            if dt:
                pares.append((dt, egreso))
        pares.sort(key=lambda x: x[0])
        return [(p[1], "") for p in pares[:limite]]
