"""Diálogo para editar la estructura de una plantilla y su base SQLite."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from controller.gestor_plantillas import (
    DataLossConfirmationRequired,
    PlantillaSchemaError,
    add_field,
    delete_field,
    get_fields,
    list_templates,
    rename_field,
    reorder_fields,
    update_label,
)


class DialogoEditarPlantilla(QDialog):
    """Editor de esquema, etiquetas y formulario Qt Designer de una plantilla."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Editar plantilla de carga de datos")
        self.setMinimumSize(760, 500)
        self.setModal(True)

        root = QVBoxLayout(self)
        root.addWidget(QLabel(
            "Seleccione una plantilla. Los cambios de esquema se aplican a SQLite "
            "y se genera un .ui editable en Qt Designer."
        ))
        self.combo = QComboBox(self)
        self.combo.addItems(list_templates())
        self.combo.currentTextChanged.connect(self._cargar_campos)
        root.addWidget(self.combo)

        self.table = QTableWidget(self)
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["Columna SQLite", "Etiqueta visible", "Datos"])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setDragEnabled(True)
        self.table.setAcceptDrops(True)
        self.table.setDropIndicatorShown(True)
        self.table.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.table.setDefaultDropAction(Qt.DropAction.MoveAction)
        root.addWidget(self.table, 1)

        buttons = QHBoxLayout()
        self.btn_add = QPushButton("Agregar campo")
        self.btn_add.clicked.connect(self._agregar)
        buttons.addWidget(self.btn_add)
        self.btn_rename = QPushButton("Remapear columna")
        self.btn_rename.clicked.connect(self._remapear)
        buttons.addWidget(self.btn_rename)
        self.btn_label = QPushButton("Cambiar etiqueta")
        self.btn_label.clicked.connect(self._cambiar_etiqueta)
        buttons.addWidget(self.btn_label)
        self.btn_up = QPushButton("Subir")
        self.btn_up.clicked.connect(lambda: self._mover_fila(-1))
        buttons.addWidget(self.btn_up)
        self.btn_down = QPushButton("Bajar")
        self.btn_down.clicked.connect(lambda: self._mover_fila(1))
        buttons.addWidget(self.btn_down)
        self.btn_order = QPushButton("Guardar orden")
        self.btn_order.clicked.connect(self._guardar_orden)
        buttons.addWidget(self.btn_order)
        self.btn_delete = QPushButton("Eliminar campo")
        self.btn_delete.clicked.connect(self._eliminar)
        buttons.addWidget(self.btn_delete)
        self.btn_refresh = QPushButton("Actualizar")
        self.btn_refresh.clicked.connect(self._cargar_campos)
        buttons.addWidget(self.btn_refresh)
        buttons.addStretch(1)
        close = QPushButton("Cerrar")
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        root.addLayout(buttons)

        if self.combo.currentText():
            self._cargar_campos()

    def _base(self) -> str:
        base = self.combo.currentText().strip()
        if not base:
            raise PlantillaSchemaError("No hay ninguna plantilla seleccionada.")
        return base

    def _cargar_campos(self):
        try:
            base = self._base()
            fields = get_fields(base)
            self.table.setRowCount(len(fields))
            for row, field in enumerate(fields):
                self.table.setItem(row, 0, QTableWidgetItem(field.name))
                self.table.setItem(row, 1, QTableWidgetItem(field.label))
                self.table.setItem(row, 2, QTableWidgetItem(str(field.nonempty)))
            self.table.resizeColumnsToContents()
        except Exception as exc:
            self.table.setRowCount(0)
            if self.combo.currentText():
                QMessageBox.critical(self, "No se pudo leer la plantilla", str(exc))

    def _selected_column(self) -> str | None:
        row = self.table.currentRow()
        if row < 0 or self.table.item(row, 0) is None:
            QMessageBox.information(self, "Sin selección", "Seleccione un campo.")
            return None
        return self.table.item(row, 0).text()

    def _mover_fila(self, delta: int):
        row = self.table.currentRow()
        target = row + int(delta)
        if row < 0 or target < 0 or target >= self.table.rowCount():
            return
        items = [self.table.takeItem(row, column) for column in range(self.table.columnCount())]
        self.table.removeRow(row)
        self.table.insertRow(target)
        for column, item in enumerate(items):
            self.table.setItem(target, column, item)
        self.table.selectRow(target)

    def _guardar_orden(self):
        try:
            base = self._base()
            ordered = [
                self.table.item(row, 0).text().strip()
                for row in range(self.table.rowCount())
                if self.table.item(row, 0) is not None
            ]
            reorder_fields(base, ordered)
            self._cargar_campos()
            QMessageBox.information(
                self,
                "Orden actualizado",
                "El orden se aplicó en SQLite, el manifiesto, el .ui y las vistas de datos.",
            )
        except Exception as exc:
            QMessageBox.critical(self, "No se pudo reordenar", str(exc))

    def _agregar(self):
        try:
            base = self._base()
            name, ok = QInputDialog.getText(self, "Agregar campo", "Nombre de columna SQLite:")
            if not ok:
                return
            label, ok = QInputDialog.getText(self, "Agregar campo", "Etiqueta visible:", text=name.replace("_", " ").title())
            if not ok:
                return
            add_field(base, name.strip(), label.strip())
            self._cargar_campos()
            QMessageBox.information(self, "Campo agregado", "La columna, el manifiesto y el .ui fueron actualizados.")
        except Exception as exc:
            QMessageBox.critical(self, "No se pudo agregar", str(exc))

    def _remapear(self):
        try:
            base = self._base()
            old = self._selected_column()
            if not old:
                return
            new, ok = QInputDialog.getText(self, "Remapear columna", f"Nuevo nombre para «{old}»:")
            if not ok:
                return
            label, ok = QInputDialog.getText(self, "Remapear columna", "Etiqueta visible:", text=old.replace("_", " ").title())
            if not ok:
                return
            rename_field(base, old, new.strip(), label.strip())
            self._cargar_campos()
            QMessageBox.information(self, "Columna remapeada", "SQLite, el manifiesto y el .ui fueron actualizados.")
        except Exception as exc:
            QMessageBox.critical(self, "No se pudo remapear", str(exc))

    def _cambiar_etiqueta(self):
        try:
            base = self._base()
            column = self._selected_column()
            if not column:
                return
            current = self.table.item(self.table.currentRow(), 1).text()
            label, ok = QInputDialog.getText(self, "Cambiar etiqueta", "Nueva etiqueta:", text=current)
            if not ok:
                return
            update_label(base, column, label)
            self._cargar_campos()
            QMessageBox.information(self, "Etiqueta actualizada", "La etiqueta y el .ui fueron actualizados.")
        except Exception as exc:
            QMessageBox.critical(self, "No se pudo actualizar", str(exc))

    def _eliminar(self):
        try:
            base = self._base()
            column = self._selected_column()
            if not column:
                return
            field = next(f for f in get_fields(base) if f.name == column)
            allow_data_loss = False
            if field.nonempty:
                first = QMessageBox.question(
                    self,
                    "Primera confirmación",
                    f"«{column}» contiene datos en {field.nonempty} registros. ¿Continuar?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if first != QMessageBox.StandardButton.Yes:
                    return
                second = QMessageBox.question(
                    self,
                    "Segunda confirmación irreversible",
                    "La eliminación no se puede deshacer desde la aplicación. ¿Confirmar definitivamente?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if second != QMessageBox.StandardButton.Yes:
                    return
                allow_data_loss = True
            delete_field(base, column, allow_data_loss=allow_data_loss)
            self._cargar_campos()
            QMessageBox.information(self, "Campo eliminado", "La columna, el manifiesto y el .ui fueron actualizados.")
        except DataLossConfirmationRequired as exc:
            QMessageBox.warning(self, "Confirmación requerida", str(exc))
        except Exception as exc:
            QMessageBox.critical(self, "No se pudo eliminar", str(exc))
