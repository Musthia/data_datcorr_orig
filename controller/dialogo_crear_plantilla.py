# controller/dialogo_crear_plantilla.py
"""
Diálogo para crear una plantilla nueva con sus campos personalizados.

El usuario indica:
    - Nombre de la plantilla (sin espacios, se usará como nombre de archivo)
    - Campos adicionales (mínimo 1, todos de tipo texto)

Campos predefinidos (no editables):
    - id_{nombre}  INTEGER PRIMARY KEY
    - registro     TEXT con fecha/hora automática
"""

import keyword
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from ui.styles import (
    style_dialog_dark, style_dialog_light,
    style_pushbutton_dark, style_pushbutton_light,
)
from ui.fondo_manager import aplicar_fondo_efecto_actual
from utils import obtener_ruta_bases

def _es_claro():
    try:
        from ui.theme import _obtener_tema
        return _obtener_tema() == "light"
    except Exception:
        return False
def _dialog_style(): return style_dialog_light() if _es_claro() else style_dialog_dark()
def _push_style(): return style_pushbutton_light() if _es_claro() else style_pushbutton_dark()
def _input_style():
    if _es_claro():
        return "QLineEdit { background-color: #ffffff; color: #2d2d2d; border: 1px solid #c0c0ba; padding: 6px; font-size: 12px; } QLineEdit:focus { border: 1px solid #2979b9; }"
    return "QLineEdit { background-color: #101010; color: #f0f0f0; border: 1px solid #333333; padding: 6px; font-size: 12px; } QLineEdit:focus { border: 1px solid #3daee9; }"
def _list_style():
    if _es_claro():
        return "QListWidget { background-color: #ffffff; color: #2d2d2d; border: 1px solid #d0d0ca; } QListWidget::item { padding: 4px; } QListWidget::item:selected { background-color: #d0dde8; }"
    return "QListWidget { background-color: #0d0d0d; color: #f0f0f0; border: 1px solid #333333; } QListWidget::item { padding: 4px; } QListWidget::item:selected { background-color: #1f3a4d; }"
def _list_predef_style():
    if _es_claro():
        return "QListWidget { background-color: #f5f5f0; color: #6a6a6a; border: 1px solid #d0d0ca; font-style: italic; }"
    return "QListWidget { background-color: #0d0d0d; color: #888888; border: 1px solid #333333; font-style: italic; }"


