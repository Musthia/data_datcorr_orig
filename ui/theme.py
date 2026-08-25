# ui/theme.py
"""
Módulo de temas visual para toda la aplicación.

Contiene:
    * TEMA_DARK / TEMA_LIGHT  : hojas de estilo QSS.
    * paleta_dark() / paleta_light() : paletas QPalette.
    * aplicar_tema_app()      : aplica tema al iniciar la app.
    * aplicar_tema_dark() / aplicar_tema_light() : fuerza tema sobre un widget.
    * SwitchTema              : widget toggle animado para cambiar de tema.
"""

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QWidget

# Color principal: negro absoluto
COLOR_FONDO = "#000000"
COLOR_SUPERFICIE = "#000000"
COLOR_INPUT = "#101010"
COLOR_BORDE = "#333333"
COLOR_TEXTO = "#f0f0f0"
COLOR_TEXTO_SUAVE = "#9e9e9e"
COLOR_ACCENT = "#3daee9"
COLOR_SELECCION = "#2a2a2a"
COLOR_ERROR = "#e53935"

TEMA_DARK = """
* {
    background-color: #000000;
    color: #f0f0f0;
    font-family: "Segoe UI";
    selection-background-color: #3daee9;
    selection-color: #ffffff;
}

QWidget {
    background-color: #000000;
    color: #f0f0f0;
}

QMainWindow, QDialog {
    background-color: #000000;
}

QLabel {
    background-color: transparent;
    color: #ffffff;
    font-size: 13px;
}

QLabel[subtitulo="true"] {
    background-color: transparent;
    color: #d0d0d0;
    border-bottom: 1px solid #2a2a2a;
    padding-bottom: 2px;
}

QPushButton {
    background-color: #1a1a1a;
    color: #ffffff;
    border: 1px solid #3a3a3a;
    border-radius: 4px;
    padding: 6px 12px;
    font-weight: bold;
    font-size: 12px;
}
QPushButton:hover {
    background-color: #2a2a2a;
    border-color: #555555;
}
QPushButton:pressed {
    background-color: #000000;
    border: 2px solid #3daee9;
}
QPushButton:disabled {
    background-color: #1a1a1a;
    color: #555555;
    border: 1px solid #2a2a2a;
}

QLineEdit {
    background-color: #101010;
    color: #ffffff;
    border: 1px solid #3a3a3a;
    border-radius: 4px;
    padding: 5px 8px;
    font-size: 13px;
    selection-background-color: #3daee9;
    selection-color: #ffffff;
}
QLineEdit:focus {
    border: 1px solid #3daee9;
}
QLineEdit[error="true"] {
    border: 2px solid #e53935;
    background-color: #3b1f1f;
    color: #ffffff;
}
QLineEdit:read-only {
    background-color: #151515;
    color: #8a8a8a;
}

QComboBox {
    background-color: #000000;
    color: #ffffff;
    border: 1px solid #3a3a3a;
    border-radius: 4px;
    padding: 5px 8px;
    padding-right: 26px;
    font-size: 13px;
}
QComboBox:hover {
    border: 1px solid #555555;
}
QComboBox:focus {
    border: 1px solid #3daee9;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border-left: 1px solid #333333;
    background-color: #151515;
}
QComboBox QAbstractItemView {
    background-color: #0a0a0a;
    color: #ffffff;
    selection-background-color: #2a2a2a;
    selection-color: #ffffff;
    border: 1px solid #333333;
    outline: 0;
}

QSpinBox {
    background-color: #101010;
    color: #ffffff;
    border: 1px solid #3a3a3a;
    border-radius: 4px;
    padding: 4px 6px;
    font-size: 13px;
}
QSpinBox:focus {
    border: 1px solid #3daee9;
}
QSpinBox::up-button, QSpinBox::down-button {
    background-color: #1a1a1a;
    border: 1px solid #333333;
    width: 18px;
}

QCheckBox {
    color: #ffffff;
    font-size: 13px;
    spacing: 6px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #3a3a3a;
    background-color: #101010;
}
QCheckBox::indicator:checked {
    background-color: #3daee9;
    border: 1px solid #3daee9;
}

QGroupBox {
    background-color: #000000;
    color: #ffffff;
    border: 1px solid #2a2a2a;
    border-radius: 6px;
    margin-top: 12px;
    font-weight: bold;
    font-size: 13px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
    color: #ffffff;
}

QTreeView, QTableView {
    background-color: #0a0a0a;
    color: #ffffff;
    alternate-background-color: #141414;
    border: 1px solid #2a2a2a;
    selection-background-color: #2a4a5e;
    selection-color: #ffffff;
    font-size: 13px;
}
QTreeView::item:selected, QTableView::item:selected {
    background-color: #2a4a5e;
    color: #ffffff;
}

QHeaderView::section {
    background-color: #1a1a1a;
    color: #ffffff;
    padding: 4px 8px;
    border: 1px solid #2a2a2a;
    font-weight: bold;
}
QHeaderView::section:hover {
    background-color: #2a2a2a;
}
QHeaderView::section:checked {
    background-color: #1f3a4d;
}

QTabWidget::pane {
    border: 1px solid #2a2a2a;
    background-color: #000000;
}
QTabBar::tab {
    background-color: #121212;
    color: #b0b0b0;
    font-weight: bold;
    padding: 9px 14px;
    margin-top: 2px;
    border: 2px solid #1a1a1a;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}
QTabBar::tab:selected {
    background-color: #252525;
    color: #ffffff;
    border: 2px solid #3a3a3a;
    border-bottom: 2px solid #3daee9;
}
QTabBar::tab:hover:!selected {
    background-color: #1d1d1d;
}

QMenu {
    background-color: #0a0a0a;
    color: #ffffff;
    border: 1px solid #2a2a2a;
}
QMenu::item {
    padding: 6px 20px;
    background-color: transparent;
}
QMenu::item:selected {
    background-color: #2a2a2a;
    color: #ffffff;
}
QMenu::separator {
    height: 1px;
    background-color: #2a2a2a;
    margin: 4px 8px;
}

QMessageBox {
    background-color: #0a0a0a;
}
QMessageBox QLabel {
    background-color: transparent;
    color: #ffffff;
    font-size: 13px;
}
QMessageBox QPushButton {
    background-color: #1a1a1a;
    color: #ffffff;
    border: 1px solid #3a3a3a;
    border-radius: 4px;
    padding: 6px 14px;
    min-width: 80px;
}
QMessageBox QPushButton:hover {
    background-color: #2a2a2a;
}

QScrollBar:vertical {
    background: #0a0a0a;
    width: 14px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #2a2a2a;
    min-height: 24px;
    border-radius: 7px;
}
QScrollBar::handle:vertical:hover {
    background: #3a3a3a;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar:horizontal {
    background: #0a0a0a;
    height: 14px;
    margin: 0;
}
QScrollBar::handle:horizontal {
    background: #2a2a2a;
    min-width: 24px;
    border-radius: 7px;
}
QScrollBar::handle:horizontal:hover {
    background: #3a3a3a;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}

QListWidget {
    background-color: #0a0a0a;
    color: #ffffff;
    border: 1px solid #2a2a2a;
}
QListWidget::item:selected {
    background-color: #2a4a5e;
    color: #ffffff;
}
"""


