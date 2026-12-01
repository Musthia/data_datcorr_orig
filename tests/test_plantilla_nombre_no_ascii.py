# tests/test_plantilla_nombre_no_ascii.py
"""Los nombres con ñ/acentos no deben llegar a objectName de Qt (QUiLoader)."""
import re
import unittest

from controller.creador_plantillas import _generar_ui_xml, _generar_wrapper_py

NOMBRE = "enseñanza_superior_ministerio"


class NombreNoAsciiTests(unittest.TestCase):
    def test_objectnames_del_ui_son_ascii(self):
        xml = _generar_ui_xml(NOMBRE, ["nombre", "año"])
        nombres = re.findall(r'name="([^"]+)"', xml)
        nombres += re.findall(r"<class>([^<]+)</class>", xml)
        self.assertTrue(nombres)
        for nombre in nombres:
            self.assertTrue(nombre.isascii(), f"objectName no ASCII: {nombre!r}")

        self.assertIn("Form_ensenanza_superior_ministerio", xml)
        self.assertIn("pushButton_guardar_carga_ensenanza_superior_ministerio", xml)
        self.assertIn("treeView_carga_ensenanza_superior_ministerio", xml)

    def test_wrapper_compila_y_usa_objectnames_ascii(self):
        py = _generar_wrapper_py(NOMBRE, ["nombre", "año"])
        compile(py, "plantilla_generada.py", "exec")

        self.assertIn("self.ui.pushButton_guardar_carga_ensenanza_superior_ministerio", py)
        self.assertIn("self.ui.treeView_carga_ensenanza_superior_ministerio", py)
        self.assertNotIn("self.ui.pushButton_guardar_carga_enseñanza", py)
        self.assertNotIn("self.ui.treeView_carga_enseñanza", py)

        # El nombre real (con ñ) se conserva en archivos, base y modulo DAO.
        self.assertIn("model.datcorr_dao_enseñanza_superior_ministerio", py)
        self.assertIn("plantilla_enseñanza_superior_ministerio.ui", py)


if __name__ == "__main__":
    unittest.main()
