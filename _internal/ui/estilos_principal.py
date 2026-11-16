# -*- coding: utf-8 -*-
"""
Estilos de la ventana principal (AplicacionPrincipal) definidos en codigo.

La plantilla ``ui/AplicacionPrincipal.ui`` queda SOLO con estructura
(widgets, layouts, geometria, textos, tooltips) para poder editarla en
Qt Designer sin pisar los estilos. Los QSS que antes iban embebidos en la
.ui viven aqui.

Uso (DESPUES de aplicar_tema_light/dark: se fusionan con el tema en vez
de borrarlo):

    from ui.estilos_principal import aplicar_estilos_principal
    aplicar_estilos_principal(self.ui, self, claro=True)
"""

from PySide6.QtWidgets import QWidget


def _fusionar(widget, qss):
    """Agrega ``qss`` al stylesheet que ya tiene el widget (el del tema).

    ``setStyleSheet`` REEMPLAZA, asi que concatenar es lo que evita borrar
    TEMA_LIGHT/TEMA_DARK al aplicar los estilos de la plantilla.
    """
    actual = widget.styleSheet().strip()
    widget.setStyleSheet((actual + "\n\n" + qss) if actual else qss)


# ─────────────────────────────────────────────────────────────
# Estilos que SÍ se aplican (hoy el tema los tapaba y no se veían)
# ─────────────────────────────────────────────────────────────
ESTILO_VENTANA_PRINCIPAL = """
QMainWindow, QWidget#centralwidget {
    background-color: rgb(226, 255, 244);
}
"""


ESTILO_LABEL_CONSULTA = """
QLabel[subtitulo="true"] {
background-color: transparent;

    border-bottom: 1px solid #b0bec5;
    padding-bottom: 2px;
}
"""


ESTILO_TABS_RESULTADOS = """
QTabBar::tab {
    background-color:#dfe6cf;
    color: black;
    font-weight: bold;
    padding: 9px 14px;
    margin-top: 2px;
    border-top-left-radius: 38px;
    border-top-right-radius: 38px;
    border: 2px solid #1a252f;
    border-bottom: none;
}

QTabBar::tab:selected {
    background-color:#605b78;
    color: white;
    margin-top: 0px;
    border-bottom: 2px solid #34495e;
}

QTabWidget {
    background-color: rgb(182, 182, 182);
}
"""


ESTILO_ENTRY_CONSULTA = """
QLineEdit {
    background-color: #cfd8dc;
    border: 1px solid #455a64;


    color: #1a252f;

    /* relieve simulado */
    border-top-color: #a7b1b7;   /* borde superior más claro */
    border-left-color: #a7b1b7;  /* borde izquierdo más claro */
    border-right-color: #2e3d45; /* borde derecho más oscuro */
    border-bottom-color: #2e3d45;
}

QLineEdit:focus {
    background-color: #b0bec5;
    border: 2px solid #2e4053;
    color: #0f1419;
    outline: none;
}
"""


# ─────────────────────────────────────────────────────────────
# objectName -> QSS. Quitá una entrada para dejar que mande el tema.
# ─────────────────────────────────────────────────────────────
ESTILOS_PRINCIPAL = {
    "tabwidget_resultados_consulta": ESTILO_TABS_RESULTADOS,
    "entry_consultar": ESTILO_ENTRY_CONSULTA,
    "mi_data_cons": ESTILO_LABEL_CONSULTA,
}


# ─────────────────────────────────────────────────────────────
# Referencia: colores originales de los botones en la .ui.
# NO se aplican: los botones usan _push_style() de ui/styles.py.
# ─────────────────────────────────────────────────────────────
ESTILO_BOTON_MORADO = """
QPushButton {
    background-color:#9b759e;
    color: #ecf0f1;
    border: 1px solid #1a252f;

    padding: 6px 12px;
    font-weight: bold;
    font-size: 11px;
}
QPushButton:hover {
    background-color: #948d76;     /* tono más claro al pasar el mouse */
}
QPushButton:pressed {
    background-color: #bab9b5;     /* más oscuro al presionar */
    border: 2px solid #1a252f;
}
QPushButton:disabled {
    background-color: #a7b0b5;
    color: #dfe4e8;
    border: 1px solid #95a5a6;
}
"""


ESTILO_BOTON_VERDE = """
QPushButton {
    background-color: #455a50;
    color: #ecf0f1;
    border: 1px solid #1a252f;

    padding: 6px 12px;
    font-weight: bold;
    font-size: 11px;
}
QPushButton:hover {
    background-color: #546e7a;     /* tono más claro al pasar el mouse */
}
QPushButton:pressed {
    background-color: #2e4053;     /* más oscuro al presionar */
    border: 2px solid #1a252f;
}
QPushButton:disabled {
    background-color: #a7b0b5;
    color: #dfe4e8;
    border: 1px solid #95a5a6;
}
"""



def aplicar_estilos_principal(ui, ventana=None, claro=True):
    """
    Aplica los estilos de la plantilla sobre los widgets ya creados por
    ``Ui_MainWindow.setupUi``.

    Debe llamarse DESPUES de ``aplicar_tema_light/dark``: cada QSS se
    concatena al stylesheet del tema, por eso estos estilos ganan sin
    borrar el tema.

    Args:
        ui: instancia de Ui_MainWindow.
        ventana: QMainWindow (para el fondo de la ventana).
        claro: en tema oscuro no se aplica nada y manda el tema.
    """
    if not claro:
        return

    for object_name, qss in ESTILOS_PRINCIPAL.items():
        widget = getattr(ui, object_name, None)
        if isinstance(widget, QWidget):
            _fusionar(widget, qss)

    if ventana is not None:
        _fusionar(ventana, ESTILO_VENTANA_PRINCIPAL)
