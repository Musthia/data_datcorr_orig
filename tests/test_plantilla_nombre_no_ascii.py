# tests/test_plantilla_nombre_no_ascii.py
"""Los nombres con ñ/acentos no deben llegar a objectName de Qt (QUiLoader)."""
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from controller.creador_plantillas import _generar_ui_xml, _generar_wrapper_py

RAIZ = Path(__file__).resolve().parents[1]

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

    def test_cargador_prioriza_la_plantilla_empaquetada(self):
        # Import local: importar el cargador durante la recolección altera el
        # orden de carga de Qt y desestabiliza los tests de backups en hilo.
        import controller.cargador_plantillas as cargador

        with tempfile.TemporaryDirectory() as tmp:
            raiz_tmp = Path(tmp)
            empaquetada = raiz_tmp / "empaquetada"
            externa = raiz_tmp / "externa"
            for base, origen in ((empaquetada, "paquete"), (externa, "externo")):
                carpeta_ui = base / "ui"
                carpeta_ui.mkdir(parents=True)
                (carpeta_ui / "plantilla_PRIORIDAD.py").write_text(
                    f"ORIGEN = {origen!r}\n", encoding="utf-8"
                )

            claves = tuple(
                clave for clave in sys.modules
                if clave.startswith("ui.plantilla_PRIORIDAD")
            )
            for clave in claves:
                sys.modules.pop(clave, None)
            try:
                with patch.object(sys, "frozen", True, create=True), \
                     patch.object(sys, "executable", str(raiz_tmp / "base_datcorr.exe")), \
                     patch.object(sys, "_MEIPASS", str(empaquetada), create=True), \
                     patch.object(sys, "path", list(sys.path)):
                    modulo = cargador._cargar_modulo_desde_disco("PRIORIDAD")
                self.assertIsNotNone(modulo)
                self.assertEqual(modulo.ORIGEN, "paquete")
            finally:
                for clave in tuple(sys.modules):
                    if clave.startswith("ui.plantilla_PRIORIDAD"):
                        sys.modules.pop(clave, None)

    def test_alias_ascii_para_la_base_sin_enie(self):
        alias = (RAIZ / "ui" / "plantilla_ENSENANZA_SUPERIOR_MINISTERIO.py")
        self.assertTrue(alias.is_file())
        contenido = alias.read_text(encoding="utf-8")
        self.assertIn(
            "from .plantilla_ENSEÑANZA_SUPERIOR_MINISTERIO import Plantilla",
            contenido,
        )

    def test_fallback_de_dao_prioriza_el_paquete_empaquetado(self):
        para_revisar = (
            "plantilla_ENSEÑANZA_SUPERIOR_MINISTERIO.py",
            "plantilla_DPEC.py",
            "plantilla_MINED.py",
        )
        for nombre in para_revisar:
            texto = (RAIZ / "ui" / nombre).read_text(encoding="utf-8")
            empaquetado = texto.index(
                '_dao_candidates.append(os.path.join(_meipass, "model",'
            )
            externo = texto.index(
                '_dao_candidates.append(os.path.join(_exe_dir, "model",'
            )
            self.assertLess(
                empaquetado,
                externo,
                f"{nombre}: el DAO externo no debe preceder al empaquetado",
            )


if __name__ == "__main__":
    unittest.main()
