import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

import controller.plantilla_dinamica as pd
from controller.gestor_plantillas import FieldInfo


class DynamicTemplateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_real_insert_and_edit_follow_current_schema(self):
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
                widget._editors["nombre"].setText("uno")
                widget._editors["nuevo"].setText("dos")
                widget.guardar_registro()
                self.assertEqual(widget.table.rowCount(), 1)
                item = widget.table.item(0, 1)
                item.setText("editado")
                conn = sqlite3.connect(db)
                row = conn.execute("SELECT nombre, nuevo FROM Datcorr_database").fetchone()
                conn.close()
                self.assertEqual(row, ("editado", "dos"))
                widget.deleteLater()


if __name__ == "__main__":
    unittest.main()
