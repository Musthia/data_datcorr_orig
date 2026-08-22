# controller/dialogo_estadisticas.py
"""
Diálogo de estadísticas de bases de datos con gráficos QtCharts.

Muestra promedios, porcentajes y distribución anual para evitar
superposición de datos. Cada base tiene sus propias pestañas
según sus columnas disponibles.
"""

from PySide6.QtCore import QMargins, Qt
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
    QComboBox,
    QDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ui.styles import style_pushbutton_dark, style_combobox_dark
from controller.estadisticas import (
    distribucion_egreso_anual,
    distribucion_fecha_anual,
    distribucion_ingreso_anual,
    distribucion_registro_anual,
    distribucion_ultimo_movimiento_anual,
    lista_bases,
    resumen_base,
)

COLORES = [
    "#3daee9", "#e53935", "#43a047", "#fb8c00",
    "#8e24aa", "#00acc1", "#fdd835", "#5c6bc0",
    "#26a69a", "#d81b60", "#6d4c41", "#78909c",
    "#ab47bc", "#ef5350", "#29b6f6", "#9ccc65",
]


def _colores_pie(n):
    return [COLORES[i % len(COLORES)] for i in range(n)]


def _estilo_chart(chart):
    chart.setBackgroundBrush(QBrush(QColor("#1a1a1a")))
    chart.legend().setLabelBrush(QBrush(QColor("#f0f0f0")))
    chart.legend().setFont(QFont("Segoe UI", 9))
    title_font = QFont("Segoe UI", 11, QFont.Weight.Bold)
    chart.setTitleFont(title_font)
    chart.setTitleBrush(QBrush(QColor("#ffffff")))
    chart.setMargins(QMargins(8, 8, 8, 8))


def _sin_datos_label(titulo):
    lbl = QLabel(f"Sin datos: {titulo}")
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setStyleSheet("color: #999999; font-style: italic; font-size: 13px;")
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
        slice_.setLabelColor(QColor("#ffffff"))

    chart.addSeries(serie)
    _estilo_chart(chart)

    view = QChartView(chart)
    view.setRenderHint(QPainter.RenderHint.Antialiasing)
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
    eje_x.setLabelsColor(QColor("#cccccc"))
    eje_x.setTitleText("Año")
    chart.addAxis(eje_x, Qt.AlignmentFlag.AlignBottom)
    serie.attachAxis(eje_x)

    eje_y = QValueAxis()
    max_val = max(valores) if valores else 10
    eje_y.setRange(0, max_val * 1.2)
    eje_y.setLabelsColor(QColor("#cccccc"))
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
    eje_x.setLabelsColor(QColor("#cccccc"))
    eje_x.setLabelsFont(QFont("Segoe UI", 7))
    chart.addAxis(eje_x, Qt.AlignmentFlag.AlignBottom)
    serie.attachAxis(eje_x)

    eje_y = QValueAxis()
    max_val = max(valores) if valores else 10
    eje_y.setRange(0, max_val * 1.2)
    eje_y.setLabelsColor(QColor("#cccccc"))
    chart.addAxis(eje_y, Qt.AlignmentFlag.AlignLeft)
    serie.attachAxis(eje_y)

    _estilo_chart(chart)

    view = QChartView(chart)
    view.setRenderHint(QPainter.RenderHint.Antialiasing)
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
    lbl.setStyleSheet(
        "font-size: 13px; font-weight: bold; color: #ffffff; padding: 6px;"
    )
    lay.addWidget(lbl)

    tabla = QTableWidget(len(datos), 3)
    tabla.setHorizontalHeaderLabels(["Caja", "Registros", "Porcentaje"])
    tabla.horizontalHeader().setStyleSheet(
        "QHeaderView::section { background-color: #2a2a2a; color: #ffffff;"
        " padding: 6px; border: 1px solid #333333; font-weight: bold; }"
    )
    tabla.verticalHeader().setVisible(False)
    tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    tabla.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    tabla.setAlternatingRowColors(True)
    tabla.setStyleSheet(
        "QTableWidget { background-color: #0d0d0d; color: #f0f0f0;"
        " gridline-color: #333333; border: 1px solid #333333; }"
        "QTableWidget::item { padding: 4px; }"
        "QTableWidget::item:alternate { background-color: #141414; }"
        "QTableWidget::item:selected { background-color: #1f3a4d; }"
    )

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
        lbl.setStyleSheet("color: #cccccc;")
        val = QLabel(str(val_text))
        val.setFont(font_value)
        val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        val.setStyleSheet("color: #ffffff;")
        grid.addWidget(lbl, i, 0)
        grid.addWidget(val, i, 1)

    return group