class DialogoCrearPlantilla(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Crear Plantilla Nueva")
        self.setMinimumWidth(480)
        self.setMinimumHeight(500)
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
        layout = QVBoxLayout(self)

        # ─── Título ───
        titulo = QLabel("Crear nueva plantilla")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        titulo.setStyleSheet(
            "font-size: 16px; font-weight: bold; color: #2979b9; padding: 8px;" if _es_claro() else "font-size: 16px; font-weight: bold; color: #3daee9; padding: 8px;"
        )
        layout.addWidget(titulo)

        # ─── Nombre ───
        lbl_nombre = QLabel("Nombre de la plantilla:")
        lbl_nombre.setStyleSheet("color: #2d2d2d; font-weight: bold;" if _es_claro() else "color: #cccccc; font-weight: bold;")
        layout.addWidget(lbl_nombre)

        self.input_nombre = QLineEdit()
        self.input_nombre.setPlaceholderText("Ejemplo: MIPROPIA (sin espacios, se admite ñ)")
        self.input_nombre.setStyleSheet(_input_style())
        layout.addWidget(self.input_nombre)

        info_nombre = QLabel("Se creará: plantilla_NOMBRE.ui, plantilla_NOMBRE.py, datcorr_dao_nombre.py, NOMBRE.db")
        info_nombre.setWordWrap(True)
        info_nombre.setStyleSheet("color: #6a6a6a; font-size: 10px;" if _es_claro() else "color: #777777; font-size: 10px;")
        layout.addWidget(info_nombre)

        # ─── Campos predefinidos ───
        lbl_predef = QLabel("Campos predefinidos (automáticos):")
        lbl_predef.setStyleSheet("color: #6a6a6a; font-weight: bold;" if _es_claro() else "color: #999999; font-weight: bold;")
        layout.addWidget(lbl_predef)

        lista_predef = QListWidget()
        lista_predef.setMaximumHeight(60)
        lista_predef.setStyleSheet(_list_predef_style())
        lista_predef.addItem("id_{nombre}  —  INTEGER PRIMARY KEY")
        lista_predef.addItem("registro  —  TEXT (fecha/hora automática)")
        lista_predef.addItem("estado  —  TEXT (auditoría automática)")
        layout.addWidget(lista_predef)

        # ─── Campos personalizados ───
        lbl_campos = QLabel("Campos personalizados (mínimo 1):")
        lbl_campos.setStyleSheet("color: #2d2d2d; font-weight: bold;" if _es_claro() else "color: #cccccc; font-weight: bold;")
        layout.addWidget(lbl_campos)

        self.lista_campos = QListWidget()
        self.lista_campos.setStyleSheet(_list_style())
        layout.addWidget(self.lista_campos)

        # ─── Agregar campo ───
        fila_campo = QHBoxLayout()
        fila_campo.setSpacing(6)

        self.input_campo = QLineEdit()
        self.input_campo.setPlaceholderText("Nombre del campo (ej: descripcion)")
        self.input_campo.setStyleSheet(_input_style())
        self.input_campo.returnPressed.connect(self._agregar_campo)
        fila_campo.addWidget(self.input_campo)

        btn_agregar = QPushButton("+ Agregar")
        btn_agregar.setStyleSheet(_push_style())
        btn_agregar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_agregar.clicked.connect(self._agregar_campo)
        fila_campo.addWidget(btn_agregar)

        btn_quitar = QPushButton("- Quitar")
        btn_quitar.setStyleSheet(_push_style())
        btn_quitar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_quitar.clicked.connect(self._quitar_campo)
        fila_campo.addWidget(btn_quitar)

        layout.addLayout(fila_campo)

        # ─── Botones finales ───
        fila_botones = QHBoxLayout()

        btn_crear = QPushButton("Crear Plantilla")
        btn_crear.setStyleSheet(_push_style())
        btn_crear.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_crear.clicked.connect(self._crear)
        fila_botones.addWidget(btn_crear)

        fila_botones.addStretch(1)

        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setStyleSheet(_push_style())
        btn_cancelar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_cancelar.clicked.connect(self.reject)
        fila_botones.addWidget(btn_cancelar)

        layout.addLayout(fila_botones)

    def _agregar_campo(self):
        texto = self.input_campo.text().strip()
        if not texto:
            return

        # Validar nombre de campo - se preserva ñ y letras acentuadas (SQLite citado con "campo")
        texto_limpio = texto.lower().replace(" ", "_")
        # Normaliza: quita espacios extra pero mantiene ñ/acentos
        texto_limpio = "_".join(filter(None, texto_limpio.split("_")))
        if not texto_limpio:
            QMessageBox.warning(self, "Nombre inválido", "El campo no puede quedar vacío.")
            return
        if not texto_limpio.isidentifier() or keyword.iskeyword(texto_limpio):
            QMessageBox.warning(
                self,
                "Nombre inválido",
                f"El campo '{texto}' no es un identificador válido.\n"
                "Debe comenzar con una letra o guion bajo y usar solo letras, números y guiones bajos."
            )
            return

        # Verificar duplicados
        existentes = [
            self.lista_campos.item(i).text()
            for i in range(self.lista_campos.count())
        ]
        if texto_limpio in existentes:
            QMessageBox.warning(
                self,
                "Campo duplicado",
                f"Ya existe un campo llamado '{texto_limpio}'."
            )
            return

        item = QListWidgetItem(texto_limpio)
        self.lista_campos.addItem(item)
        self.input_campo.clear()
        self.input_campo.setFocus()

    def _quitar_campo(self):
        actual = self.lista_campos.currentRow()
        if actual >= 0:
            self.lista_campos.takeItem(actual)

    def _crear(self):
        nombre = self.input_nombre.text().strip()
        if not nombre:
            QMessageBox.warning(
                self,
                "Nombre requerido",
                "Debe indicar un nombre para la plantilla."
            )
            return

        # Limpiar nombre - se preserva ñ (archivo y DB se crean con comillas/utf-8)
        nombre_limpio = nombre.lower().replace(" ", "_")
        nombre_limpio = "_".join(filter(None, nombre_limpio.split("_")))
        if not nombre_limpio:
            QMessageBox.warning(self, "Nombre inválido", "El nombre no puede quedar vacío.")
            return
        if not nombre_limpio.isidentifier() or keyword.iskeyword(nombre_limpio):
            QMessageBox.warning(
                self,
                "Nombre inválido",
                f"El nombre '{nombre}' no es un identificador válido.\n"
                "Debe comenzar con una letra o guion bajo y usar solo letras, números y guiones bajos."
            )
            return

        try:
            ruta_existente = os.path.join(obtener_ruta_bases(), f"{nombre_limpio.upper()}.db")
            if os.path.exists(ruta_existente):
                QMessageBox.warning(
                    self,
                    "Plantilla existente",
                    f"Ya existe una base para la plantilla '{nombre_limpio.upper()}'."
                )
                return
        except Exception:
            # El creador mostrará el error de recursos si bases_g no está disponible.
            pass

        # Recoger campos
        campos = [
            self.lista_campos.item(i).text()
            for i in range(self.lista_campos.count())
        ]

        if not campos:
            QMessageBox.warning(
                self,
                "Sin campos",
                "Debe agregar al menos un campo personalizado."
            )
            return

        # Devolver datos
        self._nombre = nombre_limpio
        self._campos = campos
        self.accept()

    @property
    def nombre(self):
        return getattr(self, "_nombre", "")

    @property
    def campos(self):
        return getattr(self, "_campos", [])
