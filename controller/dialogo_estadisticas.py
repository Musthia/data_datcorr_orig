# controller/dialogo_estadisticas.py
"""
Diálogo de estadísticas de bases de datos con gráficos QtCharts.

Muestra promedios, porcentajes y distribución anual para evitar
superposición de datos. Cada base tiene sus propias pestañas
según sus columnas disponibles.
"""

import os
from datetime import datetime

from PySide6.QtCore import QDate, QMargins, Qt, QThread, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtCharts import (
    QBarCategoryAxis,
    QBarSeries,
    QBarSet,
    QChart,
    QChartView,
    QPieSeries,
    QValueAxis,
)
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDateEdit, QLineEdit, QFileDialog, QFormLayout,
    QMessageBox,
    QComboBox,
    QDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ui.styles import style_pushbutton_dark, style_combobox_dark
from ui.fondo_manager import aplicar_fondo_efecto_actual
from controller.estadisticas import (
    columnas_dinamicas,
    datos_campo_completos,
    lista_bases,
    lista_valores,
    resumen_base,
    stats_caja,
    stats_campo,
    stats_estado,
    tabla_combinada_entrada_egreso,
    tabla_egresos_ordenados,
    tabla_registros_ordenados,
)
from controller.reportes_verificados import (
    columnas as columnas_reporte,
    etiqueta_periodo,
    exportar_reporte_xlsx,
    generar_historial_verificados,
    generar_reporte_verificados,
    PERIODOS,
)

COLORES = [
    "#3daee9", "#e53935", "#43a047", "#fb8c00",
    "#8e24aa", "#00acc1", "#fdd835", "#5c6bc0",
    "#26a69a", "#d81b60", "#6d4c41", "#78909c",
    "#ab47bc", "#ef5350", "#29b6f6", "#9ccc65",
]

# ─── Helpers de tema claro/oscuro ───
def _es_claro():
    try:
        from ui.theme import _obtener_tema
        return _obtener_tema() == "light"
    except Exception:
        return False

def _chart_colors():
    if _es_claro():
        return {
            "bg": "#ffffff",
            "legend": "#2d2d2d",
            "title": "#1a1a1a",
            "axis": "#4a4a4a",
            "grid": "#d0d0ca",
        }
    return {
        "bg": "#1a1a1a",
        "legend": "#f0f0f0",
        "title": "#ffffff",
        "axis": "#cccccc",
        "grid": "#333333",
    }

def _combobox_style():
    if _es_claro():
        return """
        QComboBox {
            background-color: #ffffff;
            color: #2d2d2d;
            border: 1px solid #c0c0ba;
            border-radius: 4px;
            padding: 6px;
            padding-right: 28px;
        }
        QComboBox:hover { border: 1px solid #a0a09a; }
        QComboBox:focus { border: 1px solid #2979b9; }
        QComboBox::drop-down {
            subcontrol-origin: padding;
            subcontrol-position: top right;
            width: 26px;
            border-left: 1px solid #c0c0ba;
            background-color: #e8e8e2;
        }
        QComboBox QAbstractItemView {
            background-color: #ffffff;
            color: #2d2d2d;
            selection-background-color: #d0dde8;
            selection-color: #2d2d2d;
            outline: 0;
        }
        """
    from ui.styles import style_combobox_dark
    return style_combobox_dark()

def _pushbutton_style():
    if _es_claro():
        return """
        QPushButton {
            background-color: #e0e0da;
            color: #2d2d2d;
            border: 1px solid #c0c0ba;
            border-radius: 4px;
            padding: 6px 12px;
            font-weight: bold;
            font-size: 11px;
        }
        QPushButton:hover {
            background-color: #d5d5cf;
            border-color: #a0a09a;
        }
        QPushButton:pressed {
            background-color: #c8c8c2;
            border: 2px solid #2979b9;
        }
        """
    from ui.styles import style_pushbutton_dark
    return style_pushbutton_dark()

def _progress_style():
    if _es_claro():
        return (
            "QProgressBar { background-color: #e8e8e2; border: 1px solid #d0d0ca; border-radius: 3px; }"
            "QProgressBar::chunk { background-color: #2979b9; border-radius: 3px; }"
        )
    return (
        "QProgressBar { background-color: #1a1a1a; border: 1px solid #333333; border-radius: 3px; }"
        "QProgressBar::chunk { background-color: #3daee9; border-radius: 3px; }"
    )

def _table_stylesheet():
    if _es_claro():
        return (
            "QTableWidget { background-color: #ffffff; color: #2d2d2d;"
            " gridline-color: #d0d0ca; border: 1px solid #d0d0ca; }"
            "QTableWidget::item { padding: 4px; }"
            "QTableWidget::item:alternate { background-color: #f5f5f0; }"
            "QTableWidget::item:selected { background-color: #d0dde8; color: #1a1a1a; }"
        )
    return (
        "QTableWidget { background-color: #0d0d0d; color: #f0f0f0;"
        " gridline-color: #333333; border: 1px solid #333333; }"
        "QTableWidget::item { padding: 4px; }"
        "QTableWidget::item:alternate { background-color: #141414; }"
        "QTableWidget::item:selected { background-color: #1f3a4d; }"
    )

def _header_stylesheet():
    if _es_claro():
        return (
            "QHeaderView::section { background-color: #e8e8e2; color: #2d2d2d;"
            " padding: 6px; border: 1px solid #d0d0ca; font-weight: bold; }"
        )
    return (
        "QHeaderView::section { background-color: #2a2a2a; color: #ffffff;"
        " padding: 6px; border: 1px solid #333333; font-weight: bold; }"
    )

def _card_stylesheet():
    if _es_claro():
        return "QWidget { background-color: #ffffff; border: 1px solid #d0d0ca; border-radius: 8px; padding: 10px; }"
    return "QWidget { background-color: #1a1a1a; border: 1px solid #333333; border-radius: 8px; padding: 10px; }"

def _label_color_suave():
    return "#5a5a5a" if _es_claro() else "#999999"

def _label_color_titulo():
    return "#1a1a1a" if _es_claro() else "#ffffff"

def _label_color_valor():
    return "#1a1a1a" if _es_claro() else "#ffffff"

def _label_color_secundario():
    return "#4a4a4a" if _es_claro() else "#cccccc"


class _Worker(QThread):
    """Worker genérico para no bloquear UI en bases grandes (ej. IPS)."""

    resultReady = Signal(object)
    errorOccurred = Signal(str)

    def __init__(self, func, *args, **kwargs):
        super().__init__()
        self.func = func
        self.args = args
        self.kwargs = kwargs
        self._result = None

    def run(self):
        try:
            self._result = self.func(*self.args, **self.kwargs)
            self.resultReady.emit(self._result)
        except Exception as e:
            import traceback

            traceback.print_exc()
            self.errorOccurred.emit(str(e))


def _colores_pie(n):
    return [COLORES[i % len(COLORES)] for i in range(n)]


def _estilo_chart(chart):
    c = _chart_colors()
    chart.setBackgroundBrush(QBrush(QColor(c["bg"])))
    chart.legend().setLabelBrush(QBrush(QColor(c["legend"])))
    chart.legend().setFont(QFont("Segoe UI", 9))
    title_font = QFont("Segoe UI", 11, QFont.Weight.Bold)
    chart.setTitleFont(title_font)
    chart.setTitleBrush(QBrush(QColor(c["title"])))
    chart.setMargins(QMargins(8, 8, 8, 8))


def _sin_datos_label(titulo):
    lbl = QLabel(f"Sin datos: {titulo}")
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    color = "#6a6a6a" if _es_claro() else "#999999"
    lbl.setStyleSheet(f"color: {color}; font-style: italic; font-size: 13px; background: transparent;")
    return lbl


def _crear_pie(datos, titulo):
    """Gráfico de torta: [(etiqueta, cantidad, porcentaje), ...]."""
    if not datos:
        return _sin_datos_label(titulo)

    chart = QChart()
    chart.setTitle(titulo)
    chart.setAnimationOptions(QChart.AnimationOption.SeriesAnimations)
    chart.legend().setVisible(True)
    chart.legend().setAlignment(Qt.AlignmentFlag.AlignBottom)

    serie = QPieSeries()
    colores = _colores_pie(len(datos))
    for i, (etiqueta, cantidad, porcentaje) in enumerate(datos):
        label = f"{etiqueta}\n{cantidad} ({porcentaje}%)"
        slice_ = serie.append(label, cantidad)
        slice_.setBrush(QBrush(QColor(colores[i])))
        slice_.setLabelVisible(True)
        slice_.setLabelColor(QColor("#1a1a1a" if _es_claro() else "#ffffff"))

    chart.addSeries(serie)
    _estilo_chart(chart)

    view = QChartView(chart)
    view.setRenderHint(QPainter.RenderHint.Antialiasing)
    view.setMinimumHeight(380)
    return view


def _crear_barras_anuales(datos, titulo, color="#3daee9"):
    """Gráfico de barras por año: [(anio_str, cantidad), ...]."""
    if not datos:
        return _sin_datos_label(titulo)

    chart = QChart()
    chart.setTitle(titulo)
    chart.setAnimationOptions(QChart.AnimationOption.SeriesAnimations)

    categorias = [d[0] for d in datos]
    valores = [d[1] for d in datos]

    barset = QBarSet("Registros")
    barset.setBrush(QBrush(QColor(color)))
    barset.setBorderColor(QColor(color))
    barset.append(valores)

    serie = QBarSeries()
    serie.append(barset)
    chart.addSeries(serie)

    eje_x = QBarCategoryAxis()
    eje_x.append(categorias)
    eje_x.setLabelsAngle(0)
    c_ax = _chart_colors()
    eje_x.setLabelsColor(QColor(c_ax["axis"]))
    eje_x.setTitleBrush(QBrush(QColor(c_ax["axis"])))
    eje_x.setTitleText("Año")
    eje_x.setGridLineColor(QColor(c_ax["grid"]))
    chart.addAxis(eje_x, Qt.AlignmentFlag.AlignBottom)
    serie.attachAxis(eje_x)

    eje_y = QValueAxis()
    max_val = max(valores) if valores else 10
    eje_y.setRange(0, max_val * 1.2)
    eje_y.setLabelsColor(QColor(c_ax["axis"]))
    eje_y.setTitleBrush(QBrush(QColor(c_ax["axis"])))
    eje_y.setGridLineColor(QColor(c_ax["grid"]))
    eje_y.setTitleText("Registros")
    chart.addAxis(eje_y, Qt.AlignmentFlag.AlignLeft)
    serie.attachAxis(eje_y)

    _estilo_chart(chart)

    view = QChartView(chart)
    view.setRenderHint(QPainter.RenderHint.Antialiasing)
    return view


def _crear_barras_mensuales(datos, titulo, color="#3daee9"):
    """Gráfico de barras por mes-año: [(anio, mes, cantidad), ...]."""
    if not datos:
        return _sin_datos_label(titulo)

    chart = QChart()
    chart.setTitle(titulo)
    chart.setAnimationOptions(QChart.AnimationOption.SeriesAnimations)

    MESES = {
        1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr", 5: "May", 6: "Jun",
        7: "Jul", 8: "Ago", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dic",
    }

    categorias = [f"{MESES[m]}\n{a}" for a, m, _ in datos]
    valores = [c for _, _, c in datos]

    barset = QBarSet("Registros")
    barset.setBrush(QBrush(QColor(color)))
    barset.setBorderColor(QColor(color))
    barset.append(valores)

    serie = QBarSeries()
    serie.append(barset)
    chart.addSeries(serie)

    eje_x = QBarCategoryAxis()
    eje_x.append(categorias)
    eje_x.setLabelsAngle(-60)
    c_ax2 = _chart_colors()
    eje_x.setLabelsColor(QColor(c_ax2["axis"]))
    eje_x.setTitleBrush(QBrush(QColor(c_ax2["axis"])))
    eje_x.setLabelsFont(QFont("Segoe UI", 7))
    eje_x.setGridLineColor(QColor(c_ax2["grid"]))
    chart.addAxis(eje_x, Qt.AlignmentFlag.AlignBottom)
    serie.attachAxis(eje_x)

    eje_y = QValueAxis()
    max_val = max(valores) if valores else 10
    eje_y.setRange(0, max_val * 1.2)
    eje_y.setLabelsColor(QColor(c_ax2["axis"]))
    eje_y.setTitleBrush(QBrush(QColor(c_ax2["axis"])))
    eje_y.setGridLineColor(QColor(c_ax2["grid"]))
    chart.addAxis(eje_y, Qt.AlignmentFlag.AlignLeft)
    serie.attachAxis(eje_y)

    _estilo_chart(chart)

    view = QChartView(chart)
    view.setRenderHint(QPainter.RenderHint.Antialiasing)
    view.setMinimumHeight(380)
    return view