def paleta_dark():
    """
    Paleta oscura para la aplicación (respaldo para widgets sin hoja de
    estilos).
    """
    paleta = QPalette()

    paleta.setColor(QPalette.ColorRole.Window, QColor(COLOR_FONDO))
    paleta.setColor(QPalette.ColorRole.WindowText, QColor(COLOR_TEXTO))
    paleta.setColor(QPalette.ColorRole.Base, QColor(COLOR_INPUT))
    paleta.setColor(QPalette.ColorRole.AlternateBase, QColor(COLOR_SUPERFICIE))
    paleta.setColor(QPalette.ColorRole.ToolTipBase, QColor(COLOR_SUPERFICIE))
    paleta.setColor(QPalette.ColorRole.ToolTipText, QColor(COLOR_TEXTO))
    paleta.setColor(QPalette.ColorRole.Text, QColor(COLOR_TEXTO))
    paleta.setColor(QPalette.ColorRole.Button, QColor(COLOR_SUPERFICIE))
    paleta.setColor(QPalette.ColorRole.ButtonText, QColor(COLOR_TEXTO))
    paleta.setColor(QPalette.ColorRole.BrightText, QColor("#ff5555"))
    paleta.setColor(QPalette.ColorRole.Link, QColor(COLOR_ACCENT))
    paleta.setColor(QPalette.ColorRole.Highlight, QColor(COLOR_ACCENT))
    paleta.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    paleta.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor("#6a6a6a"))
    paleta.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor("#6a6a6a"))
    paleta.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor("#6a6a6a"))

    return paleta


