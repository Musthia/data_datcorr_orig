"""Widget de carga/edición para plantillas cuyo esquema fue editado.

Usa el esquema real de Datcorr_database como contrato, por lo que las altas y
ediciones no dependen de un DAO generado con una lista antigua de columnas.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from database.conexion import get_conn
from controller.gestor_plantillas import (
    TABLE_NAME,
    _quote_identifier,
    database_path,
    get_fields,
)


class DynamicTemplateWidget(QWidget):
    """Formulario y tabla editables contra el esquema actual de una plantilla."""

    def __init__(self, nombre_base: str, parent=None):
        super().__init__(parent)
        self.nombre_base = str(nombre_base).upper()
        self.base_actual = self.nombre_base
        self.setProperty("base_nombre", self.nombre_base)
        self._cargando = False
        self._fields = get_fields(self.nombre_base)
        self._db_path = database_path(self.nombre_base)
        self._id_column, self._registro_column = self._system_columns()
        self._editors: dict[str, QLineEdit] = {}

        self.setWindowTitle(f"Carga base {self.nombre_base}")
        root = QVBoxLayout(self)
        root.addWidget(QLabel(f"<b>Carga y edición de datos — {self.nombre_base}</b>"))

        form = QFormLayout()
        for field in self._fields:
            edit = QLineEdit(self)
            edit.setObjectName(f"line_{field.name}")
            edit.setPlaceholderText(field.label)
            self._editors[field.name] = edit
            form.addRow(QLabel(field.label), edit)
        root.addLayout(form)

        buttons = QHBoxLayout()
        self.btn_guardar = QPushButton("Guardar registro", self)
        self.btn_guardar.clicked.connect(self.guardar_registro)
        buttons.addWidget(self.btn_guardar)
        self.btn_limpiar = QPushButton("Limpiar", self)
        self.btn_limpiar.clicked.connect(self.limpiar_campos)
        buttons.addWidget(self.btn_limpiar)
        self.btn_eliminar = QPushButton("Eliminar fila", self)
        self.btn_eliminar.clicked.connect(self.eliminar_registro)
        buttons.addWidget(self.btn_eliminar)
        self.btn_recargar = QPushButton("Recargar datos", self)
        self.btn_recargar.clicked.connect(self.cargar_datos)
        buttons.addWidget(self.btn_recargar)
        buttons.addStretch(1)
        root.addLayout(buttons)

        self.table = QTableWidget(self)
        self.table.setEditTriggers(QTableWidget.EditTrigger.DoubleClicked | QTableWidget.EditTrigger.EditKeyPressed)
        self.table.itemChanged.connect(self._celda_editada)
        self.table.setAlternatingRowColors(True)
        root.addWidget(self.table, 1)
        self.cargar_datos()

    def _system_columns(self) -> tuple[str, str]:
        with get_conn(str(self._db_path)) as conn:
            rows = conn.execute(f"PRAGMA table_info({_quote_identifier(TABLE_NAME)})").fetchall()
        id_col = next((row[1] for row in rows if row[5]), None)
        if not id_col:
            id_col = next((row[1] for row in rows if row[1].lower().startswith("id")), None)
        if not id_col:
            raise RuntimeError(f"{TABLE_NAME} no tiene clave primaria.")
        registro = next((row[1] for row in rows if row[1].lower() == "registro"), None)
        return id_col, registro or "registro"

    def _select_sql(self) -> str:
        columns = [self._id_column] + [field.name for field in self._fields]
        if self._registro_column not in columns:
            columns.append(self._registro_column)
        quoted = ", ".join(_quote_identifier(col) for col in columns)
        return (
            f"SELECT {quoted} FROM {_quote_identifier(TABLE_NAME)} "
            f"ORDER BY {_quote_identifier(self._id_column)} DESC"
        )

    def cargar_datos(self):
        try:
            with get_conn(str(self._db_path)) as conn:
                rows = conn.execute(self._select_sql()).fetchall()
            headers = ["id"] + [field.label for field in self._fields] + ["registro"]
            self._cargando = True
            self.table.clear()
            self.table.setColumnCount(len(headers))
            self.table.setHorizontalHeaderLabels(headers)
            self.table.setRowCount(len(rows))
            for row_index, row in enumerate(rows):
                for col_index, value in enumerate(row):
                    item = QTableWidgetItem("" if value is None else str(value))
                    item.setData(Qt.ItemDataRole.UserRole, row[0])
                    if col_index == 0 or col_index == len(headers) - 1:
                        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    self.table.setItem(row_index, col_index, item)
            self.table.setColumnHidden(0, True)
            self.table.resizeColumnsToContents()
        except Exception as exc:
            QMessageBox.critical(self, "Error al cargar datos", str(exc))
        finally:
            self._cargando = False

    def _values(self) -> list[str]:
        return [self._editors[field.name].text() for field in self._fields]

    def guardar_registro(self):
        try:
            values = self._values()
            columns = [field.name for field in self._fields]
            names = ", ".join(_quote_identifier(col) for col in columns)
            placeholders = ", ".join("?" for _ in values)
            if self._registro_column:
                names = f"{names}, {_quote_identifier(self._registro_column)}" if names else _quote_identifier(self._registro_column)
                placeholders = f"{placeholders}, datetime('now','localtime')" if placeholders else "datetime('now','localtime')"
            with get_conn(str(self._db_path)) as conn:
                conn.execute(
                    f"INSERT INTO {_quote_identifier(TABLE_NAME)} ({names}) VALUES ({placeholders})",
                    values,
                )
                conn.commit()
            self.limpiar_campos()
            self.cargar_datos()
        except Exception as exc:
            QMessageBox.critical(self, "Error al guardar", str(exc))

    def limpiar_campos(self):
        for edit in self._editors.values():
            edit.clear()

    def _celda_editada(self, item: QTableWidgetItem):
        if self._cargando or item.column() == 0 or item.column() == self.table.columnCount() - 1:
            return
        id_item = self.table.item(item.row(), 0)
        if id_item is None:
            return
        record_id = id_item.data(Qt.ItemDataRole.UserRole)
        field_index = item.column() - 1
        if field_index < 0 or field_index >= len(self._fields) or record_id is None:
            return
        column = self._fields[field_index].name
        try:
            with get_conn(str(self._db_path)) as conn:
                conn.execute(
                    f"UPDATE {_quote_identifier(TABLE_NAME)} SET {_quote_identifier(column)} = ? "
                    f"WHERE {_quote_identifier(self._id_column)} = ?",
                    (item.text(), record_id),
                )
                conn.commit()
        except Exception as exc:
            QMessageBox.critical(self, "Error al editar", str(exc))
            self.cargar_datos()

    def eliminar_registro(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Sin selección", "Seleccione una fila para eliminar.")
            return
        id_item = self.table.item(row, 0)
        record_id = id_item.data(Qt.ItemDataRole.UserRole) if id_item else None
        if record_id is None:
            return
        answer = QMessageBox.question(
            self,
            "Eliminar registro",
            "¿Eliminar definitivamente el registro seleccionado?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            with get_conn(str(self._db_path)) as conn:
                conn.execute(
                    f"DELETE FROM {_quote_identifier(TABLE_NAME)} WHERE {_quote_identifier(self._id_column)} = ?",
                    (record_id,),
                )
                conn.commit()
            self.cargar_datos()
        except Exception as exc:
            QMessageBox.critical(self, "Error al eliminar", str(exc))
