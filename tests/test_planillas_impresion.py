import json
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class PlanillasImpresionTests(unittest.TestCase):
    """Base dedicada en impresiones/, una tabla por planilla y HTML automático."""

    def setUp(self):
        # Import tardío: igual que el resto del proyecto, que importa los
        # módulos de aplicación dentro de las funciones.
        import planillas_impresion as pi

        self.pi = pi
        self.temp = Path(tempfile.mkdtemp(prefix="planillas_"))
        # Carpeta de la aplicación falsa: sin base vieja salvo en el test de migración.
        self.app = self.temp / "app"
        (self.app / "database").mkdir(parents=True)
        self._base_dir = patch.object(pi, "_base_dir", lambda: self.app)
        self._base_dir.start()
        self.carpeta = self.app / "impresiones"
        self.gestor = pi.GestorPlanillas("Sesion de prueba", carpeta=self.carpeta)

    def tearDown(self):
        self._base_dir.stop()
        shutil.rmtree(self.temp, ignore_errors=True)

    def _tablas(self, gestor=None):
        gestor = gestor or self.gestor
        with sqlite3.connect(gestor.ruta) as conn:
            return conn.execute(
                "SELECT p.nombre, t.nombre_tabla FROM tablas_planilla t "
                "JOIN planillas p ON p.id = t.planilla_id ORDER BY t.id"
            ).fetchall()

    def test_base_dedicada_en_carpeta_impresiones(self):
        self.gestor.agregar(
            "IPS", "1", {"denominacion": "Perez Juan"}, nombre_nuevo="pedido"
        )
        self.assertEqual(self.gestor.ruta, self.carpeta / "planillas_impresion.db")
        self.assertTrue(self.gestor.ruta.is_file())

    def test_base_legacy_se_abre_con_ruta_unc_nativa(self):
        ruta_unc = r"\\192.168.109.120\datos\impresiones\planillas_impresion.sqlite3"
        with patch.object(self.pi.sqlite3, "connect") as conectar:
            self.pi._conectar_base_legacy(ruta_unc)
        conectar.assert_called_once_with(ruta_unc, uri=False, timeout=30.0)

    def test_una_tabla_por_planilla(self):
        self.gestor.agregar(
            "IPS", "1", {"denominacion": "Perez Juan"}, nombre_nuevo="pedido"
        )
        self.gestor.agregar("IPS", "2", {"denominacion": "Gomez Ana"})
        self.gestor.agregar(
            "MINED", "3", {"denominacion": "Lopez"}, nombre_nuevo="otra planilla"
        )
        tablas = self._tablas()
        self.assertEqual(
            tablas,
            [("pedido", "planilla_1_t1"), ("otra planilla", "planilla_2_t2")],
        )

    def test_estructura_distinta_crea_tabla_nueva_en_la_misma_planilla(self):
        self.gestor.agregar(
            "IPS", "1", {"denominacion": "Perez Juan", "expediente": "11"},
            nombre_nuevo="pedido",
        )
        # Otra plantilla, otros campos: no se normaliza, se agrega otra tabla.
        self.gestor.agregar("MINED", "2", {"nombre": "Lopez", "anio": "2024"})
        tablas = self._tablas()
        self.assertEqual(len(tablas), 2)
        self.assertTrue(all(nombre.startswith("planilla_1_t") for _, nombre in tablas))
        with sqlite3.connect(self.gestor.ruta) as conn:
            self.assertEqual(
                conn.execute(
                    'SELECT "denominacion", "expediente" FROM "planilla_1_t1"'
                ).fetchall(),
                [("Perez Juan", "11")],
            )
            self.assertEqual(
                conn.execute(
                    'SELECT "nombre", "anio" FROM "planilla_1_t2"'
                ).fetchall(),
                [("Lopez", "2024")],
            )
            self.assertEqual(
                conn.execute(
                    "SELECT base, registro_id FROM filas_origen ORDER BY fila_rowid"
                ).fetchall(),
                [("IPS", "1"), ("MINED", "2")],
            )

    def test_html_se_guarda_solo_con_cada_fila(self):
        self.gestor.agregar(
            "IPS", "1", {"denominacion": "Perez Juan"}, nombre_nuevo="pedido"
        )
        ruta = self.carpeta / "pedido.html"
        self.assertTrue(ruta.is_file())
        self.assertIn("Perez Juan", ruta.read_text(encoding="utf-8"))

        self.gestor.agregar("IPS", "2", {"denominacion": "Gomez Ana"})
        html = ruta.read_text(encoding="utf-8")
        self.assertIn("Gomez Ana", html)
        # También queda guardado en la base dedicada.
        with sqlite3.connect(self.gestor.ruta) as conn:
            guardado = conn.execute("SELECT html FROM planillas").fetchone()[0]
        self.assertEqual(guardado, html)

    def test_auditoria_registra_exportacion_y_html_con_filtros(self):
        self.gestor.agregar(
            "IPS", "18", {"denominacion": "Perez Juan"}, nombre_nuevo="pedido"
        )
        eventos = self.gestor.consultar_auditoria(
            usuario="prueba", planilla="pedido", base="IPS"
        )
        nombres = {fila["evento"] for fila in eventos}
        self.assertIn("FILA_EXPORTADA", nombres)
        self.assertIn("HTML_GENERADO", nombres)
        self.assertTrue(all(fila["usuario"] == "Sesion de prueba" for fila in eventos))
        self.assertTrue(all(fila["registro_id"] in ("", "18") for fila in eventos))
        resumen = self.gestor.resumen_auditoria(eventos)
        self.assertEqual(resumen["total_eventos"], len(eventos))

    def test_consulta_si_un_registro_ya_fue_exportado(self):
        self.assertFalse(self.gestor.registro_exportado("IPS", "18"))
        self.gestor.agregar(
            "IPS", "18", {"denominacion": "Perez Juan"}, nombre_nuevo="pedido"
        )
        self.assertTrue(self.gestor.registro_exportado("IPS", "18"))
        self.assertFalse(self.gestor.registro_exportado("IPS", "19"))

    def test_migra_extension_sqlite3_sin_borrar_origen(self):
        self.gestor.agregar(
            "IPS", "21", {"denominacion": "Conservar"}, nombre_nuevo="anterior"
        )
        ruta_anterior = self.carpeta / "planillas_impresion.sqlite3"
        ruta_nueva = self.carpeta / "planillas_impresion.db"
        shutil.copy2(ruta_nueva, ruta_anterior)
        ruta_nueva.unlink()

        gestor_nuevo = self.pi.GestorPlanillas("Nueva sesión", carpeta=self.carpeta)
        listado = gestor_nuevo.listar()
        self.assertEqual(listado[0][1], "anterior")
        self.assertEqual(listado[0][2], 1)
        self.assertTrue(ruta_anterior.is_file())
        self.assertTrue(ruta_nueva.is_file())

    def test_listar_ordena_la_sesion_actual_primero(self):
        self.gestor.agregar(
            "IPS", "1", {"denominacion": "Perez Juan"}, nombre_nuevo="pedido"
        )
        otra_sesion = self.pi.GestorPlanillas("Otra", carpeta=self.carpeta)
        otra_sesion.agregar(
            "MINED", "2", {"nombre": "Lopez"}, nombre_nuevo="pedido viejo"
        )

        listado = self.gestor.listar()
        self.assertEqual(
            [nombre for _, nombre, _, _, _ in listado],
            ["pedido", "pedido viejo"],
        )
        self.assertIn("sesión actual", self.gestor.etiqueta(listado[0]))
        self.assertIn("Otra", self.gestor.etiqueta(listado[1]))

    def test_migra_las_planillas_de_la_base_anterior(self):
        vieja = self.app / "database" / "planillas_impresion.sqlite3"
        with sqlite3.connect(vieja) as conn:
            conn.executescript("""
                CREATE TABLE planillas (
                    id INTEGER PRIMARY KEY,
                    nombre TEXT NOT NULL,
                    creada_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE exportaciones (
                    id INTEGER PRIMARY KEY,
                    planilla_id INTEGER NOT NULL,
                    sesion_id TEXT NOT NULL,
                    nombre_sesion TEXT NOT NULL,
                    base TEXT NOT NULL,
                    registro_id TEXT NOT NULL,
                    datos TEXT NOT NULL,
                    exportada_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
            """)
            conn.execute("INSERT INTO planillas(nombre) VALUES ('pedido 01122026')")
            conn.execute(
                "INSERT INTO exportaciones(planilla_id, sesion_id, nombre_sesion, "
                "base, registro_id, datos) VALUES (1, 'abc', 'Fabio', 'IPS', '9', ?)",
                (json.dumps({"denominacion": "ZARACHO"}),),
            )

        listado = self.gestor.listar()
        self.assertEqual(len(listado), 1)
        self.assertEqual(listado[0][1], "pedido 01122026")
        self.assertEqual(listado[0][2], 1)
        self.assertIn("ZARACHO", self.gestor.html_imprimible(listado[0][0]))


if __name__ == "__main__":
    unittest.main()