# ──────────────────────────────────────────────
# Tema claro suave (off-white, no blanco puro)
# ──────────────────────────────────────────────
_COLOR_FONDO_LIGHT = "#f0f0ea"
_COLOR_SUPERFICIE_LIGHT = "#e6e6e0"
_COLOR_INPUT_LIGHT = "#ffffff"
_COLOR_BORDE_LIGHT = "#c8c8c2"
_COLOR_TEXTO_LIGHT = "#2d2d2d"
_COLOR_TEXTO_SUAVE_LIGHT = "#6a6a6a"
_COLOR_ACCENT_LIGHT = "#2979b9"
_COLOR_SELECCION_LIGHT = "#d0dde8"
_COLOR_ERROR_LIGHT = "#c62828"

TEMA_LIGHT = """
* {
    background-color: #f0f0ea;
    color: #2d2d2d;
    font-family: "Segoe UI";
    selection-background-color: #2979b9;
    selection-color: #ffffff;
}

QWidget {
    background-color: #f0f0ea;
    color: #2d2d2d;
}

QMainWindow, QDialog {
    background-color: #f0f0ea;
}

QLabel {
    background-color: transparent;
    color: #2d2d2d;
    font-size: 13px;
}

QLabel[subtitulo="true"] {
    background-color: transparent;
    color: #4a4a4a;
    border-bottom: 1px solid #d0d0ca;
    padding-bottom: 2px;
}

QPushButton {
    background-color: #e0e0da;
    color: #2d2d2d;
    border: 1px solid #c0c0ba;
    border-radius: 4px;
    padding: 6px 12px;
    font-weight: bold;
    font-size: 12px;
}
QPushButton:hover {
    background-color: #d5d5cf;
    border-color: #a0a09a;
}
QPushButton:pressed {
    background-color: #c8c8c2;
    border: 2px solid #2979b9;
}
QPushButton:disabled {
    background-color: #e8e8e2;
    color: #a0a0a0;
    border: 1px solid #d8d8d2;
}

QLineEdit {
    background-color: #ffffff;
    color: #2d2d2d;
    border: 1px solid #c0c0ba;
    border-radius: 4px;
    padding: 5px 8px;
    font-size: 13px;
    selection-background-color: #2979b9;
    selection-color: #ffffff;
}
QLineEdit:focus {
    border: 1px solid #2979b9;
}
QLineEdit[error="true"] {
    border: 2px solid #c62828;
    background-color: #fdf0f0;
    color: #2d2d2d;
}
QLineEdit:read-only {
    background-color: #e8e8e2;
    color: #888888;
}

QComboBox {
    background-color: #ffffff;
    color: #2d2d2d;
    border: 1px solid #c0c0ba;
    border-radius: 4px;
    padding: 5px 8px;
    padding-right: 26px;
    font-size: 13px;
}
QComboBox:hover {
    border: 1px solid #a0a09a;
}
QComboBox:focus {
    border: 1px solid #2979b9;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border-left: 1px solid #c0c0ba;
    background-color: #e8e8e2;
}
QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #2d2d2d;
    selection-background-color: #d0dde8;
    selection-color: #2d2d2d;
    border: 1px solid #c0c0ba;
    outline: 0;
}

QSpinBox {
    background-color: #ffffff;
    color: #2d2d2d;
    border: 1px solid #c0c0ba;
    border-radius: 4px;
    padding: 4px 6px;
    font-size: 13px;
}
QSpinBox:focus {
    border: 1px solid #2979b9;
}
QSpinBox::up-button, QSpinBox::down-button {
    background-color: #e8e8e2;
    border: 1px solid #c0c0ba;
    width: 18px;
}

QCheckBox {
    color: #2d2d2d;
    font-size: 13px;
    spacing: 6px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #c0c0ba;
    background-color: #ffffff;
}
QCheckBox::indicator:checked {
    background-color: #2979b9;
    border: 1px solid #2979b9;
}

QGroupBox {
    background-color: #f0f0ea;
    color: #2d2d2d;
    border: 1px solid #d0d0ca;
    border-radius: 6px;
    margin-top: 12px;
    font-weight: bold;
    font-size: 13px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
    color: #2d2d2d;
}

QTreeView, QTableView {
    background-color: #ffffff;
    color: #2d2d2d;
    alternate-background-color: #f5f5f0;
    border: 1px solid #d0d0ca;
    selection-background-color: #d0dde8;
    selection-color: #2d2d2d;
    font-size: 13px;
}
QTreeView::item:selected, QTableView::item:selected {
    background-color: #d0dde8;
    color: #2d2d2d;
}

QHeaderView::section {
    background-color: #e8e8e2;
    color: #2d2d2d;
    padding: 4px 8px;
    border: 1px solid #d0d0ca;
    font-weight: bold;
}
QHeaderView::section:hover {
    background-color: #d8d8d2;
}
QHeaderView::section:checked {
    background-color: #c0d4e4;
}

QTabWidget::pane {
    border: 1px solid #d0d0ca;
    background-color: #f0f0ea;
}
QTabBar::tab {
    background-color: #e0e0da;
    color: #6a6a6a;
    font-weight: bold;
    padding: 9px 14px;
    margin-top: 2px;
    border: 2px solid #e0e0da;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}
QTabBar::tab:selected {
    background-color: #f0f0ea;
    color: #2d2d2d;
    border: 2px solid #c8c8c2;
    border-bottom: 2px solid #2979b9;
}
QTabBar::tab:hover:!selected {
    background-color: #e8e8e2;
}

QMenu {
    background-color: #ffffff;
    color: #2d2d2d;
    border: 1px solid #d0d0ca;
}
QMenu::item {
    padding: 6px 20px;
    background-color: transparent;
}
QMenu::item:selected {
    background-color: #d0dde8;
    color: #2d2d2d;
}
QMenu::separator {
    height: 1px;
    background-color: #d0d0ca;
    margin: 4px 8px;
}

QMessageBox {
    background-color: #f0f0ea;
}
QMessageBox QLabel {
    background-color: transparent;
    color: #2d2d2d;
    font-size: 13px;
}
QMessageBox QPushButton {
    background-color: #e0e0da;
    color: #2d2d2d;
    border: 1px solid #c0c0ba;
    border-radius: 4px;
    padding: 6px 14px;
    min-width: 80px;
}
QMessageBox QPushButton:hover {
    background-color: #d5d5cf;
}

QScrollBar:vertical {
    background: #f0f0ea;
    width: 14px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #c8c8c2;
    min-height: 24px;
    border-radius: 7px;
}
QScrollBar::handle:vertical:hover {
    background: #a0a09a;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar:horizontal {
    background: #f0f0ea;
    height: 14px;
    margin: 0;
}
QScrollBar::handle:horizontal {
    background: #c8c8c2;
    min-width: 24px;
    border-radius: 7px;
}
QScrollBar::handle:horizontal:hover {
    background: #a0a09a;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}

QListWidget {
    background-color: #ffffff;
    color: #2d2d2d;
    border: 1px solid #d0d0ca;
}
QListWidget::item:selected {
    background-color: #d0dde8;
    color: #2d2d2d;
}
"""


