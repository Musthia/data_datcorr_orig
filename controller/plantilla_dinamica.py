"""Widget de carga/edición para plantillas cuyo esquema fue editado.

Usa el esquema real de Datcorr_database como contrato, por lo que las altas y
ediciones no dependen de un DAO generado con una lista antigua de columnas.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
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
    """Formulario de carga contra el esquema actual de una plantilla."""

    def __init__(
        self,
        nombre_base: str,
        parent=None,
        campos_habilitados=None,
        valor_estado: str | None = None,
        valor_caratula: str | None = None,
    ):
        super().__init__(parent)
        self.nombre_base = str(nombre_base).upper()
        self.base_actual = self.nombre_base
        self.setProperty("base_nombre", self.nombre_base)
        self._cargando = False
        self._fields = get_fields(self.nombre_base)
        self._db_path = database_path(self.nombre_base)
        self._id_column, self._registro_column = self._system_columns()
        self.campos_habilitados = (
            None if campos_habilitados is None else set(campos_habilitados)
        )
        self._editors: dict[str, QLineEdit] = {}
        self._checks_mantener: dict[str, QCheckBox] = {}
        self._checks_foco: dict[str, QCheckBox] = {}

        self.setWindowTitle(f"Carga base {self.nombre_base}")
        root = QVBoxLayout(self)
        root.addWidget(QLabel(f"<b>Carga y edición de datos — {self.nombre_base}</b>"))
        form = QGridLayout()
        form.setColumnStretch(2, 1)
        for row, field in enumerate(self._fields):
            edit = QLineEdit(self)
            edit.setObjectName(f"line_{field.name}")
            edit.setPlaceholderText(field.label)
            check = QCheckBox(self)
            check.setChecked(True)
            check.setFixedWidth(22)
            check.setToolTip(
                "Activado: conserva el valor tras guardar. "
                "Desactivado: limpia el campo tras guardar."
            )
            foco = QCheckBox(self)
            foco.setFixedWidth(22)
            foco.setStyleSheet(
                "QCheckBox::indicator { width: 13px; height: 13px; "
                "border: 1px solid #000000; background: #ffffff; }"
                "QCheckBox::indicator:checked { background: #000000; "
                "border: 1px solid #000000; }"
            )
            foco.setToolTip(f"Foco de retorno desactivado para «{field.label}».")
            fila_checks = QWidget(self)
            layout_checks = QHBoxLayout(fila_checks)
            layout_checks.setContentsMargins(0, 0, 0, 0)
            layout_checks.setSpacing(2)
            layout_checks.addWidget(check)
            layout_checks.addWidget(foco)
            self._editors[field.name] = edit
            self._checks_mantener[field.name] = check
            self._checks_foco[field.name] = foco
            # Orden obligatorio: checks | etiqueta | campo de entrada.
            form.addWidget(fila_checks, row, 0, Qt.AlignmentFlag.AlignCenter)
            form.addWidget(QLabel(field.label), row, 1)
            form.addWidget(edit, row, 2)

        from controller.helpers_campos import configurar_checks_foco
        configurar_checks_foco(self, self._checks_foco)
        self._aplicar_campos_habilitados()
        if valor_estado and "estado" in self._editors:
            self._editors["estado"].setText(str(valor_estado).strip())
        if valor_caratula and "caratula" in self._editors:
            self._editors["caratula"].setText(str(valor_caratula).strip())

        session_box = QVBoxLayout()
        session_box.addWidget(QLabel("<b>Sesión de carga</b>"))
        self.table = QTableWidget(self)
        self.table.setColumnCount(len(self._fields))
        self.table.setHorizontalHeaderLabels([field.label for field in self._fields])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(
            QTableWidget.EditTrigger.DoubleClicked
            | QTableWidget.EditTrigger.EditKeyPressed
        )
        self.table.itemChanged.connect(self._celda_editada)
        self.table.setAlternatingRowColors(True)
        session_box.addWidget(self.table, 1)

        body = QHBoxLayout()
        body.addLayout(form, 1)
        body.addLayout(session_box, 2)
        root.addLayout(body, 1)

        buttons = QHBoxLayout()
        self.btn_guardar = QPushButton("Guardar registro", self)
        self.btn_guardar.clicked.connect(self.guardar_registro)
        buttons.addWidget(self.btn_guardar)
        self.btn_limpiar = QPushButton("Limpiar", self)
        self.btn_limpiar.clicked.connect(self.limpiar_campos)
        buttons.addWidget(self.btn_limpiar)
        self.btn_eliminar_sesion = QPushButton("Eliminar fila", self)
        self.btn_eliminar_sesion.clicked.connect(self.eliminar_fila_sesion)
        buttons.addWidget(self.btn_eliminar_sesion)
        buttons.addStretch(1)
        root.addLayout(buttons)
        self._configurar_navegacion_enter()

    def _aplicar_campos_habilitados(self):
        """Deshabilita inputs no seleccionados en el diálogo de carga."""
        if self.campos_habilitados is None:
            return
        for field in self._fields:
            edit = self._editors.get(field.name)
            check = self._checks_mantener.get(field.name)
            foco = self._checks_foco.get(field.name)
            if edit is None:
                continue
            habilitado = field.name in self.campos_habilitados
            edit.setEnabled(habilitado)
            edit.setReadOnly(not habilitado)
            if not habilitado:
                edit.setText("-")
                if check is not None:
                    check.setChecked(False)
                    check.setEnabled(False)
                if foco is not None:
                    foco.setEnabled(False)
            elif edit.text() == "-":
                if foco is not None:
                    foco.setEnabled(True)
                edit.clear()

    def _widget_for_campo(self, field_name: str):
        return self._editors.get(field_name)

    def _valor_campo(self, field_name: str) -> str:
        edit = self._editors[field_name]
        if self.campos_habilitados is not None and field_name not in self.campos_habilitados:
            return "-"
        value = edit.text().strip()
        return value if value else "-"

    def _limpiar_despues_guardar(self):
        for field in self._fields:
            edit = self._editors[field.name]
            check = self._checks_mantener[field.name]
            if self.campos_habilitados is not None and field.name not in self.campos_habilitados:
                edit.setText("-")
            elif not check.isChecked():
                edit.clear()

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

    def _values(self) -> list[str]:
        return [self._valor_campo(field.name) for field in self._fields]

    def _configurar_navegacion_enter(self):
        from controller.helpers_campos import instalar_navegacion_enter
        self.MAPEO_COLUMNAS_DB = {field.name: field.name for field in self._fields}
        instalar_navegacion_enter(self)

    def _validar_campos_obligatorios(self) -> bool:
        for field in self._fields:
            edit = self._editors[field.name]
            if not edit.isEnabled():
                continue
            if not edit.text().strip():
                QMessageBox.warning(
                    self,
                    "Campo obligatorio",
                    f"El campo «{field.label}» no puede estar vacío.",
                )
                edit.setFocus()
                edit.selectAll()
                return False
        return True

    def guardar_registro(self):
        if not self._validar_campos_obligatorios():
            return
        try:
            values = self._values()
            columns = [field.name for field in self._fields]
            names = ", ".join(_quote_identifier(col) for col in columns)
            placeholders = ", ".join("?" for _ in values)
            if self._registro_column:
                names = f"{names}, {_quote_identifier(self._registro_column)}" if names else _quote_identifier(self._registro_column)
                placeholders = f"{placeholders}, dsh_registro_automatico()" if placeholders else "dsh_registro_automatico()"
            with get_conn(str(self._db_path)) as conn:
                cursor = conn.execute(
                    f"INSERT INTO {_quote_identifier(TABLE_NAME)} ({names}) VALUES ({placeholders})",
                    values,
                )
                record_id = cursor.lastrowid
                conn.commit()
            from controller.auditoria_actividad import detalle_campos, registrar_evento_seguro
            registrar_evento_seguro(
                "ALTA", origen="plantilla_dinamica", base=self._db_path.stem,
                registro_id=record_id,
                detalle=detalle_campos(dict(zip(columns, values))),
            )
            self._agregar_fila_sesion(values, record_id)
            self._limpiar_despues_guardar()
            from controller.helpers_campos import enfocar_campo_seleccionado
            enfocar_campo_seleccionado(self)
        except Exception as exc:
            QMessageBox.critical(self, "Error al guardar", str(exc))

    def _agregar_fila_sesion(self, values: list[str], record_id):
        previo = self.table.blockSignals(True)
        try:
            row = self.table.rowCount()
            self.table.insertRow(row)
            for column, value in enumerate(values):
                item = QTableWidgetItem("" if value is None else str(value))
                item.setData(Qt.ItemDataRole.UserRole, record_id)
                self.table.setItem(row, column, item)
            self.table.selectRow(row)
        finally:
            self.table.blockSignals(previo)

    def _celda_editada(self, item: QTableWidgetItem):
        record_id = item.data(Qt.ItemDataRole.UserRole)
        column = item.column()
        if record_id is None or column < 0 or column >= len(self._fields):
            return
        field_name = self._fields[column].name
        try:
            with get_conn(str(self._db_path)) as conn:
                anterior = conn.execute(
                    f"SELECT {_quote_identifier(field_name)} "
                    f"FROM {_quote_identifier(TABLE_NAME)} "
                    f"WHERE {_quote_identifier(self._id_column)} = ?",
                    (record_id,),
                ).fetchone()
                if anterior is None or anterior[0] == item.text():
                    return
                conn.execute(
                    f"UPDATE {_quote_identifier(TABLE_NAME)} "
                    f"SET {_quote_identifier(field_name)} = ? "
                    f"WHERE {_quote_identifier(self._id_column)} = ?",
                    (item.text(), record_id),
                )
                conn.commit()
            from controller.auditoria_actividad import detalle_campos, registrar_evento_seguro
            registrar_evento_seguro(
                "EDICION", origen="plantilla_dinamica", base=self._db_path.stem,
                registro_id=record_id,
                detalle=detalle_campos({field_name: item.text()}),
            )
        except Exception as exc:
            QMessageBox.critical(self, "Error al editar fila", str(exc))

    def eliminar_fila_sesion(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Sin selección", "Seleccione una fila de la sesión.")
            return
        item = self.table.item(row, 0)
        record_id = item.data(Qt.ItemDataRole.UserRole) if item else None
        if record_id is None:
            return
        answer = QMessageBox.question(
            self,
            "Eliminar fila de sesión",
            "¿Eliminar esta fila de la sesión y de la base de datos?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            with get_conn(str(self._db_path)) as conn:
                conn.execute(
                    f"DELETE FROM {_quote_identifier(TABLE_NAME)} "
                    f"WHERE {_quote_identifier(self._id_column)} = ?",
                    (record_id,),
                )
                conn.commit()
            from controller.auditoria_actividad import registrar_evento_seguro
            registrar_evento_seguro(
                "ELIMINACION", origen="plantilla_dinamica",
                base=self._db_path.stem, registro_id=record_id,
                detalle=f"registro_id={record_id}",
            )
            self.table.removeRow(row)
        except Exception as exc:
            QMessageBox.critical(self, "Error al eliminar fila", str(exc))

    def limpiar_campos(self):
        for edit in self._editors.values():
            if edit.isEnabled():
                edit.clear()

    def limpiar_sesion(self):
        """Elimina sólo las filas visuales de esta sesión, nunca la base."""
        if hasattr(self, "table"):
            self.table.clearContents()
            self.table.setRowCount(0)

    def closeEvent(self, event):
        self.limpiar_sesion()
        super().closeEvent(event)

