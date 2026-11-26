import sqlite3
from datetime import datetime, timezone

from controller.auditoria_movimientos import ensure_schema, set_current_user
from controller.reportes_verificados import (
    es_verificado,
    extraer_fecha,
    exportar_reporte_xlsx,
    generar_historial_verificados,
    generar_reporte_verificados,
)


def _crear_db(tmp_path):
    ruta = tmp_path / "reportes.db"
    conn = sqlite3.connect(ruta)
    conn.execute(
        "CREATE TABLE Datcorr_database ("
        "id_Datcorr_database INTEGER PRIMARY KEY, expediente TEXT, "
        "denominacion TEXT, estado TEXT, egreso TEXT, registro TEXT)"
    )
    filas = [
        (1, "E-1", "Ana", "VERIFICADO", "15/01/2025", "10/01/2025"),
        (2, "E-2", "Beto", "verificado", "20/01/2025", "10/01/2025"),
        (3, "E-3", "Carlos", "VERIFICADO 05/02/2025", None, "01/02/2025"),
        (4, "E-4", "Dora", "DATCORR", "01/03/2025", "01/03/2025"),
        (5, "E-5", "Elsa", "-VEREIFICADO", None, None),
        (6, "E-6", "Franco", "VERIFICADO", "2025-01-15 10:00:00", None),
    ]
    conn.executemany("INSERT INTO Datcorr_database VALUES (?, ?, ?, ?, ?, ?)", filas)
    conn.commit()
    conn.close()
    return str(ruta)


def test_normalizacion_estado_y_fecha():
    assert es_verificado("VERIFICADO")
    assert es_verificado("  verificado ")
    assert es_verificado("VERIFICADO 18/11/2026")
    assert es_verificado("-VEREIFICADO")
    assert not es_verificado("DATCORR")
    assert not es_verificado("VERIFICAR RETIRO")
    assert not es_verificado("DACORR-VERIFICAR FISICAMENTE")
    assert extraer_fecha("VERIFICADO 05/02/2025").date().isoformat() == "2025-02-05"
    assert extraer_fecha("1- 27/03/2025").date().isoformat() == "2025-03-27"
    assert extraer_fecha("2025-01-15 10:00:00").date().isoformat() == "2025-01-15"
    assert extraer_fecha("28/07/25").date().isoformat() == "2025-07-28"
    assert extraer_fecha("28/07/202") is None  # año con 3 dígitos: dato inválido
    assert extraer_fecha("-") is None


def test_reporte_anual_y_mensual(tmp_path):
    ruta = _crear_db(tmp_path)
    anual = generar_reporte_verificados("x", "anual", ruta_db=ruta)
    assert anual["total"] == 5
    assert anual["sin_fecha"] == 1
    assert [(i["periodo"], i["total"]) for i in anual["resumen"]] == [
        ("2025", 4), ("Sin fecha", 1)
    ]
    assert anual["por_origen"]["egreso"] == 3
    assert anual["por_origen"]["estado"] == 1

    mensual = generar_reporte_verificados("x", "mensual", ruta_db=ruta)
    assert [(i["periodo"], i["total"]) for i in mensual["resumen"]] == [
        ("2025-01", 3), ("2025-02", 1), ("Sin fecha", 1)
    ]


def test_reporte_semanal_y_diario(tmp_path):
    ruta = _crear_db(tmp_path)
    semanal = generar_reporte_verificados("x", "semanal", ruta_db=ruta)
    assert [(i["periodo"], i["total"]) for i in semanal["resumen"]] == [
        ("2025-S03", 2), ("2025-S04", 1), ("2025-S06", 1), ("Sin fecha", 1)
    ]

    diario = generar_reporte_verificados("x", "diario", ruta_db=ruta)
    assert [(i["periodo"], i["total"]) for i in diario["resumen"]] == [
        ("2025-01-15", 2), ("2025-01-20", 1), ("2025-02-05", 1), ("Sin fecha", 1)
    ]


def test_busqueda_y_rango_fechas(tmp_path):
    ruta = _crear_db(tmp_path)
    buscado = generar_reporte_verificados(
        "x", "anual", busqueda="E-3", ruta_db=ruta
    )
    assert buscado["total"] == 1
    assert buscado["detalle"][0]["estado"] == "VERIFICADO 05/02/2025"

    por_nombre = generar_reporte_verificados(
        "x", "anual", busqueda="ana", campo_busqueda="denominacion", ruta_db=ruta
    )
    assert por_nombre["total"] == 1
    assert por_nombre["detalle"][0]["id"] == 1

    con_rango = generar_reporte_verificados(
        "x", "mensual", desde="2025-02-01", hasta="2025-02-28", ruta_db=ruta
    )
    assert con_rango["total"] == 1
    assert con_rango["resumen"][0]["periodo"] == "2025-02"