def paleta_light():
    """
    Paleta clara suave para la aplicación.
    """
    paleta = QPalette()

    paleta.setColor(QPalette.ColorRole.Window, QColor(_COLOR_FONDO_LIGHT))
    paleta.setColor(QPalette.ColorRole.WindowText, QColor(_COLOR_TEXTO_LIGHT))
    paleta.setColor(QPalette.ColorRole.Base, QColor(_COLOR_INPUT_LIGHT))
    paleta.setColor(QPalette.ColorRole.AlternateBase, QColor(_COLOR_SUPERFICIE_LIGHT))
    paleta.setColor(QPalette.ColorRole.ToolTipBase, QColor(_COLOR_SUPERFICIE_LIGHT))
    paleta.setColor(QPalette.ColorRole.ToolTipText, QColor(_COLOR_TEXTO_LIGHT))
    paleta.setColor(QPalette.ColorRole.Text, QColor(_COLOR_TEXTO_LIGHT))
    paleta.setColor(QPalette.ColorRole.Button, QColor(_COLOR_SUPERFICIE_LIGHT))
    paleta.setColor(QPalette.ColorRole.ButtonText, QColor(_COLOR_TEXTO_LIGHT))
    paleta.setColor(QPalette.ColorRole.BrightText, QColor("#c62828"))
    paleta.setColor(QPalette.ColorRole.Link, QColor(_COLOR_ACCENT_LIGHT))
    paleta.setColor(QPalette.ColorRole.Highlight, QColor(_COLOR_ACCENT_LIGHT))
    paleta.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    paleta.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor("#a0a0a0"))
    paleta.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor("#a0a0a0"))
    paleta.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor("#a0a0a0"))

    return paleta


