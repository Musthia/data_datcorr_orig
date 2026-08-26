# controller/delegates_carga.py
"""
Delegate para el QTreeView de carga de datos.
Asegura que el editor (QLineEdit) tenga altura completa y texto legible
al hacer doble click, tanto en plantillas existentes como futuras.
"""

from PySide6.QtWidgets import QStyledItemDelegate, QLineEdit
from PySide6.QtCore import Qt


class EditorAlturaCompletaDelegate(QStyledItemDelegate):
    """
    Delegate que corrige la altura recortada del editor al editar celdas
    en el QTreeView de carga de datos.
    - El editor ocupa toda la celda (sin recorte)
    - Texto completo legible
    - Valida que el dato se lea correctamente
    """

    def createEditor(self, parent, option, index):
        editor = QLineEdit(parent)
        # Asegurar altura mínima legible y padding interno
        editor.setMinimumHeight(max(22, option.rect.height()))
        editor.setStyleSheet(
            "QLineEdit {"
            " background-color: #1a1a1a;"
            " color: #ffffff;"
            " border: 1px solid #3daee9;"
            " border-radius: 3px;"
            " padding: 2px 6px;"
            " selection-background-color: #3daee9;"
            "}"
        )
        editor.setFrame(False)
        return editor

    def updateEditorGeometry(self, editor, option, index):
        # Hacer que el editor ocupe exactamente el rect de la celda
        # con un pequeño ajuste para que no quede recortado
        rect = option.rect
        # Ajustar para que el editor no quede recortado verticalmente
        rect.setHeight(max(rect.height(), 24))
        rect.adjust(0, -1, 0, 1)
        editor.setGeometry(rect)

    def setModelData(self, editor, model, index):
        # Asegurar que el texto se lee correctamente (strip y manejo de None)
        text = editor.text() if editor else ""
        # El modelo espera el texto tal cual, sin recorte
        model.setData(index, text, Qt.EditRole)

    def setEditorData(self, editor, index):
        # Cargar el dato existente al editor sin recorte
        value = index.data(Qt.EditRole)
        if value is None:
            value = index.data(Qt.DisplayRole) or ""
        editor.setText(str(value))
        editor.selectAll()

    def sizeHint(self, option, index):
        # Asegurar altura mínima de fila para que el texto no se recorte
        size = super().sizeHint(option, index)
        size.setHeight(max(size.height(), 24))
        return size