def test_auditoria_prioriza_fecha_movimiento(tmp_path):
    ruta = _crear_db(tmp_path)
    conn = sqlite3.connect(ruta)
    ensure_schema(conn)
    set_current_user("ana")
    conn.execute(
        "UPDATE Datcorr_database SET estado='DATCORR' WHERE id_Datcorr_database=1"
    )
    conn.execute(
        "UPDATE Datcorr_database SET estado='VERIFICADO' WHERE id_Datcorr_database=1"
    )
    conn.commit()
    movimientos = conn.execute(
        "SELECT COUNT(*) FROM MovimientosEstado WHERE id_registro=1"
    ).fetchone()[0]
    conn.close()
    assert movimientos == 2

    con_aud = generar_reporte_verificados("x", "diario", ruta_db=ruta)
    item = next(d for d in con_aud["detalle"] if d["id"] == 1)
    assert item["origen"] == "auditoría"
    assert item["fecha"] == datetime.now(timezone.utc).strftime("%d/%m/%Y")

    sin_aud = generar_reporte_verificados(
        "x", "diario", usar_auditoria=False, ruta_db=ruta
    )
    item_sin = next(d for d in sin_aud["detalle"] if d["id"] == 1)
    assert item_sin["origen"] == "egreso"
    assert item_sin["fecha"] == "15/01/2025"


def test_exportar_excel(tmp_path):
    from openpyxl import load_workbook

    ruta_db = _crear_db(tmp_path)
    reporte = generar_reporte_verificados("x", "mensual", ruta_db=ruta_db)
    destino = tmp_path / "reporte.xlsx"
    exportar_reporte_xlsx(str(destino), reporte)

    wb = load_workbook(destino)
    assert wb.sheetnames == ["Resumen por periodo", "Detalle", "Información"]
    hoja = wb["Resumen por periodo"]
    assert hoja["A1"].value == "Mes"
    assert hoja.cell(row=2, column=1).value == "2025-01"
    assert hoja.cell(row=2, column=2).value == 3
    assert wb["Detalle"].max_row == len(reporte["detalle"]) + 1


def test_filtro_sql_temprano_y_contador_sin_egreso(tmp_path):
    ruta = _crear_db(tmp_path)
    reporte = generar_reporte_verificados("x", "mensual", ruta_db=ruta)
    # Los 5 verificados se filtran en SQL; DATCORR queda fuera.
    assert reporte["total"] == 5
    assert reporte["sin_egreso"] == 2  # filas 3 (sin egreso) y 5 (sin egreso ni registro)
    assert all(es_verificado(d["estado"]) for d in reporte["detalle"])

    # Búsqueda por estado con variantes: coincide el typo -VEREIFICADO.
    con_estado = generar_reporte_verificados(
        "x", "mensual", busqueda="VERIFICADO", campo_busqueda="estado", ruta_db=ruta
    )
    assert con_estado["total"] == 4  # todas salvo el typo
    typo = generar_reporte_verificados(
        "x", "mensual", busqueda="VEREIFICADO", campo_busqueda="estado", ruta_db=ruta
    )
    assert typo["total"] == 1
    assert typo["detalle"][0]["id"] == 5


def test_historial_por_archivo(tmp_path):
    ruta = _crear_db(tmp_path)
    historial = generar_historial_verificados("x", "E-1", ruta_db=ruta)
    assert historial["modo"] == "historial"
    assert historial["total"] == 1
    assert len(historial["coincidencias"]) == 1
    assert [e["tipo"] for e in historial["eventos"]] == [
        "Alta en base", "Movimiento / verificación"
    ]
    assert [e["origen"] for e in historial["eventos"]] == ["registro", "egreso"]

    sin_egreso = generar_historial_verificados("x", "E-3", ruta_db=ruta)
    assert [e["origen"] for e in sin_egreso["eventos"]] == ["registro", "estado"]


def test_historial_incluye_auditoria(tmp_path):
    ruta = _crear_db(tmp_path)
    conn = sqlite3.connect(ruta)
    ensure_schema(conn)
    set_current_user("ana")
    conn.execute("UPDATE Datcorr_database SET estado='DATCORR' WHERE id_Datcorr_database=1")
    conn.execute("UPDATE Datcorr_database SET estado='VERIFICADO' WHERE id_Datcorr_database=1")
    conn.commit()
    conn.close()

    con_aud = generar_historial_verificados("x", "E-1", ruta_db=ruta)
    assert any(e["tipo"] == "Cambio de estado" for e in con_aud["eventos"])

    sin_aud = generar_historial_verificados("x", "E-1", usar_auditoria=False, ruta_db=ruta)
    assert not any(e["tipo"] == "Cambio de estado" for e in sin_aud["eventos"])


def test_historial_requiere_busqueda(tmp_path):
    import pytest

    with pytest.raises(ValueError):
        generar_historial_verificados("x", "", ruta_db=_crear_db(tmp_path))


def test_exportar_historial_excel(tmp_path):
    from openpyxl import load_workbook

    ruta_db = _crear_db(tmp_path)
    historial = generar_historial_verificados("x", "E-1", ruta_db=ruta_db)
    destino = tmp_path / "historial.xlsx"
    exportar_reporte_xlsx(str(destino), historial)

    wb = load_workbook(destino)
    assert wb.sheetnames == ["Historial de movimientos", "Archivos encontrados", "Información"]
    assert wb["Historial de movimientos"]["A1"].value == "N°"
    assert wb["Historial de movimientos"].max_row == len(historial["eventos"]) + 1
    assert wb["Archivos encontrados"].max_row == 2
