# controller/exportador_excel.py
"""
Módulo de exportación a Excel de filas seleccionadas de una pestaña activa.

Soporta:
    - QTableView (pestañas de consulta de base completa)
    - QTreeView (pestañas de resultados de búsqueda)

Si no hay filas seleccionadas, exporta todas las filas visibles.
"""

import os
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from PySide6.QtCore import Qt
from PySide6.QtGui import QStandardItem
from PySide6.QtWidgets import QFileDialog, QMessageBox, QTableView, QTreeView


def _obtener_datos_modelo(view):
    """
    Extrae headers y filas de datos de un QTableView o QTreeView.

    Retorna (headers: list[str], filas: list[list[str]])
    """
    model = view.model()
    if model is None:
        return [], []

    # Headers
    headers = []
    for col in range(model.columnCount()):
        header_data = model.headerData(col, Qt.Orientation.Horizontal)
        headers.append(str(header_data) if header_data else f"Col {col}")

    # Filas
    filas = []
    for row in range(model.rowCount()):
        fila = []
        for col in range(model.columnCount()):
            index = model.index(row, col)
            value = model.data(index, Qt.ItemDataRole.DisplayRole)
            fila.append(str(value) if value is not None else "")
        filas.append(fila)

    return headers, filas


def _obtener_filas_seleccionadas(view):
    """
    Obtiene las filas seleccionadas de la vista.
    Soporta multi-selección con Ctrl+Click y Shift+Click.

    Retorna (headers, filas) o ([], []) si no hay selección.
    """
    model = view.model()
    if model is None:
        return [], []

    selection = view.selectionModel()
    if selection is None:
        return _obtener_datos_modelo(view)

    # Obtener filas de índices seleccionados (rows y items individuales)
    selected_rows = set()
    for idx in selection.selectedRows():
        selected_rows.add(idx.row())
    # También soportar selección de items individuales
    for idx in selection.selectedIndexes():
        selected_rows.add(idx.row())

    selected_rows = sorted(selected_rows)

    if not selected_rows:
        return _obtener_datos_modelo(view)

    # Headers
    headers = []
    for col in range(model.columnCount()):
        header_data = model.headerData(col, Qt.Orientation.Horizontal)
        headers.append(str(header_data) if header_data else f"Col {col}")

    # Filas seleccionadas
    filas = []
    for row in selected_rows:
        fila = []
        for col in range(model.columnCount()):
            index = model.index(row, col)
            value = model.data(index, Qt.ItemDataRole.DisplayRole)
            fila.append(str(value) if value is not None else "")
        filas.append(fila)

    return headers, filas


def _estilizar_hoja(ws, headers, num_filas):
    """Aplica formato profesional a la hoja de Excel."""
    # Estilos
    header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="2A2A2A", end_color="2A2A2A", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    cell_font = Font(name="Segoe UI", size=10)
    cell_alignment = Alignment(vertical="center")
    cell_alignment_num = Alignment(horizontal="right", vertical="center")

    thin_border = Border(
        left=Side(style="thin", color="CCCCCC"),
        right=Side(style="thin", color="CCCCCC"),
        top=Side(style="thin", color="CCCCCC"),
        bottom=Side(style="thin", color="CCCCCC"),
    )

    # Encabezados
    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
        cell.border = thin_border

    # Filas de datos
    for row_idx in range(2, num_filas + 2):
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.font = cell_font
            cell.border = thin_border
            cell.alignment = cell_alignment

    # Auto-ajuste de ancho de columnas
    for col_idx, header in enumerate(headers, 1):
        max_len = len(str(header))
        for row_idx in range(2, num_filas + 2):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 4, 50)

    # Fijar fila de encabezado
    ws.freeze_panes = "A2"

    # Auto-filtro
    if headers and num_filas > 0:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{num_filas + 1}"


def exportar_seleccion(view, parent=None):
    """
    Exporta filas seleccionadas (o todas si no hay selección) a Excel.

    Args:
        view: QTableView o QTreeView con los datos
        parent: Widget padre para diálogos

    Returns:
        True si se exportó correctamente, False si se canceló.
    """
    if view is None:
        QMessageBox.warning(
            parent,
            "Sin pestaña activa",
            "No hay una pestaña activa con datos para exportar.",
        )
        return False

    # Obtener datos
    headers, filas = _obtener_filas_seleccionadas(view)

    if not headers or not filas:
        QMessageBox.warning(
            parent,
            "Sin datos",
            "No hay datos para exportar en la pestaña activa.",
        )
        return False

    # Determinar nombre de archivo sugerido
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    nombre_sugerido = f"exportacion_{timestamp}.xlsx"

    # Diálogo para guardar
    ruta, _ = QFileDialog.getSaveFileName(
        parent,
        "Exportar a Excel",
        nombre_sugerido,
        "Archivos Excel (*.xlsx);;Todos los archivos (*)",
    )

    if not ruta:
        return False

    # Asegurar extensión .xlsx
    if not ruta.lower().endswith(".xlsx"):
        ruta += ".xlsx"

    try:
        wb = Workbook()
        ws = wb.active
        ws.title = "Datos"

        # Escribir datos
        for col_idx, header in enumerate(headers, 1):
            ws.cell(row=1, column=col_idx, value=header)

        for row_idx, fila in enumerate(filas, 2):
            for col_idx, valor in enumerate(fila, 1):
                ws.cell(row=row_idx, column=col_idx, value=valor)

        # Estilizar
        _estilizar_hoja(ws, headers, len(filas))

        # Guardar
        wb.save(ruta)
        try:
            from controller.auditoria_actividad import registrar_evento
            base = getattr(parent, "base_actual", None) if parent else None
            registrar_evento(
                "EXPORTACION", origen="exportador_excel", base=base,
                detalle=f"formato=xlsx; filas={len(filas)}",
            )
        except Exception:
            import logging
            logging.exception("No se pudo registrar la exportación en auditoría")

        QMessageBox.information(
            parent,
            "Exportación exitosa",
            f"Se exportaron {len(filas)} fila(s) a:\n{os.path.basename(ruta)}",
        )
        return True

    except Exception as e:
        QMessageBox.critical(
            parent,
            "Error al exportar",
            f"No se pudo exportar el archivo:\n{str(e)}",
        )
        return False