class DialogoEstadisticas(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Estadísticas de Bases de Datos")
        self.setMinimumSize(900, 650)
        self.resize(1050, 750)
        self.setStyleSheet(
            "QDialog { background-color: #000000; color: #f0f0f0; }"
        )

        layout = QVBoxLayout(self)

        # ─── Selector de base ───
        fila_sel = QHBoxLayout()
        lbl = QLabel("Base de datos:")
        lbl.setStyleSheet("color: #f0f0f0; font-weight: bold;")
        fila_sel.addWidget(lbl)

        self.combo_bases = QComboBox()
        self.combo_bases.setMinimumWidth(200)
        self.combo_bases.setStyleSheet(style_combobox_dark())
        self.combo_bases.currentIndexChanged.connect(self._actualizar)
        fila_sel.addWidget(self.combo_bases)

        fila_sel.addStretch(1)

        self.btn_cerrar = QPushButton("Cerrar")
        self.btn_cerrar.setStyleSheet(style_pushbutton_dark())
        self.btn_cerrar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cerrar.clicked.connect(self.accept)
        fila_sel.addWidget(self.btn_cerrar)

        layout.addLayout(fila_sel)

        # ─── Tabs ───
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet(
            "QTabWidget::pane { border: 1px solid #333333; }"
            "QTabBar::tab { background: #1a1a1a; color: #cccccc;"
            " padding: 8px 16px; font-weight: bold; }"
            "QTabBar::tab:selected { background: #2a2a2a; color: #ffffff; }"
        )
        layout.addWidget(self.tabs)

        bases = lista_bases()
        if bases:
            self.combo_bases.addItems(bases)

    def _limpiar_tabs(self):
        while self.tabs.count():
            widget = self.tabs.widget(0)
            self.tabs.removeTab(0)
            widget.deleteLater()

    def _actualizar(self):
        self._limpiar_tabs()

        base = self.combo_bases.currentText()
        if not base:
            return

        info = resumen_base(base)

        # ── Tab 1: Resumen con promedios ──
        self._agregar_tab_resumen(base, info)

        # ── Tab 2: Estados (pie con porcentajes) ──
        if info["tiene_estado"]:
            datos = info.get("estados", [])
            if datos:
                chart = _crear_pie(
                    datos, f"Estados — {base}\n(porcentaje del total)"
                )
                if chart:
                    self.tabs.addTab(chart, "Estados")

        # ── Tab 3: Cajas (tabla) ──
        if info["tiene_caja"]:
            datos = info.get("cajas", [])
            if datos:
                tabla = _crear_tabla(
                    datos, f"Cajas — {base}"
                )
                if tabla:
                    self.tabs.addTab(tabla, "Cajas")

        # ── Tabs de fechas: barras anuales + métricas ──
        fecha_tabs = [
            ("ingreso", "Ingresos", distribucion_ingreso_anual, "#3daee9"),
            ("egreso", "Egresos", distribucion_egreso_anual, "#e53935"),
            ("registro", "Registros", distribucion_registro_anual, "#43a047"),
            ("fecha", "Fecha", distribucion_fecha_anual, "#8e24aa"),
            ("ultimo_movimiento", "Últ. Movimiento", distribucion_ultimo_movimiento_anual, "#fb8c00"),
        ]

        for campo, label, func, color in fecha_tabs:
            if not info.get(f"tiene_{campo}"):
                continue

            stats = info.get(f"stats_{campo}", {})
            datos_anuales = func(base)

            if not datos_anuales and not stats:
                continue

            tab = QWidget()
            lay = QVBoxLayout(tab)
            lay.setSpacing(10)

            # Métricas promedio
            card = _crear_stats_card(stats, campo)
            if card:
                lay.addWidget(card)

            # Gráfico de barras por año
            chart = _crear_barras_anuales(
                datos_anuales,
                f"{label} por Año — {base}",
                color,
            )
            if chart:
                lay.addWidget(chart)

            self.tabs.addTab(tab, label)

    def _agregar_tab_resumen(self, base, info):
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setSpacing(12)

        # Título
        titulo = QLabel(f"Resumen de {base}")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        titulo.setStyleSheet(
            "font-size: 18px; font-weight: bold; color: #3daee9;"
        )
        lay.addWidget(titulo)

        # Total
        total = info["total_registros"]
        total_lbl = QLabel(f"Total de registros: {total}")
        total_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        total_lbl.setStyleSheet("font-size: 14px; color: #ffffff;")
        lay.addWidget(total_lbl)

        # Columnas disponibles
        cols = info["columnas"]
        cols_lbl = QLabel(f"Columnas: {len(cols)}")
        cols_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cols_lbl.setStyleSheet("font-size: 12px; color: #999999;")
        lay.addWidget(cols_lbl)

        # Métricas de cada campo de fecha
        for campo in ["ingreso", "egreso", "registro", "fecha", "ultimo_movimiento"]:
            stats = info.get(f"stats_{campo}", {})
            if stats and stats.get("con_fecha", 0) > 0:
                card = _crear_stats_card(stats, campo)
                if card:
                    lay.addWidget(card)

        lay.addStretch(1)
        self.tabs.addTab(tab, "Resumen")
