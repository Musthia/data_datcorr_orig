import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

import controller.plantilla_dinamica as pd
from controller.gestor_plantillas import FieldInfo


class DynamicTemplateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_real_insert_follows_current_schema(self):
        with tempfile.TemporaryDirectory() as temp:
            db = Path(temp) / "BASE.db"
            conn = sqlite3.connect(db)
            conn.execute(
                "CREATE TABLE Datcorr_database ("
                "id_Datcorr_database INTEGER PRIMARY KEY AUTOINCREMENT, "
                "nombre TEXT, nuevo TEXT, registro TEXT)"
            )
            conn.commit()
            conn.close()
            fields = [FieldInfo("nombre", "Nombre"), FieldInfo("nuevo", "Nuevo")]
            with patch.object(pd, "get_fields", lambda _base: fields), \
                 patch.object(pd, "database_path", lambda _base: db):
                widget = pd.DynamicTemplateWidget("BASE")
                self.assertEqual(widget.table.rowCount(), 0)
                body = widget.layout().itemAt(1).layout()
                form = body.itemAt(0).layout()
                self.assertIs(form.itemAtPosition(0, 0).widget().layout().itemAt(0).widget(), widget._checks_mantener["nombre"])
                self.assertEqual(form.itemAtPosition(0, 1).widget().text(), "Nombre")
                widget._checks_foco["nuevo"].setChecked(True)
                self.assertFalse(widget._checks_foco["nombre"].isEnabled())
                widget._checks_foco["nuevo"].setChecked(False)
                self.assertTrue(widget._checks_foco["nombre"].isEnabled())
                widget._editors["nombre"].setText("-")
                widget._editors["nuevo"].setText("dos")
                widget.guardar_registro()
                self.assertEqual(widget.table.rowCount(), 1)
                widget.table.item(0, 1).setText("editado")
                conn = sqlite3.connect(db)
                row = conn.execute("SELECT nombre, nuevo FROM Datcorr_database").fetchone()
                conn.close()
                self.assertEqual(row, ("-", "editado"))
                with patch.object(pd.QMessageBox, "question", return_value=pd.QMessageBox.StandardButton.Yes):
                    widget.table.selectRow(0)
                    widget.eliminar_fila_sesion()
                self.assertEqual(widget.table.rowCount(), 0)
                conn = sqlite3.connect(db)
                self.assertIsNone(conn.execute("SELECT nombre FROM Datcorr_database").fetchone())
                conn.close()
                widget.deleteLater()

    def test_enabled_fields_and_keep_checkbox_are_applied(self):
        with tempfile.TemporaryDirectory() as temp:
            db = Path(temp) / "BASE.db"
            conn = sqlite3.connect(db)
            conn.execute(
                "CREATE TABLE Datcorr_database ("
                "id_Datcorr_database INTEGER PRIMARY KEY AUTOINCREMENT, "
                "nombre TEXT, nuevo TEXT, registro TEXT)"
            )
            conn.commit()
            conn.close()
            fields = [FieldInfo("nombre", "Nombre"), FieldInfo("nuevo", "Nuevo")]
            with patch.object(pd, "get_fields", lambda _base: fields), \
                 patch.object(pd, "database_path", lambda _base: db):
                widget = pd.DynamicTemplateWidget("BASE", campos_habilitados={"nombre"})
                self.assertTrue(widget._editors["nombre"].isEnabled())
                self.assertFalse(widget._editors["nuevo"].isEnabled())
                self.assertEqual(widget._editors["nuevo"].text(), "-")
                with patch.object(pd.QMessageBox, "warning") as warning:
                    widget.guardar_registro()
                    warning.assert_called_once()
                widget.show()
                self.app.processEvents()
                widget._editors["nombre"].setText("uno")
                widget._checks_mantener["nombre"].setChecked(False)
                widget._checks_foco["nombre"].setChecked(True)
                widget._editors["nombre"].setFocus()
                QTest.keyClick(widget._editors["nombre"], Qt.Key.Key_Return)
                self.app.processEvents()
                self.assertIs(self.app.focusWidget(), widget.btn_guardar)
                QTest.keyClick(widget.btn_guardar, Qt.Key.Key_Return)
                self.app.processEvents()
                self.assertEqual(widget.table.rowCount(), 1)
                self.assertIs(self.app.focusWidget(), widget._editors["nombre"])
                self.assertEqual(widget._editors["nombre"].text(), "")
                widget.close()
                conn = sqlite3.connect(db)
                row = conn.execute("SELECT nombre, nuevo FROM Datcorr_database").fetchone()
                conn.close()
                self.assertEqual(row, ("uno", "-"))
                widget.deleteLater()


if __name__ == "__main__":
    unittest.main()