def aplicar_tema_app(app):
    """
    Aplica el tema a toda la aplicación: estilo Fusion + paleta + QSS.
    Debe llamarse con la instancia de QApplication ya creada.
    """
    if not isinstance(app, QApplication):
        raise TypeError("Se espera una instancia de QApplication")

    app.setStyle("Fusion")
    app.setPalette(paleta_dark())
    app.setStyleSheet(TEMA_DARK)


def aplicar_tema_light(widget):
    """
    Fuerza el tema claro sobre un widget y todos sus hijos.
    """
    if widget is None:
        return

    widget.setStyleSheet(TEMA_LIGHT)

    for hijo in widget.findChildren(QWidget):
        try:
            hijo.setStyleSheet(TEMA_LIGHT)
        except RuntimeError:
            continue


def aplicar_tema_dark(widget):
    """
    Fuerza el tema negro sobre un widget y todos sus hijos.
    """
    if widget is None:
        return

    widget.setStyleSheet(TEMA_DARK)

    for hijo in widget.findChildren(QWidget):
        try:
            hijo.setStyleSheet(TEMA_DARK)
        except RuntimeError:
            continue


# Estado global del tema
_tema_actual = "dark"


def _obtener_tema():
    return _tema_actual


def _setear_tema(nombre):
    global _tema_actual
    _tema_actual = nombre


def cambiar_tema_app(app, nombre_tema, ventana):
    """
    Cambia el tema de toda la aplicación entre 'dark' y 'light'.
    Reaplica estilos a la ventana principal y todos sus hijos.
    """
    global _tema_actual
    _tema_actual = nombre_tema

    if nombre_tema == "light":
        app.setPalette(paleta_light())
        app.setStyleSheet(TEMA_LIGHT)
        aplicar_tema_light(ventana)
    else:
        app.setPalette(paleta_dark())
        app.setStyleSheet(TEMA_DARK)
        aplicar_tema_dark(ventana)


# ──────────────────────────────────────────────
# Widget toggle animado para cambiar tema
# ──────────────────────────────────────────────
from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel, QPushButton
from PySide6.QtCore import QPropertyAnimation, QEasingCurve, Property, QPoint, Qt
from PySide6.QtGui import QColor, QCursor


class SwitchTema(QWidget):
    """
    Toggle compacto: un solo botón con icono ☾/☀ que cambia el tema.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self._tema = "dark"

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self._lbl = QLabel("Tema:")
        self._lbl.setStyleSheet("color: #ffffff; font-size: 11px; font-weight: bold;")

        self._toggle = QPushButton("☾")
        self._toggle.setFixedSize(32, 24)
        self._toggle.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._toggle.clicked.connect(self._alternar)
        self._toggle.setStyleSheet(self._estilo_toggle())

        layout.addWidget(self._lbl)
        layout.addWidget(self._toggle)

    @property
    def tema(self):
        return self._tema

    def _estilo_toggle(self):
        if self._tema == "dark":
            return """
                QPushButton {
                    background-color: #3a3a3a;
                    color: #ffffff;
                    border: 1px solid #555555;
                    border-radius: 4px;
                    font-size: 13px;
                    font-weight: bold;
                }
                QPushButton:hover { background-color: #4a4a4a; }
            """
        else:
            return """
                QPushButton {
                    background-color: #f0c040;
                    color: #2d2d2d;
                    border: 1px solid #c0a030;
                    border-radius: 4px;
                    font-size: 13px;
                    font-weight: bold;
                }
                QPushButton:hover { background-color: #e0b030; }
            """

    def _alternar(self):
        if self._tema == "dark":
            self._tema = "light"
        else:
            self._tema = "dark"
        self._toggle.setText("☀" if self._tema == "light" else "☾")
        self._toggle.setStyleSheet(self._estilo_toggle())
        if self._tema == "light":
            self._lbl.setStyleSheet("color: #2d2d2d; font-size: 11px; font-weight: bold;")
        else:
            self._lbl.setStyleSheet("color: #ffffff; font-size: 11px; font-weight: bold;")