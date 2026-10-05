# ui/fondo_manager.py
"""
Gestor de efecto Matrix para fondo animado.
Efecto on/off: activar/desactivar lluvia Matrix.
"""

from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel, QPushButton
from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor

from ui.fondo_matrix import FondoMatrix, aplicar_fondo_matrix
from ui.fondo_codigo import FondoCodigo

_EFECTO_ACTIVADO = True  # True = Matrix activado, False = desactivado
_EFECTO_TIPO = "matrix"  # tipo actual (solo Matrix)


def obtener_efecto_actual():
    return "matrix" if _EFECTO_ACTIVADO else "off"


def set_efecto_activado(activado: bool):
    global _EFECTO_ACTIVADO
    _EFECTO_ACTIVADO = activado


def set_efecto_tipo(tipo: str):
    global _EFECTO_TIPO
    if tipo in ("matrix", "off"):
        _EFECTO_TIPO = tipo


def aplicar_fondo_efecto_actual(widget, light=None):
    """Aplica el efecto Matrix on/off al widget."""
    if light is None:
        try:
            from ui.theme import _obtener_tema
            light = _obtener_tema() == "light"
        except Exception:
            light = False

    # Limpiar cualquier efecto previo (codigo o matrix)
    for c in widget.findChildren(FondoMatrix):
        c.hide()
        c.setVisible(False)
    for c in widget.findChildren(FondoCodigo):
        c.hide()
        c.setVisible(False)

    if _EFECTO_ACTIVADO and _EFECTO_TIPO == "matrix":
        # Aplicar Matrix
        fondo = aplicar_fondo_matrix(widget, light=light)
        # Asegurar que esté visible y abajo
        try:
            fondo.show()
            fondo.raise_()
        except Exception:
            pass
        return fondo
    else:
        # Efecto desactivado - quitar todo
        return None


def actualizar_fondo_tema(widget, light=None):
    """Actualiza el color del fondo Matrix al cambiar tema."""
    if light is None:
        try:
            from ui.theme import _obtener_tema
            light = _obtener_tema() == "light"
        except Exception:
            light = False
    # Actualizar el fondo Matrix si está activo
    for c in widget.findChildren(FondoMatrix):
        if c.isVisible():
            try:
                c.setLight(light)
            except Exception:
                pass


class SwitchEfecto(QWidget):
    """Toggle on/off para activar/desactivar efecto Matrix."""

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self._lbl = QLabel("Efecto:")
        try:
            from ui.theme import _obtener_tema
            is_light = _obtener_tema() == "light"
        except Exception:
            is_light = False
        self._lbl.setStyleSheet(
            "color: #2d2d2d; font-size: 11px; font-weight: bold;" if is_light else "color: #ffffff; font-size: 11px; font-weight: bold;"
        )

        self._toggle = QMatrixToggle()
        self._toggle.setFixedSize(92, 24)
        self._toggle.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._toggle.toggled.connect(self._on_toggled)

        layout.addWidget(self._lbl)
        layout.addWidget(self._toggle)

    def _on_toggled(self, activado):
        set_efecto_activado(activado)
        # Actualizar texto del botón
        if activado:
            self._toggle.setText("▦ Matrix ON")
        else:
            self._toggle.setText("▦ Matrix OFF")
        # Notificar al parent para que reaplique fondo
        parent = self.parent()
        while parent and not hasattr(parent, "_cambiar_efecto_matrix"):
            parent = parent.parent()
        if parent and hasattr(parent, "_cambiar_efecto_matrix"):
            try:
                parent._cambiar_efecto_matrix(activado)
            except Exception:
                pass
        self.update()


class QMatrixToggle(QPushButton):
    """Botón toggle específico para efecto Matrix."""

    def __init__(self, parent=None):
        super().__init__("▦ Matrix ON" if _EFECTO_ACTIVADO else "▦ Matrix OFF", parent)
        self.setCheckable(True)
        self._activado = _EFECTO_ACTIVADO
        self.clicked.connect(self._on_click)

    def _on_click(self):
        self._activado = not self._activado
        self.setChecked(self._activado)
        # Forzar actualización global
        from ui.fondo_manager import set_efecto_activado, aplicar_fondo_efecto_actual
        set_efecto_activado(self._activado)
        # Buscar ventana padre y re-aplicar
        parent = self.parent()
        while parent and not hasattr(parent, "_cambiar_efecto_matrix"):
            parent = parent.parent()
        if parent and hasattr(parent, "_cambiar_efecto_matrix"):
            try:
                parent._cambiar_efecto_matrix(self._activado)
            except Exception:
                pass

    def setActivado(self, activado):
        self._activado = activado
        self.setChecked(activado)
        if activado:
            self.setText("▦ Matrix ON")
            self.setStyleMatrixOn()
        else:
            self.setText("▦ Matrix OFF")
            self.setStyleMatrixOff()

    def isActivado(self):
        return self._activado

    # Stylesheets para el toggle Matrix
    def setStyleMatrixOn(self):
        # Usar tema actual para colors
        try:
            from ui.theme import _obtener_tema
            is_light = _obtener_tema() == "light"
        except Exception:
            is_light = False
        if is_light:
            self.setStyleSheet("""
                QPushButton {
                    background-color: #d6d6ce;
                    color: #006400;
                    border: 1px solid #00aa44;
                    border-radius: 4px;
                    font-size: 10px;
                    font-weight: bold;
                }
                QPushButton:hover { background-color: #cbcbc2; }
            """)
        else:
            self.setStyleSheet("""
                QPushButton {
                    background-color: #1a1a1a;
                    color: #00ff44;
                    border: 1px solid #00aa44;
                    border-radius: 4px;
                    font-size: 10px;
                    font-weight: bold;
                }
                QPushButton:hover { background-color: #2a2a2a; }
            """)

    def setStyleMatrixOff(self):
        try:
            from ui.theme import _obtener_tema
            is_light = _obtener_tema() == "light"
        except Exception:
            is_light = False
        if is_light:
            self.setStyleSheet("""
                QPushButton {
                    background-color: #d6d6ce;
                    color: #666666;
                    border: 1px solid #b8b8ae;
                    border-radius: 4px;
                    font-size: 10px;
                    font-weight: bold;
                }
                QPushButton:hover { background-color: #cbcbc2; }
            """)
        else:
            self.setStyleSheet("""
                QPushButton {
                    background-color: #1a1a1a;
                    color: #555555;
                    border: 1px solid #3a3a3a;
                    border-radius: 4px;
                    font-size: 10px;
                    font-weight: bold;
                }
                QPushButton:hover { background-color: #2a2a2a; }
            """)