import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import controller.gestor_plantillas as gp


class GestorPlantillasTests(unittest.TestCase):
    def test_schema_and_template_artifacts_are_kept_in_sync(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            bases = root / "bases_g"
            bases.mkdir()
            db = bases / "BASE.db"
            conn = sqlite3.connect(db)
            conn.execute(
                "CREATE TABLE Datcorr_database ("
                "id_Datcorr_database INTEGER PRIMARY KEY AUTOINCREMENT, "
                "nombre TEXT, registro TEXT)"
            )
            conn.execute(
                "INSERT INTO Datcorr_database (nombre, registro) VALUES (?, ?)",
                ("dato", "ahora"),
            )
            conn.commit()
            conn.close()
            ui_root = root / "ui"

            with patch.object(gp, "obtener_ruta_bases", lambda: str(bases)), \
                 patch.object(gp, "runtime_ui_dir", lambda create=False: ui_root):
                fields = gp.ensure_manifest("BASE")
                self.assertEqual([field.name for field in fields], ["nombre"])
                self.assertTrue((ui_root / "plantilla_base.ui").is_file())
                payload = json.loads((ui_root / "plantilla_base.json").read_text(encoding="utf-8"))
                self.assertEqual(payload["fields"][0]["name"], "nombre")

                gp.add_field("BASE", "nuevo_campo", "Nuevo campo")
                gp.rename_field("BASE", "nuevo_campo", "campo_remapeado", "Remapeado")
                gp.update_label("BASE", "nombre", "Nombre visible")

                snapshot = gp.schema_snapshot("BASE")
                self.assertEqual(
                    [field["name"] for field in snapshot["fields"]],
                    ["nombre", "campo_remapeado"],
                )
                self.assertEqual(snapshot["fields"][0]["label"], "Nombre visible")
                self.assertEqual(snapshot["fields"][1]["label"], "Remapeado")

                reordered = gp.reorder_fields("BASE", ["campo_remapeado", "nombre"])
                self.assertEqual(
                    [field.name for field in reordered],
                    ["campo_remapeado", "nombre"],
                )
                payload = json.loads((ui_root / "plantilla_base.json").read_text(encoding="utf-8"))
                self.assertEqual(
                    [item["name"] for item in payload["fields"]],
                    ["campo_remapeado", "nombre"],
                )

                with self.assertRaises(gp.DataLossConfirmationRequired):
                    gp.delete_field("BASE", "nombre")

                gp.delete_field("BASE", "nombre", allow_data_loss=True)

            conn = sqlite3.connect(db)
            columns = [row[1] for row in conn.execute("PRAGMA table_info(Datcorr_database)")]
            row = conn.execute(
                "SELECT campo_remapeado, registro FROM Datcorr_database"
            ).fetchone()
            conn.close()
            self.assertEqual(columns, ["id_Datcorr_database", "campo_remapeado", "registro"])
            self.assertEqual(row, (None, "ahora"))


if __name__ == "__main__":
    unittest.main()