def _crear_tabla(datos, titulo):
    """Tabla con columnas: Caja, Registros, Porcentaje."""
    if not datos:
        return _sin_datos_label(titulo)

    container = QWidget()
    lay = QVBoxLayout(container)
    lay.setContentsMargins(0, 0, 0, 0)

    lbl = QLabel(titulo)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setStyleSheet(f"font-size: 13px; font-weight: bold; color: {_label_color_titulo()}; padding: 6px; background: transparent;")
    lay.addWidget(lbl)

    tabla = QTableWidget(len(datos), 3)
    tabla.setHorizontalHeaderLabels(["Caja", "Registros", "Porcentaje"])
    tabla.horizontalHeader().setStyleSheet(_header_stylesheet())
    tabla.verticalHeader().setVisible(False)
    tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    tabla.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    tabla.setAlternatingRowColors(True)
    tabla.setStyleSheet(_table_stylesheet())

    font_caja = QFont("Segoe UI", 10)
    font_num = QFont("Segoe UI", 10, QFont.Weight.Bold)

    for i, (caja, cantidad, porcentaje) in enumerate(datos):
        item_caja = QTableWidgetItem(str(caja))
        item_caja.setFont(font_caja)
        item_caja.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        item_cant = QTableWidgetItem(str(cantidad))
        item_cant.setFont(font_num)
        item_cant.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        item_porc = QTableWidgetItem(f"{porcentaje}%")
        item_porc.setFont(font_num)
        item_porc.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        tabla.setItem(i, 0, item_caja)
        tabla.setItem(i, 1, item_cant)
        tabla.setItem(i, 2, item_porc)

    tabla.setColumnWidth(0, 200)
    tabla.setColumnWidth(1, 100)
    tabla.setColumnWidth(2, 100)
    tabla.setRowCount(len(datos))
    tabla.setMinimumHeight(min(len(datos) * 32 + 40, 500))

    lay.addWidget(tabla)
    return container


def _crear_stats_card(stats, campo):
    """Crea un QGroupBox con las métricas promedio de un campo de fecha."""
    if not stats or stats.get("con_fecha", 0) == 0:
        return None

    group = QGroupBox(f"Métricas de {campo.title()}")
    grid = QGridLayout(group)
    grid.setSpacing(6)
    # Tema claro: QGroupBox con borde y texto legible
    if _es_claro():
        group.setStyleSheet("QGroupBox { border: 1px solid #d0d0ca; border-radius: 6px; margin-top: 12px; font-weight: bold; color: #2d2d2d; } QGroupBox::title { color: #2d2d2d; }")
    else:
        group.setStyleSheet("QGroupBox { border: 1px solid #2a2a2a; border-radius: 6px; margin-top: 12px; font-weight: bold; color: #ffffff; } QGroupBox::title { color: #ffffff; }")

    font_label = QFont("Segoe UI", 10)
    font_value = QFont("Segoe UI", 10, QFont.Weight.Bold)

    metricas = [
        ("Registros con fecha:", f"{stats['con_fecha']} ({stats['porcentaje']}%)"),
        ("Desde:", stats["min"]),
        ("Hasta:", stats["max"]),
        ("Días de rango:", f"{stats['dias_rango']} días"),
        ("Promedio mensual:", f"{stats['promedio_por_mes']} registros/mes"),
    ]

    # Promedio anual
    pa = stats.get("promedio_anual", {})
    if pa:
        promedio_general = round(sum(pa.values()) / len(pa), 1)
        metricas.append(("Promedio anual:", f"{promedio_general} registros/año"))

    for i, (lbl_text, val_text) in enumerate(metricas):
        lbl = QLabel(lbl_text)
        lbl.setFont(font_label)
        lbl.setStyleSheet(f"color: {_label_color_secundario()}; background: transparent;")
        val = QLabel(str(val_text))
        val.setFont(font_value)
        val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        val.setStyleSheet(f"color: {_label_color_valor()}; background: transparent;")
        grid.addWidget(lbl, i, 0)
        grid.addWidget(val, i, 1)

    return group


def _crear_card_caja(info):
    """Crea una tarjeta resumen para una caja específica."""
    card = QWidget()
    card.setStyleSheet(_card_stylesheet())
    lay = QHBoxLayout(card)
    lay.setContentsMargins(15, 10, 15, 10)
    lay.setSpacing(30)

    font_label = QFont("Segoe UI", 10)
    font_value = QFont("Segoe UI", 14, QFont.Weight.Bold)

    # Total de la caja
    grp1 = QWidget()
    lay1 = QVBoxLayout(grp1)
    lbl1 = QLabel("Registros")
    lbl1.setFont(font_label)
    lbl1.setStyleSheet(f"color: {_label_color_suave()}; background: transparent;")
    lbl1.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay1.addWidget(lbl1)
    val1 = QLabel(str(info["total_caja"]))
    val1.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
    val1.setStyleSheet(f"color: {'#1a6fb8' if _es_claro() else '#3daee9'}; background: transparent;")
    val1.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay1.addWidget(val1)
    lay.addWidget(grp1)

    # Porcentaje del total
    grp2 = QWidget()
    lay2 = QVBoxLayout(grp2)
    lbl2 = QLabel("del total")
    lbl2.setFont(font_label)
    lbl2.setStyleSheet(f"color: {_label_color_suave()}; background: transparent;")
    lbl2.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay2.addWidget(lbl2)
    val2 = QLabel(f"{info['porcentaje_base']}%")
    val2.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
    val2.setStyleSheet(f"color: {'#2e7d32' if _es_claro() else '#43a047'}; background: transparent;")
    val2.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay2.addWidget(val2)
    lay.addWidget(grp2)

    # Total de la base
    grp3 = QWidget()
    lay3 = QVBoxLayout(grp3)
    lbl3 = QLabel("Base total")
    lbl3.setFont(font_label)
    lbl3.setStyleSheet(f"color: {_label_color_suave()}; background: transparent;")
    lbl3.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay3.addWidget(lbl3)
    val3 = QLabel(str(info["total_base"]))
    val3.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
    val3.setStyleSheet(f"color: {'#8a6d00' if _es_claro() else '#fdd835'}; background: transparent;")
    val3.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay3.addWidget(val3)
    lay.addWidget(grp3)

    return card


def _crear_card_temporal_caja(stats, campo, caja):
    """Crea un QGroupBox con las métricas temporales de una caja específica."""
    if not stats or stats.get("con_fecha", 0) == 0:
        return None

    group = QGroupBox(f"Métricas temporales de {caja} ({campo.title()})")
    grid = QGridLayout(group)
    grid.setSpacing(6)
    if _es_claro():
        group.setStyleSheet("QGroupBox { border: 1px solid #d0d0ca; border-radius: 6px; margin-top: 12px; font-weight: bold; color: #2d2d2d; } QGroupBox::title { color: #2d2d2d; }")
    else:
        group.setStyleSheet("QGroupBox { border: 1px solid #2a2a2a; border-radius: 6px; margin-top: 12px; font-weight: bold; color: #ffffff; } QGroupBox::title { color: #ffffff; }")


    font_label = QFont("Segoe UI", 10)
    font_value = QFont("Segoe UI", 10, QFont.Weight.Bold)

    metricas = [
        ("Registros con fecha:", f"{stats['con_fecha']} ({stats['porcentaje']}% del total base)"),
        ("Desde:", stats["min"]),
        ("Hasta:", stats["max"]),
        ("Días de rango:", f"{stats['dias_rango']} días"),
        ("Promedio mensual:", f"{stats['promedio_por_mes']} registros/mes"),
    ]

    por_anio = stats.get("por_anio", {})
    if por_anio:
        anio_max = max(por_anio, key=por_anio.get)
        metricas.append(("Año con más registros:", f"{anio_max} ({por_anio[anio_max]})"))

    for i, (lbl_text, val_text) in enumerate(metricas):
        lbl = QLabel(lbl_text)
        lbl.setFont(font_label)
        lbl.setStyleSheet(f"color: {_label_color_secundario()}; background: transparent;")
        val = QLabel(str(val_text))
        val.setFont(font_value)
        val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        val.setStyleSheet(f"color: {_label_color_valor()}; background: transparent;")
        grid.addWidget(lbl, i, 0)
        grid.addWidget(val, i, 1)

    return group


def _crear_card_estado(info):
    """Crea una tarjeta resumen para un estado específico."""
    card = QWidget()
    card.setStyleSheet(_card_stylesheet())
    lay = QHBoxLayout(card)
    lay.setContentsMargins(15, 10, 15, 10)
    lay.setSpacing(30)

    font_label = QFont("Segoe UI", 10)

    grp1 = QWidget()
    lay1 = QVBoxLayout(grp1)
    lbl1 = QLabel("Registros")
    lbl1.setFont(font_label)
    lbl1.setStyleSheet(f"color: {_label_color_suave()}; background: transparent;")
    lbl1.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay1.addWidget(lbl1)
    val1 = QLabel(str(info["total_estado"]))
    val1.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
    val1.setStyleSheet(f"color: {'#b71c1c' if _es_claro() else '#e53935'}; background: transparent;")
    val1.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay1.addWidget(val1)
    lay.addWidget(grp1)

    grp2 = QWidget()
    lay2 = QVBoxLayout(grp2)
    lbl2 = QLabel("del total")
    lbl2.setFont(font_label)
    lbl2.setStyleSheet(f"color: {_label_color_suave()}; background: transparent;")
    lbl2.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay2.addWidget(lbl2)
    val2 = QLabel(f"{info['porcentaje_base']}%")
    val2.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
    val2.setStyleSheet(f"color: {'#2e7d32' if _es_claro() else '#43a047'}; background: transparent;")
    val2.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay2.addWidget(val2)
    lay.addWidget(grp2)

    grp3 = QWidget()
    lay3 = QVBoxLayout(grp3)
    lbl3 = QLabel("Base total")
    lbl3.setFont(font_label)
    lbl3.setStyleSheet(f"color: {_label_color_suave()}; background: transparent;")
    lbl3.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay3.addWidget(lbl3)
    val3 = QLabel(str(info["total_base"]))
    val3.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
    val3.setStyleSheet(f"color: {'#8a6d00' if _es_claro() else '#fdd835'}; background: transparent;")
    val3.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay3.addWidget(val3)
    lay.addWidget(grp3)

    return card


def _crear_card_temporal_estado(stats, campo, estado):
    """Métricas temporales de un estado específico."""
    if not stats or stats.get("con_fecha", 0) == 0:
        return None

    group = QGroupBox(f"Métricas temporales de {estado} ({campo.title()})")
    grid = QGridLayout(group)
    grid.setSpacing(6)
    if _es_claro():
        group.setStyleSheet("QGroupBox { border: 1px solid #d0d0ca; border-radius: 6px; margin-top: 12px; font-weight: bold; color: #2d2d2d; } QGroupBox::title { color: #2d2d2d; }")
    else:
        group.setStyleSheet("QGroupBox { border: 1px solid #2a2a2a; border-radius: 6px; margin-top: 12px; font-weight: bold; color: #ffffff; } QGroupBox::title { color: #ffffff; }")


    font_label = QFont("Segoe UI", 10)
    font_value = QFont("Segoe UI", 10, QFont.Weight.Bold)

    metricas = [
        ("Registros con fecha:", f"{stats['con_fecha']} ({stats['porcentaje']}% del total base)"),
        ("Desde:", stats["min"]),
        ("Hasta:", stats["max"]),
        ("Días de rango:", f"{stats['dias_rango']} días"),
        ("Promedio mensual:", f"{stats['promedio_por_mes']} registros/mes"),
    ]

    por_anio = stats.get("por_anio", {})
    if por_anio:
        anio_max = max(por_anio, key=por_anio.get)
        metricas.append(("Año con más registros:", f"{anio_max} ({por_anio[anio_max]})"))

    for i, (lbl_text, val_text) in enumerate(metricas):
        lbl = QLabel(lbl_text)
        lbl.setFont(font_label)
        lbl.setStyleSheet(f"color: {_label_color_secundario()}; background: transparent;")
        val = QLabel(str(val_text))
        val.setFont(font_value)
        val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        val.setStyleSheet(f"color: {_label_color_valor()}; background: transparent;")
        grid.addWidget(lbl, i, 0)
        grid.addWidget(val, i, 1)

    return group


