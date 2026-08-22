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
    valor = valor.strip()
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y", "%d-%m-%y"):
        try:
            return datetime.strptime(valor, fmt)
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
