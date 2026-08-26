# controller/selector_bases.py

import os
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel,
    QComboBox, QPushButton, QMessageBox
)

from ui.styles import (
    style_combobox_dark, style_combobox_light,
    style_pushbutton_dark, style_pushbutton_light,
    style_dialog_dark, style_dialog_light,
)
from ui.fondo_manager import aplicar_fondo_efecto_actual
from utils import obtener_ruta_bases


def _es_claro():
    try:
        from ui.theme import _obtener_tema
        return _obtener_tema() == "light"
    except Exception:
        return False

def _dialog_style():
    return style_dialog_light() if _es_claro() else style_dialog_dark()

def _push_style():
    return style_pushbutton_light() if _es_claro() else style_pushbutton_dark()

def _combo_style():
    return style_combobox_light() if _es_claro() else style_combobox_dark()


class SelectorBasesDialog(QDialog):
    """
    Diálogo no modal para seleccionar una base de datos (*.db)
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Seleccionar base de datos")
        self.setMinimumWidth(300)
        self.setStyleSheet(_dialog_style())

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
        self.layout = QVBoxLayout(self)

        self.label = QLabel("Seleccione una base de datos:")
        self.label.setStyleSheet("color: #2d2d2d;" if _es_claro() else "color: #f0f0f0;")
        self.combo_bases = QComboBox()
        self.combo_bases.setStyleSheet(_combo_style())

        self.btn_aceptar = QPushButton("Aceptar")
        self.btn_aceptar.setStyleSheet(_push_style())

        self.layout.addWidget(self.label)
        self.layout.addWidget(self.combo_bases)
        self.layout.addWidget(self.btn_aceptar)

        self._cargar_bases()

    def _cargar_bases(self):
        # DEBUG 1: ruta real de bases
        ruta = obtener_ruta_bases()

        if not os.path.exists(ruta):
            QMessageBox.warning(
                self,
                "Error",
                f"No existe la carpeta 'bases_g':\n{ruta}"
            )
            return

        bases = [
            os.path.splitext(f)[0]
            for f in os.listdir(ruta)
            if f.lower().endswith(".db")
        ]

        if not bases:
            QMessageBox.information(
                self,
                "Sin bases",
                "No se encontraron bases de datos"
            )
            return

        self.combo_bases.addItems(bases)

    def base_seleccionada(self):
        base = self.combo_bases.currentText()

        return base