def _crear_card_campo(info):
    """Tarjeta resumen para campo dinámico."""
    card = QWidget()
    card.setStyleSheet(_card_stylesheet())
    lay = QHBoxLayout(card)
    lay.setContentsMargins(15, 10, 15, 10)
    lay.setSpacing(30)

    font_label = QFont("Segoe UI", 10)

    grp1 = QWidget()
    lay1 = QVBoxLayout(grp1)
    lbl1 = QLabel("Registros")
    lbl1.setFont(font_label)
    lbl1.setStyleSheet(f"color: {_label_color_suave()}; background: transparent;")
    lbl1.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay1.addWidget(lbl1)
    val1 = QLabel(str(info["total_valor"]))
    val1.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
    val1.setStyleSheet(f"color: {'#e65100' if _es_claro() else '#fb8c00'}; background: transparent;")
    val1.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay1.addWidget(val1)
    lay.addWidget(grp1)

    grp2 = QWidget()
    lay2 = QVBoxLayout(grp2)
    lbl2 = QLabel("del total")
    lbl2.setFont(font_label)
    lbl2.setStyleSheet(f"color: {_label_color_suave()}; background: transparent;")
    lbl2.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay2.addWidget(lbl2)
    val2 = QLabel(f"{info['porcentaje_base']}%")
    val2.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
    val2.setStyleSheet(f"color: {'#2e7d32' if _es_claro() else '#43a047'}; background: transparent;")
    val2.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay2.addWidget(val2)
    lay.addWidget(grp2)

    grp3 = QWidget()
    lay3 = QVBoxLayout(grp3)
    lbl3 = QLabel("Base total")
    lbl3.setFont(font_label)
    lbl3.setStyleSheet(f"color: {_label_color_suave()}; background: transparent;")
    lbl3.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay3.addWidget(lbl3)
    val3 = QLabel(str(info["total_base"]))
    val3.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
    val3.setStyleSheet(f"color: {'#8a6d00' if _es_claro() else '#fdd835'}; background: transparent;")
    val3.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay3.addWidget(val3)
    lay.addWidget(grp3)

    grp4 = QWidget()
    lay4 = QVBoxLayout(grp4)
    lbl4 = QLabel(f"{info['campo']}")
    lbl4.setFont(font_label)
    lbl4.setStyleSheet(f"color: {_label_color_suave()}; background: transparent;")
    lbl4.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay4.addWidget(lbl4)
    val4 = QLabel(str(info["valor"])[:18])
    val4.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
    val4.setStyleSheet(f"color: {_label_color_valor()}; background: transparent;")
    val4.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay4.addWidget(val4)
    lay.addWidget(grp4)

    return card


def _crear_card_temporal_campo(stats, campo_temporal, campo, valor):
    if not stats or stats.get("con_fecha", 0) == 0:
        return None
    group = QGroupBox(f"Métricas temporales de {campo}={valor} ({campo_temporal.title()})")
    grid = QGridLayout(group)
    grid.setSpacing(6)
    if _es_claro():
        group.setStyleSheet("QGroupBox { border: 1px solid #d0d0ca; border-radius: 6px; margin-top: 12px; font-weight: bold; color: #2d2d2d; } QGroupBox::title { color: #2d2d2d; }")
    else:
        group.setStyleSheet("QGroupBox { border: 1px solid #2a2a2a; border-radius: 6px; margin-top: 12px; font-weight: bold; color: #ffffff; } QGroupBox::title { color: #ffffff; }")

    font_label = QFont("Segoe UI", 10)
    font_value = QFont("Segoe UI", 10, QFont.Weight.Bold)
    metricas = [
        ("Registros con fecha:", f"{stats['con_fecha']} ({stats['porcentaje']}% del total base)"),
        ("Desde:", stats["min"]),
        ("Hasta:", stats["max"]),
        ("Días de rango:", f"{stats['dias_rango']} días"),
        ("Promedio mensual:", f"{stats['promedio_por_mes']} registros/mes"),
    ]
    por_anio = stats.get("por_anio", {})
    if por_anio:
        anio_max = max(por_anio, key=por_anio.get)
        metricas.append(("Año con más registros:", f"{anio_max} ({por_anio[anio_max]})"))
    for i, (lbl_text, val_text) in enumerate(metricas):
        lbl = QLabel(lbl_text)
        lbl.setFont(font_label)
        lbl.setStyleSheet(f"color: {_label_color_secundario()}; background: transparent;")
        val = QLabel(str(val_text))
        val.setFont(font_value)
        val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        val.setStyleSheet(f"color: {_label_color_valor()}; background: transparent;")
        grid.addWidget(lbl, i, 0)
        grid.addWidget(val, i, 1)
    return group


def _crear_tabla_fechas(lista_fechas, titulo, limite_muestra=200):
    """Tabla de fechas ordenadas (registro)."""
    if not lista_fechas:
        return _sin_datos_label(titulo)

    container = QWidget()
    lay = QVBoxLayout(container)
    lay.setContentsMargins(0, 0, 0, 0)

    lbl = QLabel(titulo)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setStyleSheet(f"font-size: 13px; font-weight: bold; color: {_label_color_titulo()}; padding: 6px; background: transparent;")
    lay.addWidget(lbl)

    mostrar = lista_fechas[:limite_muestra]
    tabla = QTableWidget(len(mostrar), 2)
    tabla.setHorizontalHeaderLabels(["#", "Fecha entrada (registro)"])
    tabla.horizontalHeader().setStyleSheet(
_header_stylesheet()
    )
    tabla.verticalHeader().setVisible(False)
    tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    tabla.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    tabla.setAlternatingRowColors(True)
    tabla.setStyleSheet(_table_stylesheet())
    for i, fecha in enumerate(mostrar):
        item_n = QTableWidgetItem(str(i + 1))
        item_n.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        item_f = QTableWidgetItem(str(fecha))
        item_f.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        tabla.setItem(i, 0, item_n)
        tabla.setItem(i, 1, item_f)

    tabla.setColumnWidth(0, 50)
    tabla.horizontalHeader().setStretchLastSection(True)
    # Altura dinámica pero legible
    tabla.setMinimumHeight(min(len(mostrar) * 28 + 40, 380))
    tabla.setMaximumHeight(380)
    lay.addWidget(tabla)

    if len(lista_fechas) > limite_muestra:
        lbl_mas = QLabel(f"... y {len(lista_fechas) - limite_muestra} más")
        lbl_mas.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_mas.setStyleSheet(f"color: {_label_color_suave()}; font-style: italic; background: transparent;")
        lay.addWidget(lbl_mas)

    return container


def _crear_tabla_egresos(lista_egresos, titulo, limite_muestra=200):
    """Tabla de cambios de estado (egreso + estado) ordenados."""
    if not lista_egresos:
        return _sin_datos_label(titulo)

    container = QWidget()
    lay = QVBoxLayout(container)
    lay.setContentsMargins(0, 0, 0, 0)

    lbl = QLabel(titulo)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setStyleSheet(f"font-size: 13px; font-weight: bold; color: {_label_color_titulo()}; padding: 6px; background: transparent;")
    lay.addWidget(lbl)

    mostrar = lista_egresos[:limite_muestra]
    tiene_estado = any(e[1] for e in mostrar)
    cols = 3 if tiene_estado else 2
    tabla = QTableWidget(len(mostrar), cols)
    headers = ["#", "Fecha egreso", "Estado"] if tiene_estado else ["#", "Fecha egreso"]
    tabla.setHorizontalHeaderLabels(headers)
    tabla.horizontalHeader().setStyleSheet(
_header_stylesheet()
    )
    tabla.verticalHeader().setVisible(False)
    tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    tabla.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    tabla.setAlternatingRowColors(True)
    tabla.setStyleSheet(_table_stylesheet())
    for i, (fecha, estado) in enumerate(mostrar):
        item_n = QTableWidgetItem(str(i + 1))
        item_n.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        item_f = QTableWidgetItem(str(fecha))
        item_f.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        tabla.setItem(i, 0, item_n)
        tabla.setItem(i, 1, item_f)
        if tiene_estado:
            item_e = QTableWidgetItem(str(estado))
            item_e.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            tabla.setItem(i, 2, item_e)

    tabla.setColumnWidth(0, 50)
    tabla.setColumnWidth(1, 160)
    if tiene_estado:
        tabla.horizontalHeader().setStretchLastSection(True)
    tabla.setMinimumHeight(min(len(mostrar) * 28 + 40, 380))
    tabla.setMaximumHeight(380)
    lay.addWidget(tabla)

    if len(lista_egresos) > limite_muestra:
        lbl_mas = QLabel(f"... y {len(lista_egresos) - limite_muestra} más")
        lbl_mas.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_mas.setStyleSheet(f"color: {_label_color_suave()}; font-style: italic; background: transparent;")
        lay.addWidget(lbl_mas)

    return container


def _crear_tabla_combinada(lista_combinada, titulo, limite_muestra=200):
    """Tabla combinada entrada (registro) + egreso + estado, ordenada por fecha ascendente."""
    if not lista_combinada:
        return _sin_datos_label(titulo)

    container = QWidget()
    lay = QVBoxLayout(container)
    lay.setContentsMargins(0, 0, 0, 0)

    lbl = QLabel(titulo)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setStyleSheet(f"font-size: 13px; font-weight: bold; color: {_label_color_titulo()}; padding: 6px; background: transparent;")
    lay.addWidget(lbl)

    mostrar = lista_combinada[:limite_muestra]
    tiene_egreso = any(r[1] for r in mostrar)
    tiene_estado = any(r[2] for r in mostrar)

    # Columnas dinámicas según datos disponibles
    headers = ["#", "Entrada (registro)"]
    if tiene_egreso:
        headers.append("Egreso")
    if tiene_estado:
        headers.append("Estado")

    tabla = QTableWidget(len(mostrar), len(headers))
    tabla.setHorizontalHeaderLabels(headers)
    tabla.horizontalHeader().setStyleSheet(
_header_stylesheet()
    )
    tabla.verticalHeader().setVisible(False)
    tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    tabla.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    tabla.setAlternatingRowColors(True)
    tabla.setStyleSheet(_table_stylesheet())
    for i, (registro, egreso, estado) in enumerate(mostrar):
        col = 0
        item_n = QTableWidgetItem(str(i + 1))
        item_n.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        tabla.setItem(i, col, item_n)
        col += 1
        item_r = QTableWidgetItem(str(registro) if registro else "—")
        item_r.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        if not registro:
            item_r.setForeground(QColor("#666666"))
        tabla.setItem(i, col, item_r)
        col += 1
        if tiene_egreso:
            item_e = QTableWidgetItem(str(egreso) if egreso else "—")
            item_e.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            if not egreso:
                item_e.setForeground(QColor("#666666"))
            tabla.setItem(i, col, item_e)
            col += 1
        if tiene_estado:
            item_s = QTableWidgetItem(str(estado) if estado else "—")
            item_s.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            tabla.setItem(i, col, item_s)

    tabla.setColumnWidth(0, 40)
    if len(headers) > 2:
        tabla.setColumnWidth(1, 160)
        if tiene_egreso:
            tabla.setColumnWidth(2, 140)
    tabla.horizontalHeader().setStretchLastSection(True)
    # Altura para lectura sin colapsar, con scroll de página
    tabla.setMinimumHeight(min(len(mostrar) * 28 + 40, 420))
    tabla.setMaximumHeight(420)
    lay.addWidget(tabla)

    if len(lista_combinada) > limite_muestra:
        lbl_mas = QLabel(f"... y {len(lista_combinada) - limite_muestra} más (ordenados por fecha ascendente)")
        lbl_mas.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_mas.setStyleSheet(f"color: {_label_color_suave()}; font-style: italic; background: transparent;")
        lay.addWidget(lbl_mas)

    return container


