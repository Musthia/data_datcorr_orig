"""Regresiones de Enter y foco en wrappers nuevos e históricos (sin bases reales)."""
import os
from contextlib import closing
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication, QMessageBox, QLineEdit, QPushButton, QVBoxLayout, QWidget,
)

from controller.creador_plantillas import _generar_dao_py, _generar_ui_xml, _generar_wrapper_py
from controller.helpers_campos import instalar_navegacion_enter, instalar_retorno_foco_sesion


class GeneratedTemplateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.db = self.folder / "REGRESION.db"
        with closing(sqlite3.connect(self.db)) as conn:
            conn.execute('CREATE TABLE Datcorr_database (id_Datcorr_database INTEGER PRIMARY KEY, '
                         'primero TEXT, segundo TEXT, ultimo TEXT, registro TEXT)')
        self.fields = ["primero", "segundo", "ultimo"]
        ui = self.folder / "plantilla_regresion.ui"
        ui.write_text(_generar_ui_xml("REGRESION", self.fields), encoding="utf-8")
        dao = types.ModuleType("model.datcorr_dao_regresion")
        exec(_generar_dao_py("REGRESION", self.fields), dao.__dict__)
        self.wrapper = types.ModuleType("regression_wrapper")
        self.wrapper.__file__ = str(self.folder / "plantilla_regresion.py")
        with patch.dict(sys.modules, {dao.__name__: dao}):
            exec(_generar_wrapper_py("REGRESION", self.fields), self.wrapper.__dict__)
        self.wrapper._ruta_ui = lambda: str(ui)
        self.wrapper._ruta_base = lambda: str(self.folder)

    def make_widget(self, enabled=None):
        widget = self.wrapper.Plantilla("REGRESION", campos_habilitados=enabled)
        self.addCleanup(widget.close)
        widget.show()
        self.app.processEvents()
        # El cargador vuelve a instalar estas funciones al abrir la pestaña.
        instalar_navegacion_enter(widget)
        instalar_navegacion_enter(widget)
        instalar_retorno_foco_sesion(widget)
        instalar_retorno_foco_sesion(widget)
        return widget

    def rows(self):
        with closing(sqlite3.connect(self.db)) as conn:
            return conn.execute("SELECT primero, segundo, ultimo FROM Datcorr_database").fetchall()

    def test_alias_de_ips_no_salta_ultimo_movimiento(self):
        plantilla = QWidget()
        plantilla.MAPEO_COLUMNAS_DB = {
            "Egreso": "egreso",
            "Últ. Mov.": "ultimo_movimiento",
        }
        layout = QVBoxLayout(plantilla)
        egreso = QLineEdit(plantilla)
        egreso.setObjectName("line_egreso")
        ultimo = QLineEdit(plantilla)
        ultimo.setObjectName("line_ult_mov")
        boton = QPushButton("Guardar", plantilla)
        for widget in (egreso, ultimo, boton):
            layout.addWidget(widget)
        plantilla.show()
        self.app.processEvents()
        self.addCleanup(plantilla.close)
        instalar_navegacion_enter(plantilla)
        egreso.setFocus()
        QTest.keyClick(egreso, Qt.Key.Key_Return)
        self.assertIs(self.app.focusWidget(), ultimo)
        QTest.keyClick(ultimo, Qt.Key.Key_Return)
        self.assertIs(self.app.focusWidget(), boton)

        ultimo.setEnabled(False)
        instalar_navegacion_enter(plantilla)
        egreso.setFocus()
        QTest.keyClick(egreso, Qt.Key.Key_Return)
        self.assertIs(self.app.focusWidget(), boton)

    def test_enter_from_last_field_focuses_save_then_enter_saves_once(self):
        widget = self.make_widget()
        for field, value in zip(self.fields, ["uno", "dos", "tres"]):
            widget._widget_for_campo(field).setText(value)
        widget._checks_foco["segundo"].setChecked(True)
        last = widget._widget_for_campo("ultimo")
        # Simula conexiones de versiones anteriores: no deben ejecutarse.
        button = widget.ui.pushButton_guardar_carga_regresion
        last.returnPressed.connect(button.click)
        last.returnPressed.connect(button.click)
        for check in widget._checks_mantener.values():
            check.setChecked(False)
        last.setFocus()
        with patch.object(QMessageBox, "warning") as warning:
            QTest.keyClick(last, Qt.Key.Key_Return)
            self.app.processEvents()
            warning.assert_not_called()
        self.assertEqual(self.rows(), [])
        self.assertIs(self.app.focusWidget(), button)

        QTest.keyClick(button, Qt.Key.Key_Return)
        self.app.processEvents()
        self.assertEqual(self.rows(), [("uno", "dos", "tres")])
        self.assertEqual(widget.modelo_sesion.rowCount(), 1)
        self.assertIs(self.app.focusWidget(), widget._widget_for_campo("segundo"))
        self.assertTrue(all(not widget._widget_for_campo(f).text() for f in self.fields))

    def test_empty_enabled_field_does_not_insert_but_explicit_dash_is_valid(self):
        widget = self.make_widget({"segundo"})
        with patch.object(QMessageBox, "warning") as warning:
            widget.guardar_registro()
            warning.assert_called_once()
        self.assertEqual(self.rows(), [])
        widget._widget_for_campo("segundo").setText("-")
        widget.guardar_registro()
        self.assertEqual(self.rows(), [("-", "-", "-")])

    def test_disabled_endpoints_and_deferred_legacy_focus(self):
        widget = self.make_widget({"segundo"})
        middle = widget._widget_for_campo("segundo")
        middle.setText("dato")
        widget._checks_foco["segundo"].setChecked(True)
        middle.setFocus()
        QTest.keyClick(middle, Qt.Key.Key_Enter)
        self.assertIs(
            self.app.focusWidget(),
            widget.ui.pushButton_guardar_carga_regresion,
        )
        # Simula el foco forzado por un wrapper histórico tras appendRow.
        widget.ui.pushButton_guardar_carga_regresion.setFocus()
        QTest.keyClick(
            widget.ui.pushButton_guardar_carga_regresion, Qt.Key.Key_Enter
        )
        self.app.processEvents()
        self.assertEqual(self.rows(), [("-", "dato", "-")])
        self.assertEqual(widget.modelo_sesion.rowCount(), 1)
        self.assertIs(self.app.focusWidget(), middle)

    def test_enter_moves_without_saving_and_mouse_click_saves_once(self):
        widget = self.make_widget()
        first = widget._widget_for_campo("primero")
        for field in self.fields:
            widget._widget_for_campo(field).setText(field)
        first.setFocus()
        QTest.keyClick(first, Qt.Key.Key_Return)
        self.assertIs(self.app.focusWidget(), widget._widget_for_campo("segundo"))
        self.assertEqual(self.rows(), [])
        QTest.mouseClick(widget.ui.pushButton_guardar_carga_regresion, Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertEqual(len(self.rows()), 1)
        self.assertEqual(widget.modelo_sesion.rowCount(), 1)


if __name__ == "__main__":
    unittest.main()
