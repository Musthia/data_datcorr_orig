# ui/theme.py
"""
Tema oscuro NEGRO para toda la aplicación.

Contiene:
    * TEMA_DARK        : hoja de estilos (QSS) global negro con textos
                         contrastantes legibles.
    * paleta_dark()    : QPalette oscura (respaldo para widgets sin QSS).
    * aplicar_tema_app()  : aplica Fusion + paleta + QSS a la aplicación.
    * aplicar_tema_dark() : fuerza el tema negro sobre un widget y TODOS sus
                            hijos (sobrescribe estilos inline claros).

El resaltado de búsqueda (ResaltadoCoincidenciaDelegate) se dibuja con QPainter,
por lo que no se ve afectado por el tema y sigue funcionando igual.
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


def aplicar_tema_app(app):
    """
    Aplica el tema negro a toda la aplicación: estilo Fusion + paleta + QSS.
    Debe llamarse con la instancia de QApplication ya creada.
    """
    if not isinstance(app, QApplication):
        raise TypeError("Se espera una instancia de QApplication")

    app.setStyle("Fusion")
    app.setPalette(paleta_dark())
    app.setStyleSheet(TEMA_DARK)


def aplicar_tema_dark(widget):
    """
    Fuerza el tema negro sobre un widget y todos sus hijos.

    Qt no permite que una hoja de estilos de la aplicación gane a un
    styleSheet inline de un widget; por eso se asigna TEMA_DARK a cada
    widget individualmente. Esto sobrescribe los estilos claros definidos
    en los .ui sin modificar su lógica.
    """
    if widget is None:
        return

    widget.setStyleSheet(TEMA_DARK)

    for hijo in widget.findChildren(QWidget):
        try:
            hijo.setStyleSheet(TEMA_DARK)
        except RuntimeError:
            continue