class DialogoEstadisticas(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Estadísticas de Bases de Datos")
        self.setMinimumSize(900, 650)
        self.resize(1050, 750)
        # Tema: aplicar fondo legible según tema actual
        if _es_claro():
            self.setStyleSheet("QDialog { background-color: #f0f0ea; color: #2d2d2d; }")
        else:
            self.setStyleSheet("QDialog { background-color: #000000; color: #f0f0f0; }")
        try:
            aplicar_fondo_efecto_actual(self)
            # Para listas que aceptan fondo, también aplicar al viewport
            from PySide6.QtWidgets import QWidget as _FondoWidget
            for lst in self.findChildren(_FondoWidget):
                from PySide6.QtWidgets import QTreeView, QTableView, QListWidget
                if isinstance(lst, (QTreeView, QTableView, QListWidget)):
                    try:
                        vp = lst.viewport() if hasattr(lst, 'viewport') else lst
                        aplicar_fondo_efecto_actual(vp)
                        # Hacer que el viewport sea transparente para ver el fondo
                        vp.setStyleSheet("background: transparent;")
                    except Exception:
                        pass
        except Exception:
            pass
        # No modal: no bloquea ventana principal, se cierra con X o al cerrar principal
        self.setWindowModality(Qt.WindowModality.NonModal)
        self.setModal(False)
        # Permitir cerrar con X y que se destruya
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)

        layout = QVBoxLayout(self)

        # ─── Selector de base ───
        fila_sel = QHBoxLayout()
        lbl = QLabel("Base de datos:")
        lbl.setStyleSheet(f"color: {_label_color_titulo()}; font-weight: bold; background: transparent;")
        fila_sel.addWidget(lbl)

        self.combo_bases = QComboBox()
        self.combo_bases.setMinimumWidth(200)
        self.combo_bases.setStyleSheet(_combobox_style())
        self.combo_bases.currentIndexChanged.connect(self._actualizar)
        fila_sel.addWidget(self.combo_bases)

        fila_sel.addStretch(1)

        self.btn_cerrar = QPushButton("Cerrar")
        self.btn_cerrar.setStyleSheet(_pushbutton_style())
        self.btn_cerrar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cerrar.clicked.connect(self.accept)
        # Evitar que Enter active el botón y cierre el diálogo
        self.btn_cerrar.setAutoDefault(False)
        self.btn_cerrar.setDefault(False)
        fila_sel.addWidget(self.btn_cerrar)

        layout.addLayout(fila_sel)

        # ─── Barra de progreso (no bloquea UI) ───
        fila_carga = QHBoxLayout()
        self.lbl_cargando = QLabel("")
        self.lbl_cargando.setStyleSheet(f"color: {"#2979b9" if _es_claro() else "#3daee9"}; font-style: italic; font-size: 12px; background: transparent;")
        self.lbl_cargando.setVisible(False)
        fila_carga.addWidget(self.lbl_cargando)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)  # indeterminado
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.setVisible(False)
        self.progress.setStyleSheet(_progress_style())
        fila_carga.addWidget(self.progress)
        layout.addLayout(fila_carga)

        # Workers (para no congelar en bases grandes como IPS) - lista para evitar QThread destroyed while running
        self._all_workers = []
        self._worker_base = None
        self._worker_caja = None
        self._worker_estado = None
        self._worker_campo = None
        self._worker_valores = None
        self._worker_reportes = None
        self._base_actual = None
        self._is_closing = False
        self._pending_base = None
        self._pending_caja = None
        self._pending_estado = None
        self._pending_campo = None
        self._pending_valores = None

        # ─── Tabs ───
        self.tabs = QTabWidget()
        if _es_claro():
            self.tabs.setStyleSheet(
                "QTabWidget::pane { border: 1px solid #d0d0ca; background: #f0f0ea; }"
                "QTabBar::tab { background: #e0e0da; color: #6a6a6a; padding: 8px 16px; font-weight: bold; border: 1px solid #d0d0ca; }"
                "QTabBar::tab:selected { background: #ffffff; color: #2d2d2d; }"
                "QTabBar::tab:hover { background: #e8e8e2; }"
            )
        else:
            self.tabs.setStyleSheet(
                "QTabWidget::pane { border: 1px solid #333333; }"
                "QTabBar::tab { background: #1a1a1a; color: #cccccc;"
                " padding: 8px 16px; font-weight: bold; }"
                "QTabBar::tab:selected { background: #2a2a2a; color: #ffffff; }"
            )
        layout.addWidget(self.tabs)
        self._crear_tab_auditoria()
        self._crear_tab_verificados()
        self._crear_tab_auditoria_planillas()
        # Abrir mostrando la pestaña nueva y evitar que quede fuera de vista
        # cuando el ancho de la ventana obliga a desplazar la barra de pestañas.
        self.tabs.setCurrentWidget(self._tab_actividad)

        bases = lista_bases()
        if bases:
            self.combo_bases.addItems(bases)

    def _crear_tab_auditoria_planillas(self):
        """Historial y resumen de exportaciones/impresiones de planillas."""
        tab = QWidget()
        tab.setObjectName("tab_auditoria_planillas")
        root = QVBoxLayout(tab)

        filtros = QHBoxLayout()
        self.planillas_desde = QDateEdit()
        self.planillas_desde.setCalendarPopup(True)
        self.planillas_desde.setDisplayFormat("dd/MM/yyyy")
        self.planillas_desde.setDate(QDate(2000, 1, 1))
        self.planillas_hasta = QDateEdit()
        self.planillas_hasta.setCalendarPopup(True)
        self.planillas_hasta.setDisplayFormat("dd/MM/yyyy")
        self.planillas_hasta.setDate(QDate.currentDate())
        self.planillas_usuario = QLineEdit()
        self.planillas_usuario.setPlaceholderText("Usuario")
        self.planillas_nombre = QLineEdit()
        self.planillas_nombre.setPlaceholderText("Planilla")
        self.planillas_base = QLineEdit()
        self.planillas_base.setPlaceholderText("Base origen")
        for etiqueta, widget in (
            ("Desde:", self.planillas_desde),
            ("Hasta:", self.planillas_hasta),
            ("Usuario:", self.planillas_usuario),
            ("Planilla:", self.planillas_nombre),
            ("Base:", self.planillas_base),
        ):
            filtros.addWidget(QLabel(etiqueta))
            filtros.addWidget(widget)
        self.planillas_consultar = QPushButton("Consultar historial")
        self.planillas_consultar.clicked.connect(
            self._consultar_auditoria_planillas
        )
        filtros.addWidget(self.planillas_consultar)
        root.addLayout(filtros)

        self.planillas_resumen = QLabel(
            "Auditoría almacenada en impresiones/planillas_impresion.db"
        )
        self.planillas_resumen.setWordWrap(True)
        root.addWidget(self.planillas_resumen)

        self.planillas_exportar = QPushButton("Exportar historial a Excel")
        self.planillas_exportar.clicked.connect(
            self._exportar_auditoria_planillas
        )
        root.addWidget(self.planillas_exportar, 0, Qt.AlignmentFlag.AlignLeft)

        self.planillas_tabla = QTableWidget(0, 9)
        self.planillas_tabla.setHorizontalHeaderLabels([
            "ID", "Fecha UTC", "Acción", "Usuario", "Planilla",
            "Base", "ID registro", "Filas", "Destino",
        ])
        root.addWidget(self.planillas_tabla, 1)
        self.planillas_auditoria_rows = []
        self.tabs.addTab(tab, "Auditoría de planillas")

    def _consultar_auditoria_planillas(self):
        desde = self.planillas_desde.date()
        hasta = self.planillas_hasta.date()
        if desde > hasta:
            QMessageBox.warning(
                self, "Rango inválido",
                "La fecha 'Desde' no puede ser posterior a 'Hasta'.",
            )
            return
        try:
            from planillas_impresion import GestorPlanillas

            gestor = GestorPlanillas("")
            filas = gestor.consultar_auditoria(
                desde=desde.toString("yyyy-MM-dd"),
                hasta=hasta.addDays(1).toString("yyyy-MM-dd"),
                usuario=self.planillas_usuario.text().strip() or None,
                planilla=self.planillas_nombre.text().strip() or None,
                base=self.planillas_base.text().strip() or None,
            )
            resumen = gestor.resumen_auditoria(filas)
        except Exception as exc:
            QMessageBox.critical(
                self, "Error de auditoría de planillas", str(exc)
            )
            return

        self.planillas_auditoria_rows = filas
        self.planillas_tabla.setRowCount(len(filas))
        columnas = (
            "id", "fecha_utc", "evento", "usuario", "planilla",
            "base", "registro_id", "cantidad_filas", "destino",
        )
        for i, fila in enumerate(filas):
            for j, columna in enumerate(columnas):
                self.planillas_tabla.setItem(
                    i, j, QTableWidgetItem(str(fila.get(columna, "") or ""))
                )
        por_evento = ", ".join(
            f"{evento}: {cantidad}"
            for evento, cantidad in sorted(resumen["por_evento"].items())
        ) or "sin acciones"
        por_usuario = ", ".join(
            f"{usuario}: {cantidad}"
            for usuario, cantidad in sorted(resumen["por_usuario"].items())
        ) or "sin usuarios"
        por_base = ", ".join(
            f"{base}: {cantidad}"
            for base, cantidad in sorted(resumen["por_base"].items())
        ) or "sin bases"
        self.planillas_resumen.setText(
            f"Eventos: {resumen['total_eventos']} | Acciones: {por_evento}"
            f" | Por usuario: {por_usuario} | Por base: {por_base}"
        )

    def _exportar_auditoria_planillas(self):
        if not self.planillas_auditoria_rows:
            self._consultar_auditoria_planillas()
        if not self.planillas_auditoria_rows:
            return
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Exportar auditoría de planillas",
            "auditoria_planillas.xlsx", "Excel (*.xlsx)",
        )
        if not ruta:
            return
        if not ruta.lower().endswith(".xlsx"):
            ruta += ".xlsx"
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font

            wb = Workbook()
            ws = wb.active
            ws.title = "Auditoría planillas"
            cabeceras = [
                "ID", "Fecha UTC", "Acción", "Usuario", "Planilla",
                "Base", "ID registro", "Filas", "Destino",
            ]
            ws.append(cabeceras)
            for cell in ws[1]:
                cell.font = Font(bold=True)
            for fila in self.planillas_auditoria_rows:
                ws.append([
                    fila.get("id"), fila.get("fecha_utc"), fila.get("evento"),
                    fila.get("usuario"), fila.get("planilla"), fila.get("base"),
                    fila.get("registro_id"), fila.get("cantidad_filas"),
                    fila.get("destino"),
                ])
            ws.freeze_panes = "A2"
            wb.save(ruta)
            QMessageBox.information(
                self, "Auditoría exportada", f"Archivo guardado en:\n{ruta}"
            )
        except Exception as exc:
            QMessageBox.critical(
                self, "Error al exportar auditoría", str(exc)
            )

    def _crear_tab_auditoria(self):
        tab = QWidget(); tab.setObjectName("tab_auditoria"); form = QFormLayout(tab)
        self._tab_auditoria = tab
        self.audit_id = QLineEdit(); self.audit_estado = QLineEdit(); self.audit_usuario = QLineEdit()
        self.audit_desde = QDateEdit(); self.audit_hasta = QDateEdit()
        self.audit_desde.setCalendarPopup(True); self.audit_hasta.setCalendarPopup(True)
        self.audit_desde.setDate(QDate(2000,1,1)); self.audit_hasta.setDate(QDate.currentDate())
        form.addRow('Identificador:', self.audit_id); form.addRow('Estado:', self.audit_estado); form.addRow('Usuario:', self.audit_usuario)
        form.addRow('Desde:', self.audit_desde); form.addRow('Hasta:', self.audit_hasta)
        self.audit_btn = QPushButton('Consultar movimientos'); self.audit_export = QPushButton('Exportar auditoría a Excel')
        self.audit_table = QTableWidget(0, 8); self.audit_table.setHorizontalHeaderLabels(['ID','Registro','Identificador','Anterior','Nuevo','Fecha UTC','Usuario','Origen'])
        self.audit_summary = QLabel('Sin consulta')
        form.addRow(self.audit_btn); form.addRow(self.audit_export); form.addRow(self.audit_summary); form.addRow(self.audit_table)
        self.audit_btn.clicked.connect(self._consultar_auditoria); self.audit_export.clicked.connect(self._exportar_auditoria)
        self.audit_rows = []; self.tabs.addTab(tab, 'Auditoría de movimientos')
        actividad = QWidget()
        actividad.setObjectName("tab_auditoria_actividad")
        actividad_layout = QVBoxLayout(actividad)
        filtros = QHBoxLayout()
        self.act_usuario = QLineEdit(); self.act_usuario.setPlaceholderText("Usuario")
        self.act_accion = QLineEdit(); self.act_accion.setPlaceholderText("Acción")
        self.act_base = QLineEdit(); self.act_base.setPlaceholderText("Base")
        for widget in (self.act_usuario, self.act_accion, self.act_base):
            filtros.addWidget(widget)
        self.act_consultar = QPushButton("Consultar actividad")
        self.act_consultar.clicked.connect(self._consultar_actividad)
        filtros.addWidget(self.act_consultar)
        actividad_layout.addLayout(filtros)
        self.act_resumen = QLabel("Auditoría central: auditoria_actividad.db")
        actividad_layout.addWidget(self.act_resumen)
        self.act_tabla = QTableWidget(0, 7)
        self.act_tabla.setHorizontalHeaderLabels(
            ["ID", "Fecha", "Usuario", "Acción", "Origen", "Base", "Registro"]
        )
        actividad_layout.addWidget(self.act_tabla)
        self.act_rows = []
        self.tabs.addTab(actividad, "Auditoría de actividad")
        self.tabs.setTabToolTip(
            self.tabs.indexOf(actividad),
            "Registro centralizado de inicios de sesión, consultas y cambios",
        )
        self._tab_actividad = actividad

    def _consultar_actividad(self):
        try:
            from controller.auditoria_actividad import consultar_eventos
            self.act_rows = consultar_eventos(
                usuario=self.act_usuario.text().strip() or None,
                accion=self.act_accion.text().strip() or None,
                base=self.act_base.text().strip() or None,
            )
            self.act_tabla.setRowCount(len(self.act_rows))
            for i, fila in enumerate(self.act_rows):
                valores = [fila.get(c) for c in (
                    "id", "ocurrido_en", "usuario", "accion",
                    "origen", "base", "registro_id",
                )]
                for j, valor in enumerate(valores):
                    self.act_tabla.setItem(i, j, QTableWidgetItem(str(valor or "")))
            self.act_resumen.setText(
                f"Eventos: {len(self.act_rows)} | Base: auditoria_actividad.db"
            )
        except Exception as exc:
            QMessageBox.critical(self, "Error de auditoría", str(exc))

    def _consultar_auditoria(self):
        from controller.auditoria_movimientos import consultar_movimientos, resumen_movimientos
        base=self.combo_bases.currentText()
        desde = self.audit_desde.date().toString('yyyy-MM-ddT00:00:00.000Z') if self.audit_desde.date().isValid() else None
        hasta = self.audit_hasta.date().addDays(1).toString('yyyy-MM-ddT00:00:00.000Z') if self.audit_hasta.date().isValid() else None
        self.audit_rows=consultar_movimientos(base, inicio=desde, fin=hasta, identificador=self.audit_id.text().strip() or None, estado=self.audit_estado.text().strip() or None, usuario=self.audit_usuario.text().strip() or None)
        s = resumen_movimientos(self.audit_rows)
        self.audit_summary.setText(f"Movimientos: {s['total_movimientos']} | Registros únicos: {s['registros_unicos']}")
        self.audit_table.setRowCount(len(self.audit_rows))
        for i,r in enumerate(self.audit_rows):
            vals=[r.get('id_movimiento'),r.get('id_registro'),r.get('identificador_documental'),r.get('estado_anterior'),r.get('estado_nuevo'),r.get('ocurrido_en_utc'),r.get('usuario_login'),r.get('origen')]
            for j,v in enumerate(vals): self.audit_table.setItem(i,j,QTableWidgetItem(str(v or '')))

    def _exportar_auditoria(self):
        if not self.audit_rows: self._consultar_auditoria()
        if not self.audit_rows: return
        path,_=QFileDialog.getSaveFileName(self,'Exportar auditoría','auditoria_movimientos.xlsx','Excel (*.xlsx)')
        if path:
            from controller.auditoria_movimientos import exportar_movimientos_xlsx
            exportar_movimientos_xlsx(path,self.combo_bases.currentText(),self.audit_rows)

    # ─── Reportes de verificados ───

    def _crear_tab_verificados(self):
        """Pestaña de reportes de archivos verificados por periodo y búsqueda."""
        tab = QWidget()
        tab.setObjectName("tab_verificados")
        self._tab_verificados = tab
        root = QVBoxLayout(tab)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        fila = QHBoxLayout()
        fila.addWidget(QLabel("Modo:"))
        self.rep_modo = QComboBox()
        self.rep_modo.setStyleSheet(_combobox_style())
        self.rep_modo.addItem("Reporte por periodo", "periodo")
        self.rep_modo.addItem("Historial de un archivo", "historial")
        self.rep_modo.currentIndexChanged.connect(self._on_modo_reporte_cambiado)
        fila.addWidget(self.rep_modo)

        self.rep_lbl_periodo = QLabel("Periodo:")
        fila.addWidget(self.rep_lbl_periodo)
        self.rep_periodo = QComboBox()
        self.rep_periodo.setStyleSheet(_combobox_style())
        for clave in PERIODOS:
            self.rep_periodo.addItem(etiqueta_periodo(clave), clave)
        fila.addWidget(self.rep_periodo)

        fila.addWidget(QLabel("Desde:"))
        self.rep_desde = QDateEdit()
        self.rep_desde.setCalendarPopup(True)
        self.rep_desde.setDisplayFormat("dd/MM/yyyy")
        self.rep_desde.setDate(QDate(1900, 1, 1))
        self.rep_desde.setStyleSheet(_combobox_style())
        fila.addWidget(self.rep_desde)

        fila.addWidget(QLabel("Hasta:"))
        self.rep_hasta = QDateEdit()
        self.rep_hasta.setCalendarPopup(True)
        self.rep_hasta.setDisplayFormat("dd/MM/yyyy")
        self.rep_hasta.setDate(QDate(2100, 12, 31))
        self.rep_hasta.setStyleSheet(_combobox_style())
        fila.addWidget(self.rep_hasta)

        fila.addWidget(QLabel("Buscar archivo:"))
        self.rep_buscar = QLineEdit()
        self.rep_buscar.setPlaceholderText("Expediente, nombre, cuenta, ID...")
        self.rep_buscar.setMinimumWidth(180)
        self.rep_buscar.setStyleSheet(_combobox_style())
        fila.addWidget(self.rep_buscar)

        fila.addWidget(QLabel("En:"))
        self.rep_campo = QComboBox()
        self.rep_campo.setStyleSheet(_combobox_style())
        self.rep_campo.addItem("Todos los campos", "")
        fila.addWidget(self.rep_campo)

        self.rep_generar = QPushButton("Generar reporte")
        self.rep_generar.setStyleSheet(_pushbutton_style())
        self.rep_generar.setCursor(Qt.CursorShape.PointingHandCursor)
        fila.addWidget(self.rep_generar)

        self.rep_exportar = QPushButton("Exportar a Excel")
        self.rep_exportar.setStyleSheet(_pushbutton_style())
        self.rep_exportar.setCursor(Qt.CursorShape.PointingHandCursor)
        fila.addWidget(self.rep_exportar)
        fila.addStretch(1)
        root.addLayout(fila)

        fila2 = QHBoxLayout()
        self.rep_auditoria = QCheckBox("Usar auditoría si existe")
        self.rep_auditoria.setChecked(True)
        self.rep_auditoria.setToolTip(
            "Prioriza la fecha de MovimientosEstado; si no hay, usa egreso, texto del estado o registro."
        )
        fila2.addWidget(self.rep_auditoria)
        fila2.addStretch(1)
        root.addLayout(fila2)

        self.rep_resumen = QLabel("Sin reporte generado")
        self.rep_resumen.setStyleSheet(
            f"color: {_label_color_secundario()}; font-weight: bold; background: transparent;"
        )
        self.rep_resumen.setWordWrap(True)
        root.addWidget(self.rep_resumen)

        self.rep_contenedor = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        if _es_claro():
            scroll.setStyleSheet(
                "QScrollArea { background: transparent; border: none; }"
                "QScrollBar:vertical { background: #e8e8e2; width: 10px; }"
                "QScrollBar::handle:vertical { background: #c8c8c2; border-radius: 5px; }"
            )
        else:
            scroll.setStyleSheet(
                "QScrollArea { background: transparent; border: none; }"
                "QScrollBar:vertical { background: #1a1a1a; width: 10px; }"
                "QScrollBar::handle:vertical { background: #3a3a3a; border-radius: 5px; }"
            )
        scroll.setWidget(self.rep_contenedor)
        root.addWidget(scroll)

        self.rep_actual = None
        self.rep_generar.clicked.connect(self._generar_reporte)
        self.rep_exportar.clicked.connect(self._exportar_reporte)
        self.rep_buscar.returnPressed.connect(self._generar_reporte)
        return tab

    def _on_modo_reporte_cambiado(self):
        es_historial = self.rep_modo.currentData() == "historial"
        self.rep_periodo.setEnabled(not es_historial)
        self.rep_lbl_periodo.setEnabled(not es_historial)
        self.rep_generar.setText("Buscar historial" if es_historial else "Generar reporte")
        self.rep_buscar.setPlaceholderText(
            "ID, expediente, nombre, cuenta..." if es_historial
            else "Expediente, nombre, cuenta, ID... (opcional)"
        )
        self.rep_actual = None
        self.rep_resumen.setText(
            "Modo historial: ingrese el archivo a buscar" if es_historial
            else "Sin reporte generado"
        )

    def _cargar_campos_busqueda(self, base):
        combo = getattr(self, "rep_campo", None)
        if combo is None:
            return
        anterior = combo.currentData() or ""
        combo.blockSignals(True)
        combo.clear()
        combo.addItem("Todos los campos", "")
        try:
            for col in columnas_reporte(base):
                combo.addItem(col, col)
        except Exception:
            pass
        indice = combo.findData(anterior)
        combo.setCurrentIndex(max(0, indice))
        combo.blockSignals(False)

    def _generar_reporte(self):
        base = self.combo_bases.currentText()
        if not base:
            return
        modo = self.rep_modo.currentData() or "periodo"
        busqueda = self.rep_buscar.text().strip()
        if modo == "historial" and not busqueda:
            QMessageBox.warning(
                self, "Falta el archivo", "Ingrese un ID, expediente, nombre u otro dato para buscar."
            )
            return
        periodo = self.rep_periodo.currentData() or "anual"
        desde = self.rep_desde.date().toString("yyyy-MM-dd")
        hasta = self.rep_hasta.date().toString("yyyy-MM-dd")
        if desde and hasta and desde > hasta:
            QMessageBox.warning(self, "Rango inválido", "La fecha 'Desde' no puede ser mayor que 'Hasta'.")
            return

        self.rep_actual = None
        self.rep_resumen.setText("Generando reporte...")
        self._mostrar_carga_contenedor(
            self.rep_contenedor,
            "Buscando historial de verificados..." if modo == "historial"
            else f"Generando reporte de verificados ({etiqueta_periodo(periodo)})...",
        )
        parametros = dict(
            base=base,
            desde=desde,
            hasta=hasta,
            busqueda=busqueda,
            campo_busqueda=self.rep_campo.currentData() or "",
            usar_auditoria=self.rep_auditoria.isChecked(),
        )
        if modo == "historial":
            funcion = generar_historial_verificados
        else:
            funcion = generar_reporte_verificados
            parametros["periodo"] = periodo

        worker = self._start_tracked_worker("_worker_reportes", funcion, **parametros)
        worker.resultReady.connect(lambda resultado, b=base: self._on_reporte_cargado(resultado, b))
        worker.errorOccurred.connect(lambda msg: self._on_reporte_error(msg))
        worker.finished.connect(lambda w=worker: self._cleanup_worker(w))
        worker.start()

    def _on_reporte_cargado(self, reporte, base):
        if getattr(self, "_is_closing", False) or base != self._base_actual:
            return
        self.rep_actual = reporte
        if reporte.get("modo") == "historial":
            self._on_historial_cargado(reporte)
            return
        origenes = reporte.get("por_origen", {})
        texto = (
            f"Verificados: {reporte['total']} | Con fecha: {reporte['con_fecha']} | "
            f"Sin fecha: {reporte['sin_fecha']} | Sin egreso: {reporte.get('sin_egreso', 0)} | "
            f"Origen: auditoría {origenes.get('auditoría', 0)}, egreso {origenes.get('egreso', 0)}, "
            f"estado {origenes.get('estado', 0)}, registro {origenes.get('registro', 0)}"
        )
        if reporte.get("detalle_truncado"):
            texto += " | Detalle limitado a 10000 filas (el resumen incluye todas)"
        self.rep_resumen.setText(texto)

        lay = self.rep_contenedor.layout()
        if lay is None:
            lay = QVBoxLayout(self.rep_contenedor)
            lay.setSpacing(10)
            lay.setContentsMargins(0, 0, 0, 0)
        else:
            while lay.count():
                item = lay.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
                else:
                    sub = item.layout()
                    if sub is not None:
                        while sub.count():
                            sub_item = sub.takeAt(0)
                            sub_widget = sub_item.widget()
                            if sub_widget is not None:
                                sub_widget.deleteLater()

        titulo_res = QLabel(f"Resumen {etiqueta_periodo(reporte['periodo']).lower()} — {reporte['base']}")
        titulo_res.setStyleSheet(
            f"font-size: 13px; font-weight: bold; color: {_label_color_titulo()}; background: transparent;"
        )
        lay.addWidget(titulo_res)

        resumen = reporte["resumen"]
        if resumen:
            cabeceras = [
                etiqueta_periodo(reporte["periodo"]), "Verificados", "%",
                "Auditoría", "Egreso", "Estado", "Registro", "Sin fecha",
            ]
            tabla_res = QTableWidget(len(resumen), len(cabeceras))
            tabla_res.setHorizontalHeaderLabels(cabeceras)
            tabla_res.horizontalHeader().setStyleSheet(_header_stylesheet())
            tabla_res.verticalHeader().setVisible(False)
            tabla_res.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            tabla_res.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            tabla_res.setAlternatingRowColors(True)
            tabla_res.setStyleSheet(_table_stylesheet())
            for fila, item in enumerate(resumen):
                valores = [
                    item["periodo"], item["total"], f"{item['porcentaje']}%",
                    item["auditoría"], item["egreso"], item["estado"],
                    item["registro"], item["sin fecha"],
                ]
                for col, valor in enumerate(valores):
                    celda = QTableWidgetItem(str(valor))
                    if col in (1, 2):
                        celda.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    tabla_res.setItem(fila, col, celda)
            tabla_res.setColumnWidth(0, 150)
            for col in range(1, len(cabeceras)):
                tabla_res.setColumnWidth(col, 100)
            tabla_res.horizontalHeader().setStretchLastSection(True)
            tabla_res.setMinimumHeight(min(len(resumen) * 28 + 40, 320))
            tabla_res.setMaximumHeight(320)
            lay.addWidget(tabla_res)
        else:
            lay.addWidget(_sin_datos_label("Sin verificados para los filtros elegidos"))

        titulo_det = QLabel("Detalle de archivos verificados (primeras 300 filas; el Excel incluye todas)")
        titulo_det.setStyleSheet(
            f"font-size: 13px; font-weight: bold; color: {_label_color_titulo()}; background: transparent;"
        )
        lay.addWidget(titulo_det)

        detalle = reporte["detalle"][:300]
        if detalle:
            cabeceras = ["#", "Periodo", "Fecha movimiento", "Origen", "Estado", "Identificador", "ID"]
            tabla_det = QTableWidget(len(detalle), len(cabeceras))
            tabla_det.setHorizontalHeaderLabels(cabeceras)
            tabla_det.horizontalHeader().setStyleSheet(_header_stylesheet())
            tabla_det.verticalHeader().setVisible(False)
            tabla_det.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            tabla_det.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            tabla_det.setAlternatingRowColors(True)
            tabla_det.setStyleSheet(_table_stylesheet())
            for fila, item in enumerate(detalle):
                valores = [
                    fila + 1, item["periodo"], item["fecha"], item["origen"],
                    item["estado"], item["identificador"], item["id"],
                ]
                for col, valor in enumerate(valores):
                    tabla_det.setItem(fila, col, QTableWidgetItem(str(valor)))
            tabla_det.setColumnWidth(0, 45)
            tabla_det.setColumnWidth(1, 110)
            tabla_det.setColumnWidth(2, 130)
            tabla_det.setColumnWidth(3, 90)
            tabla_det.setColumnWidth(4, 190)
            tabla_det.horizontalHeader().setStretchLastSection(True)
            tabla_det.setMinimumHeight(min(len(detalle) * 28 + 40, 360))
            tabla_det.setMaximumHeight(360)
            lay.addWidget(tabla_det)
        else:
            lay.addWidget(_sin_datos_label("Sin detalle para mostrar"))
        lay.addStretch(1)

    def _on_historial_cargado(self, reporte):
        """Muestra los archivos encontrados y la línea de tiempo de movimientos."""
        coincidencias = reporte.get("coincidencias", [])
        eventos = reporte.get("eventos", [])
        texto = (
            f"Archivos verificados encontrados: {reporte['total']} | "
            f"Eventos de historial: {len(eventos)}"
        )
        if reporte.get("eventos_truncado"):
            texto += " | Resultado limitado a 500 archivos"
        self.rep_resumen.setText(texto)

        lay = self.rep_contenedor.layout()
        if lay is None:
            lay = QVBoxLayout(self.rep_contenedor)
            lay.setSpacing(10)
            lay.setContentsMargins(0, 0, 0, 0)
        else:
            while lay.count():
                item = lay.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
                else:
                    sub = item.layout()
                    if sub is not None:
                        while sub.count():
                            sub_item = sub.takeAt(0)
                            sub_widget = sub_item.widget()
                            if sub_widget is not None:
                                sub_widget.deleteLater()

        titulo = QLabel(f"Archivos verificados — {reporte['base']}")
        titulo.setStyleSheet(
            f"font-size: 13px; font-weight: bold; color: {_label_color_titulo()}; background: transparent;"
        )
        lay.addWidget(titulo)

        if coincidencias:
            cabeceras = ["#", "ID", "Identificador", "Estado", "Fecha movimiento", "Origen"]
            tabla = QTableWidget(len(coincidencias), len(cabeceras))
            tabla.setHorizontalHeaderLabels(cabeceras)
            tabla.horizontalHeader().setStyleSheet(_header_stylesheet())
            tabla.verticalHeader().setVisible(False)
            tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            tabla.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            tabla.setAlternatingRowColors(True)
            tabla.setStyleSheet(_table_stylesheet())
            for fila, item in enumerate(coincidencias):
                valores = [
                    fila + 1, item["id"], item["identificador"], item["estado"],
                    item["fecha"], item["origen"],
                ]
                for col, valor in enumerate(valores):
                    tabla.setItem(fila, col, QTableWidgetItem(str(valor)))
            for col, ancho in enumerate((45, 60, 180, 150, 140, 100)):
                tabla.setColumnWidth(col, ancho)
            tabla.horizontalHeader().setStretchLastSection(True)
            tabla.setMinimumHeight(min(len(coincidencias) * 28 + 40, 260))
            tabla.setMaximumHeight(260)
            lay.addWidget(tabla)
        else:
            lay.addWidget(_sin_datos_label("Sin archivos verificados para la búsqueda"))

        titulo_eventos = QLabel("Historial de movimientos (alta → egreso → fecha del estado → auditoría)")
        titulo_eventos.setStyleSheet(
            f"font-size: 13px; font-weight: bold; color: {_label_color_titulo()}; background: transparent;"
        )
        lay.addWidget(titulo_eventos)

        if eventos:
            cabeceras = [
                "#", "ID", "Identificador", "Fecha", "Origen", "Tipo de evento",
                "Estado anterior", "Estado nuevo", "Detalle",
            ]
            tabla_ev = QTableWidget(len(eventos), len(cabeceras))
            tabla_ev.setHorizontalHeaderLabels(cabeceras)
            tabla_ev.horizontalHeader().setStyleSheet(_header_stylesheet())
            tabla_ev.verticalHeader().setVisible(False)
            tabla_ev.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            tabla_ev.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            tabla_ev.setAlternatingRowColors(True)
            tabla_ev.setStyleSheet(_table_stylesheet())
            for fila, item in enumerate(eventos):
                valores = [
                    fila + 1, item["id"], item["identificador"],
                    item["fecha"].strftime("%d/%m/%Y") if item["fecha"] else "Sin fecha",
                    item["origen"], item["tipo"], item["estado_anterior"],
                    item["estado_nuevo"], item["detalle"],
                ]
                for col, valor in enumerate(valores):
                    tabla_ev.setItem(fila, col, QTableWidgetItem(str(valor)))
            for col, ancho in enumerate((45, 60, 150, 110, 95, 170, 130, 130, 200)):
                tabla_ev.setColumnWidth(col, ancho)
            tabla_ev.horizontalHeader().setStretchLastSection(True)
            tabla_ev.setMinimumHeight(min(len(eventos) * 28 + 40, 360))
            tabla_ev.setMaximumHeight(360)
            lay.addWidget(tabla_ev)
        else:
            lay.addWidget(_sin_datos_label("Sin eventos de movimiento para los filtros elegidos"))
        lay.addStretch(1)

    def _on_reporte_error(self, msg):
        self.rep_resumen.setText(f"Error al generar reporte: {msg}")
        try:
            self._mostrar_carga_contenedor(self.rep_contenedor, f"Error: {msg}")
        except Exception:
            pass

    def _exportar_reporte(self):
        if not getattr(self, "rep_actual", None):
            QMessageBox.information(
                self, "Sin reporte", "Genere el reporte antes de exportarlo a Excel."
            )
            return
        base = self.rep_actual["base"]
        if self.rep_actual.get("modo") == "historial":
            seguro = "".join(
                c if c.isalnum() or c in ("-", "_") else "_"
                for c in self.rep_actual["busqueda"]
            )[:40]
            sufijo = f"historial_{seguro or 'archivo'}"
        else:
            sufijo = self.rep_actual["periodo"]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        nombre = f"verificados_{base}_{sufijo}_{timestamp}.xlsx"
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Exportar reporte de verificados", nombre, "Archivos Excel (*.xlsx)"
        )
        if not ruta:
            return
        if not ruta.lower().endswith(".xlsx"):
            ruta += ".xlsx"
        try:
            exportar_reporte_xlsx(ruta, self.rep_actual)
        except Exception as e:
            QMessageBox.critical(self, "Error al exportar", f"No se pudo exportar:\n{e}")
            return
        QMessageBox.information(
            self, "Exportación exitosa", f"Reporte exportado a:\n{os.path.basename(ruta)}"
        )

    def keyPressEvent(self, event):
        # No cerrar el diálogo con Enter/Return en ningún widget
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            event.ignore()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event):
        self._is_closing = True
        workers = [
            self._worker_base, self._worker_caja, self._worker_estado,
            self._worker_campo, self._worker_valores,
            getattr(self, "_worker_reportes", None),
        ]
        for w in workers + list(self._all_workers):
            if w is None:
                continue
            try:
                is_running = w.isRunning()
            except RuntimeError:
                continue
            # Desconectar todo para que no intente actualizar UI ya destruida
            try:
                w.resultReady.disconnect()
            except Exception:
                pass
            try:
                w.errorOccurred.disconnect()
            except Exception:
                pass
            try:
                w.finished.disconnect()
            except Exception:
                pass
        super().closeEvent(event)

    def _retain_worker(self, worker):
        """Guarda worker viejo para evitar QThread destroyed while running."""
        if worker is not None and worker.isRunning():
            self._all_workers.append(worker)
            try:
                worker.resultReady.disconnect()
            except Exception:
                pass
            try:
                worker.errorOccurred.disconnect()
            except Exception:
                pass
            try:
                worker.finished.disconnect()
            except Exception:
                pass
            worker.finished.connect(lambda w=worker: self._cleanup_worker(w))

    def _cleanup_worker(self, worker):
        try:
            if worker in self._all_workers:
                self._all_workers.remove(worker)
            worker.deleteLater()
        except Exception:
            pass

    def _start_tracked_worker(self, attr_name, func, *args, **kwargs):
        old = getattr(self, attr_name, None)
        if old is not None:
            try:
                is_running = old.isRunning()
            except RuntimeError:
                # Ya fue borrado (deleteLater), ignorar
                is_running = False
                try:
                    setattr(self, attr_name, None)
                except Exception:
                    pass
                old = None
            if old is not None and is_running:
                self._all_workers.append(old)
                try:
                    old.resultReady.disconnect()
                except Exception:
                    pass
                try:
                    old.errorOccurred.disconnect()
                except Exception:
                    pass
                try:
                    old.finished.disconnect()
                except Exception:
                    pass
                old.finished.connect(lambda w=old: self._cleanup_worker(w))
        new_worker = _Worker(func, *args, **kwargs)
        setattr(self, attr_name, new_worker)
        return new_worker

    # ─── Helpers progreso ───
    def _mostrar_carga(self, texto="Cargando..."):
        self.lbl_cargando.setText(texto)
        self.lbl_cargando.setVisible(True)
        self.progress.setVisible(True)
        self.combo_bases.setEnabled(False)
        self.tabs.setEnabled(False)
        QApplication.processEvents()

    def _ocultar_carga(self):
        self.lbl_cargando.setVisible(False)
        self.progress.setVisible(False)
        self.combo_bases.setEnabled(True)
        self.tabs.setEnabled(True)

    def _mostrar_carga_contenedor(self, contenedor, texto="Cargando..."):
        """Muestra indicador dentro del contenedor scrolleable."""
        lay = contenedor.layout()
        if lay is None:
            lay = QVBoxLayout(contenedor)
            lay.setSpacing(10)
            lay.setContentsMargins(0, 0, 0, 0)
        else:
            while lay.count():
                item = lay.takeAt(0)
                w = item.widget()
                if w is not None:
                    w.deleteLater()
                else:
                    sub = item.layout()
                    if sub is not None:
                        while sub.count():
                            si = sub.takeAt(0)
                            sw = si.widget()
                            if sw:
                                sw.deleteLater()
        lbl = QLabel(texto)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet(f"color: {"#2979b9" if _es_claro() else "#3daee9"}; font-style: italic; font-size: 13px; padding: 20px; background: transparent;")
        lay.addWidget(lbl)
        prog = QProgressBar()
        prog.setRange(0, 0)
        prog.setTextVisible(False)
        prog.setFixedHeight(6)
        prog.setStyleSheet(_progress_style())
        lay.addWidget(prog)
        QApplication.processEvents()
        return lay

    def _limpiar_tabs(self):
        fijas = (
            getattr(self, "_tab_auditoria", None),
            getattr(self, "_tab_verificados", None),
        )
        while self.tabs.count():
            widget = self.tabs.widget(0)
            self.tabs.removeTab(0)
            # Las pestañas de reportes se conservan y se vuelven a agregar al cargar la base.
            if widget not in fijas:
                widget.deleteLater()

    def _restaurar_tabs_fijas(self, base):
        """Reagrega las pestañas de reportes tras limpiar las pestañas dinámicas."""
        for widget, titulo in (
            (getattr(self, "_tab_auditoria", None), "Auditoría de movimientos"),
            (getattr(self, "_tab_verificados", None), "Reportes de verificados"),
        ):
            if widget is not None and self.tabs.indexOf(widget) == -1:
                self.tabs.addTab(widget, titulo)
        self._cargar_campos_busqueda(base)

    def _actualizar(self):
        base = self.combo_bases.currentText()
        if not base:
            return

        self._limpiar_tabs()
        self._base_actual = base
        self._mostrar_carga(f"Cargando {base}...")

        worker = self._start_tracked_worker("_worker_base", resumen_base, base)
        worker.resultReady.connect(self._on_base_cargada)
        worker.errorOccurred.connect(lambda e, b=base: self._on_base_error(e, b))
        worker.finished.connect(self._ocultar_carga)
        worker.finished.connect(lambda w=worker: self._cleanup_worker(w))
        worker.start()

    def _on_base_finished(self):
        self._ocultar_carga()

    def _on_base_cargada(self, info):
        if getattr(self, "_is_closing", False):
            return
        # Verificar que la base sigue siendo la actual (evita race)
        base = info.get("base") if isinstance(info, dict) else self._base_actual
        if base != self._base_actual:
            # Si es pendiente, ya se manejará en finished
            return
        if not info:
            return
        # Crear pestañas
        if info.get("tiene_caja"):
            caja_tab = self._crear_tab_caja_especifica(base, info)
            if caja_tab:
                self.tabs.addTab(caja_tab, "Caja")

        if info.get("tiene_estado"):
            estado_tab = self._crear_tab_estado_especifica(base, info)
            if estado_tab:
                self.tabs.addTab(estado_tab, "Estado")

        campo_tab = self._crear_tab_campo_dinamico(base, info)
        if campo_tab:
            self.tabs.addTab(campo_tab, "Campo")

        self._restaurar_tabs_fijas(base)

    def _on_base_error(self, msg, base):
        self._ocultar_carga()
        # Si hay pendiente, intentar igual
        if self._pending_base is not None:
            self._on_base_finished()
            return
        lbl = QLabel(f"Error cargando {base}: {msg}")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet(f"color: {'#b71c1c' if _es_claro() else '#e53935'}; padding: 20px; background: transparent;")
        self.tabs.addTab(lbl, "Error")
        self._restaurar_tabs_fijas(base)

    def _crear_tab_caja_especifica(self, base, info):
        if not info.get("tiene_caja"):
            return None

        datos_cajas = info.get("cajas", [])
        if not datos_cajas:
            return None

        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setSpacing(10)
        lay.setContentsMargins(10, 10, 10, 10)

        # Selector de caja (fijo arriba, no scrolleable)
        fila_sel = QHBoxLayout()
        lbl_caja = QLabel("Seleccionar caja:")
        lbl_caja.setStyleSheet(f"color: {_label_color_titulo()}; font-weight: bold; font-size: 13px; background: transparent;")
        fila_sel.addWidget(lbl_caja)

        self.combo_cajas = QComboBox()
        self.combo_cajas.setMinimumWidth(250)
        self.combo_cajas.setStyleSheet(_combobox_style())
        # Contenedor debe existir antes de conectar la señal
        self.contenedor_caja = QWidget()
        self.combo_cajas.blockSignals(True)
        self.combo_cajas.addItems([c[0] for c in datos_cajas])
        self.combo_cajas.blockSignals(False)
        self.combo_cajas.currentIndexChanged.connect(lambda _idx, b=base: self._actualizar_caja(b))
        fila_sel.addWidget(self.combo_cajas)
        fila_sel.addStretch(1)
        lay.addLayout(fila_sel)

        # Scroll tipo página web — todo el contenido scrollea con rueda
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        if _es_claro():
            scroll.setStyleSheet(
                "QScrollArea { background: transparent; border: none; }"
                "QScrollBar:vertical { background: #e8e8e2; width: 10px; }"
                "QScrollBar::handle:vertical { background: #c8c8c2; border-radius: 5px; }"
                "QScrollBar::handle:vertical:hover { background: #a0a09a; }"
                "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
            )
        else:
            scroll.setStyleSheet(
                "QScrollArea { background: transparent; border: none; }"
                "QScrollBar:vertical { background: #1a1a1a; width: 10px; }"
                "QScrollBar::handle:vertical { background: #3a3a3a; border-radius: 5px; }"
                "QScrollBar::handle:vertical:hover { background: #505050; }"
                "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
            )
        scroll.setWidget(self.contenedor_caja)
        lay.addWidget(scroll)

        # Mostrar primera caja por defecto
        self._actualizar_caja(base)

        return tab

    def _actualizar_caja(self, base):
        caja = self.combo_cajas.currentText()
        if not caja:
            return

        self._mostrar_carga_contenedor(self.contenedor_caja, f"Cargando caja {caja}...")
        self.combo_cajas.setEnabled(False)

        worker = self._start_tracked_worker("_worker_caja", stats_caja, base, caja)
        worker.resultReady.connect(lambda info, b=base, c=caja: self._on_caja_cargada(info, b, c))
        worker.errorOccurred.connect(lambda e: self._on_caja_error(e))
        worker.finished.connect(lambda: self.combo_cajas.setEnabled(True))
        worker.finished.connect(lambda w=worker: self._cleanup_worker(w))
        worker.start()

    def _on_caja_cargada(self, info, base, caja):
        if getattr(self, "_is_closing", False):
            return
        if not info:
            self._mostrar_carga_contenedor(self.contenedor_caja, "Sin datos")
            return
        # Verificar que la caja sigue seleccionada
        try:
            if self.combo_cajas.currentText() != caja or self._base_actual != base:
                return
        except RuntimeError:
            return

        lay = self.contenedor_caja.layout()
        if lay is None:
            lay = QVBoxLayout(self.contenedor_caja)
            lay.setSpacing(10)
            lay.setContentsMargins(0, 0, 0, 0)
        else:
            while lay.count():
                item = lay.takeAt(0)
                w = item.widget()
                if w is not None:
                    w.deleteLater()
                else:
                    sub = item.layout()
                    if sub is not None:
                        while sub.count():
                            sub_item = sub.takeAt(0)
                            sw = sub_item.widget()
                            if sw is not None:
                                sw.deleteLater()

        # Tarjeta resumen
        card = _crear_card_caja(info)
        if card:
            lay.addWidget(card)

        # Gráfico de estados para esa caja
        if info["estados"]:
            pie = _crear_pie(info["estados"], f"Estados de {caja}\n(porcentaje)")
            if pie:
                lay.addWidget(pie)

        # Gráfico de distribución temporal anual
        if info["distribucion_anual"]:
            chart = _crear_barras_anuales(
                info["distribucion_anual"],
                f"Distribución anual ({info['campo_temporal']}) — {caja}",
                "#3daee9",
            )
            if chart:
                lay.addWidget(chart)

        # Métricas temporales
        if info["stats_temporal"] and info["stats_temporal"].get("con_fecha", 0) > 0:
            card_temp = _crear_card_temporal_caja(info["stats_temporal"], info["campo_temporal"], caja)
            if card_temp:
                lay.addWidget(card_temp)

        lay.addStretch(1)

    def _on_caja_error(self, msg):
        try:
            self._mostrar_carga_contenedor(self.contenedor_caja, f"Error: {msg}")
        except Exception:
            pass
        try:
            self.combo_cajas.setEnabled(True)
        except Exception:
            pass

    def _crear_tab_estado_especifica(self, base, info):
        if not info.get("tiene_estado"):
            return None

        datos_estados = info.get("estados", [])
        if not datos_estados:
            return None

        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setSpacing(10)
        lay.setContentsMargins(10, 10, 10, 10)

        fila_sel = QHBoxLayout()
        lbl_estado = QLabel("Seleccionar estado:")
        lbl_estado.setStyleSheet(f"color: {_label_color_titulo()}; font-weight: bold; font-size: 13px; background: transparent;")
        fila_sel.addWidget(lbl_estado)

        self.combo_estados = QComboBox()
        self.combo_estados.setMinimumWidth(250)
        self.combo_estados.setStyleSheet(_combobox_style())
        self.contenedor_estado = QWidget()
        self.combo_estados.blockSignals(True)
        self.combo_estados.addItems([c[0] for c in datos_estados])
        self.combo_estados.blockSignals(False)
        self.combo_estados.currentIndexChanged.connect(lambda _idx, b=base: self._actualizar_estado(b))
        fila_sel.addWidget(self.combo_estados)
        fila_sel.addStretch(1)
        lay.addLayout(fila_sel)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        if _es_claro():
            scroll.setStyleSheet(
                "QScrollArea { background: transparent; border: none; }"
                "QScrollBar:vertical { background: #e8e8e2; width: 10px; }"
                "QScrollBar::handle:vertical { background: #c8c8c2; border-radius: 5px; }"
                "QScrollBar::handle:vertical:hover { background: #a0a09a; }"
                "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
            )
        else:
            scroll.setStyleSheet(
                "QScrollArea { background: transparent; border: none; }"
                "QScrollBar:vertical { background: #1a1a1a; width: 10px; }"
                "QScrollBar::handle:vertical { background: #3a3a3a; border-radius: 5px; }"
                "QScrollBar::handle:vertical:hover { background: #505050; }"
                "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
            )
        scroll.setWidget(self.contenedor_estado)
        lay.addWidget(scroll)
        self._actualizar_estado(base)

        return tab

    def _actualizar_estado(self, base):
        estado = self.combo_estados.currentText()
        if not estado:
            return

        self._mostrar_carga_contenedor(self.contenedor_estado, f"Cargando estado {estado}...")
        self.combo_estados.setEnabled(False)

        worker = self._start_tracked_worker("_worker_estado", stats_estado, base, estado)
        worker.resultReady.connect(lambda info, b=base, e=estado: self._on_estado_cargado(info, b, e))
        worker.errorOccurred.connect(lambda msg: self._on_estado_error(msg))
        worker.finished.connect(lambda: self.combo_estados.setEnabled(True))
        worker.finished.connect(lambda w=worker: self._cleanup_worker(w))
        worker.start()

    def _on_estado_cargado(self, info, base, estado):
        if getattr(self, "_is_closing", False):
            return
        if not info:
            self._mostrar_carga_contenedor(self.contenedor_estado, "Sin datos")
            return
        try:
            if self.combo_estados.currentText() != estado or self._base_actual != base:
                return
        except RuntimeError:
            return

        lay = self.contenedor_estado.layout()
        if lay is None:
            lay = QVBoxLayout(self.contenedor_estado)
            lay.setSpacing(10)
            lay.setContentsMargins(0, 0, 0, 0)
        else:
            while lay.count():
                item = lay.takeAt(0)
                w = item.widget()
                if w is not None:
                    w.deleteLater()
                else:
                    sub = item.layout()
                    if sub is not None:
                        while sub.count():
                            sub_item = sub.takeAt(0)
                            sw = sub_item.widget()
                            if sw is not None:
                                sw.deleteLater()

        card = _crear_card_estado(info)
        if card:
            lay.addWidget(card)

        if info["cajas"]:
            datos_cajas = info["cajas"][:15]
            pie = _crear_pie(datos_cajas, f"Cajas de {estado}\n(porcentaje)")
            if pie:
                lay.addWidget(pie)

        if info["distribucion_anual"]:
            chart = _crear_barras_anuales(
                info["distribucion_anual"],
                f"Distribución anual ({info['campo_temporal']}) — {estado}",
                "#e53935",
            )
            if chart:
                lay.addWidget(chart)

        if info["stats_temporal"] and info["stats_temporal"].get("con_fecha", 0) > 0:
            card_temp = _crear_card_temporal_estado(info["stats_temporal"], info["campo_temporal"], estado)
            if card_temp:
                lay.addWidget(card_temp)

        lay.addStretch(1)

    def _on_estado_error(self, msg):
        try:
            self._mostrar_carga_contenedor(self.contenedor_estado, f"Error: {msg}")
        except Exception:
            pass
        try:
            self.combo_estados.setEnabled(True)
        except Exception:
            pass

    def _crear_tab_campo_dinamico(self, base, info):
        cols = columnas_dinamicas(base)
        if not cols:
            return None

        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setSpacing(10)
        lay.setContentsMargins(10, 10, 10, 10)

        # Fila selector de campo
        fila_campo = QHBoxLayout()
        lbl_campo = QLabel("Campo:")
        lbl_campo.setStyleSheet(f"color: {_label_color_titulo()}; font-weight: bold; font-size: 13px; background: transparent;")
        fila_campo.addWidget(lbl_campo)

        self.combo_campos = QComboBox()
        self.combo_campos.setMinimumWidth(200)
        self.combo_campos.setStyleSheet(_combobox_style())
        # Priorizar n_lote si existe (caso IPS), luego otros campos útiles
        if "n_lote" in cols:
            # Reordenar para que n_lote aparezca primero
            cols_ord = ["n_lote"] + [c for c in cols if c != "n_lote"]
        else:
            cols_ord = cols
        self.combo_campos.addItems(cols_ord)
        fila_campo.addWidget(self.combo_campos)

        lbl_valor = QLabel("Valor:")
        lbl_valor.setStyleSheet(f"color: {_label_color_titulo()}; font-weight: bold; font-size: 13px; background: transparent;")
        fila_campo.addWidget(lbl_valor)

        self.combo_valores = QComboBox()
        self.combo_valores.setMinimumWidth(250)
        self.combo_valores.setEditable(True)
        self.combo_valores.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.combo_valores.setStyleSheet(_combobox_style())
        fila_campo.addWidget(self.combo_valores)

        self.btn_campo_consultar = QPushButton("Ver")
        self.btn_campo_consultar.setStyleSheet(_pushbutton_style())
        self.btn_campo_consultar.setCursor(Qt.CursorShape.PointingHandCursor)
        fila_campo.addWidget(self.btn_campo_consultar)

        fila_campo.addStretch(1)
        lay.addLayout(fila_campo)

        self.contenedor_campo = QWidget()

        # Scroll tipo página web
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        if _es_claro():
            scroll.setStyleSheet(
                "QScrollArea { background: transparent; border: none; }"
                "QScrollBar:vertical { background: #e8e8e2; width: 10px; }"
                "QScrollBar::handle:vertical { background: #c8c8c2; border-radius: 5px; }"
                "QScrollBar::handle:vertical:hover { background: #a0a09a; }"
                "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
            )
        else:
            scroll.setStyleSheet(
                "QScrollArea { background: transparent; border: none; }"
                "QScrollBar:vertical { background: #1a1a1a; width: 10px; }"
                "QScrollBar::handle:vertical { background: #3a3a3a; border-radius: 5px; }"
                "QScrollBar::handle:vertical:hover { background: #505050; }"
                "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
            )
        scroll.setWidget(self.contenedor_campo)
        lay.addWidget(scroll)

        # Conexiones
        self.combo_campos.currentTextChanged.connect(lambda campo: self._cargar_valores_campo(base))
        self.combo_valores.currentIndexChanged.connect(lambda _idx: self._actualizar_campo(base))
        self.combo_valores.activated.connect(lambda _idx: self._actualizar_campo(base))
        self.btn_campo_consultar.clicked.connect(lambda: self._actualizar_campo(base))
        # Enter en el lineEdit del combo editable
        self.combo_valores.lineEdit().returnPressed.connect(lambda: self._actualizar_campo(base))

        # Carga inicial
        self._cargar_valores_campo(base)

        return tab

    def _cargar_valores_campo(self, base):
        campo = self.combo_campos.currentText()
        if not campo:
            return

        self.combo_campos.setEnabled(False)
        self.combo_valores.setEnabled(False)
        self.btn_campo_consultar.setEnabled(False)
        self._mostrar_carga_contenedor(self.contenedor_campo, f"Cargando valores de {campo}...")

        worker = self._start_tracked_worker("_worker_valores", lista_valores, base, campo, 500)
        worker.resultReady.connect(lambda valores, b=base, c=campo: self._on_valores_cargados(valores, b, c))
        worker.errorOccurred.connect(lambda e: self._on_valores_error(e))
        worker.finished.connect(lambda: (self.combo_campos.setEnabled(True), self.combo_valores.setEnabled(True), self.btn_campo_consultar.setEnabled(True)))
        worker.finished.connect(lambda w=worker: self._cleanup_worker(w))
        worker.start()

    def _on_valores_cargados(self, valores, base, campo):
        if getattr(self, "_is_closing", False):
            return
        try:
            if self.combo_campos.currentText() != campo or self._base_actual != base:
                return
        except RuntimeError:
            return
        self.combo_valores.blockSignals(True)
        self.combo_valores.clear()
        self.combo_valores.addItems([v[0] for v in valores])
        completer = self.combo_valores.completer()
        if completer:
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.combo_valores.blockSignals(False)
        if valores:
            self.combo_valores.setCurrentIndex(0)
            self._actualizar_campo(base)
        else:
            lay = self.contenedor_campo.layout()
            if lay is not None:
                while lay.count():
                    item = lay.takeAt(0)
                    w = item.widget()
                    if w:
                        w.deleteLater()
                    else:
                        sub = item.layout()
                        if sub:
                            while sub.count():
                                si = sub.takeAt(0)
                                sw = si.widget()
                                if sw:
                                    sw.deleteLater()
            lbl = _sin_datos_label(f"Sin valores para {campo}")
            lay.addWidget(lbl)

    def _on_valores_error(self, msg):
        try:
            self._mostrar_carga_contenedor(self.contenedor_campo, f"Error cargando valores: {msg}")
        except Exception:
            pass
        try:
            self.combo_campos.setEnabled(True)
            self.combo_valores.setEnabled(True)
            self.btn_campo_consultar.setEnabled(True)
        except Exception:
            pass

    def _actualizar_campo(self, base):
        campo = self.combo_campos.currentText()
        valor = self.combo_valores.currentText()
        if not campo or valor is None or valor == "":
            return

        self._mostrar_carga_contenedor(self.contenedor_campo, f"Cargando {campo}={valor}...")
        self.combo_campos.setEnabled(False)
        self.combo_valores.setEnabled(False)
        self.btn_campo_consultar.setEnabled(False)

        worker = self._start_tracked_worker("_worker_campo", datos_campo_completos, base, campo, valor, 500)
        worker.resultReady.connect(lambda res, b=base, c=campo, v=valor: self._on_campo_cargado(res, b, c, v))
        worker.errorOccurred.connect(lambda e: self._on_campo_error(e))
        worker.finished.connect(lambda: (self.combo_campos.setEnabled(True), self.combo_valores.setEnabled(True), self.btn_campo_consultar.setEnabled(True)))
        worker.finished.connect(lambda w=worker: self._cleanup_worker(w))
        worker.start()

    def _on_campo_cargado(self, res, base, campo, valor):
        if getattr(self, "_is_closing", False):
            return
        try:
            if self.combo_campos.currentText() != campo or self.combo_valores.currentText() != valor or self._base_actual != base:
                return
        except RuntimeError:
            return

        info = res.get("info") if isinstance(res, dict) else None
        combinada = res.get("combinada", []) if isinstance(res, dict) else []

        lay = self.contenedor_campo.layout()
        if lay is None:
            lay = QVBoxLayout(self.contenedor_campo)
            lay.setSpacing(10)
            lay.setContentsMargins(0, 0, 0, 0)
        else:
            while lay.count():
                item = lay.takeAt(0)
                w = item.widget()
                if w is not None:
                    w.deleteLater()
                else:
                    sub = item.layout()
                    if sub is not None:
                        while sub.count():
                            sub_item = sub.takeAt(0)
                            sw = sub_item.widget()
                            if sw is not None:
                                sw.deleteLater()

        if not info or info.get("total_valor", 0) == 0:
            lbl = _sin_datos_label(f"{campo} = {valor}")
            lay.addWidget(lbl)
            lay.addStretch(1)
            return

        card = _crear_card_campo(info)
        if card:
            lay.addWidget(card)

        if info.get("estados"):
            datos_est = info["estados"][:12]
            pie = _crear_pie(datos_est, f"Estados de {campo}={valor}\n(porcentaje)")
            if pie:
                lay.addWidget(pie)

        if info.get("cajas"):
            datos_cajas = info["cajas"][:15]
            pie2 = _crear_pie(datos_cajas, f"Cajas de {campo}={valor}\n(porcentaje)")
            if pie2:
                lay.addWidget(pie2)

        if info.get("distribucion_anual"):
            chart_bar = _crear_barras_anuales(
                info["distribucion_anual"],
                f"Distribución anual (barras) — {campo}={valor}",
                "#fb8c00",
            )
            if chart_bar:
                chart_bar.setMinimumHeight(520)
                chart_bar.setMaximumHeight(560)
                lay.addWidget(chart_bar)

            total_anual = sum(v for _, v in info["distribucion_anual"])
            if total_anual:
                datos_torta = [
                    (anio, cant, round(cant * 100 / total_anual, 1))
                    for anio, cant in info["distribucion_anual"]
                ]
                pie_anual = _crear_pie(datos_torta, f"Distribución anual (torta) — {campo}={valor}")
                if pie_anual:
                    pie_anual.setMinimumHeight(520)
                    pie_anual.setMaximumHeight(560)
                    lay.addWidget(pie_anual)

        # Tabla combinada registro (entrada) + egreso + estado, ordenada ascendente
        if combinada:
            tabla_comb = _crear_tabla_combinada(
                combinada, f"Entrada → Egreso (ordenado asc. por entrada) — {campo}={valor}"
            )
            lay.addWidget(tabla_comb)
        else:
            lay.addWidget(_sin_datos_label(f"Sin registro/egreso para {campo}={valor}"))

        lay.addStretch(1)

    def _on_campo_error(self, msg):
        try:
            self._mostrar_carga_contenedor(self.contenedor_campo, f"Error: {msg}")
        except Exception:
            pass
        try:
            self.combo_campos.setEnabled(True)
            self.combo_valores.setEnabled(True)
            self.btn_campo_consultar.setEnabled(True)
        except Exception:
            pass
