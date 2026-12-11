from controller import auditoria_actividad as audit
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace


def test_registra_consulta_y_filtra_eventos(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "ruta_auditoria", lambda: tmp_path / "actividad.db")
    audit.registrar_evento("BUSQUEDA", usuario="Ana", base="IPS")
    audit.registrar_evento("EDICION", usuario="Luis", base="DPEC")

    filas = audit.consultar_eventos(usuario="Ana", base="IPS")
    assert len(filas) == 1
    assert filas[0]["accion"] == "BUSQUEDA"
    assert filas[0]["usuario"] == "Ana"


def test_instrumenta_mutaciones_dao_con_datos_reales(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "ruta_auditoria", lambda: tmp_path / "actividad.db")

    class DAO:
        def insertar(self, dato):
            return 14

        def actualizar(self, registro_id, campo, valor):
            return True

        def eliminar(self, registro_id):
            return True

    dao = DAO()
    audit.instrumentar_dao(dao, "IPS")
    assert dao.insertar("secreto") == 14
    assert dao.actualizar(14, "nombre", "dato privado")
    assert dao.eliminar(14)

    filas = audit.consultar_eventos()
    assert [fila["accion"] for fila in reversed(filas)] == [
        "ALTA", "EDICION", "ELIMINACION"
    ]
    assert [fila["registro_id"] for fila in reversed(filas)] == ["14", "14", "14"]
    assert [fila["detalle"] for fila in reversed(filas)] == [
        "dato=secreto", "nombre=dato privado", "registro_id=14"
    ]


def test_detalle_dao_kwargs_y_datos_reservados(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "ruta_auditoria", lambda: tmp_path / "actividad.db")

    class DAO:
        def insertar(self, nombre, contrasena, imagen):
            return 5

        def actualizar(self, id_registro, columna, valor):
            return None

        def eliminar(self, id_registro):
            raise ValueError("no se eliminó")

    dao = DAO()
    audit.instrumentar_dao(dao, "IPS")
    dao.insertar(nombre="Ana", contrasena="clave privada", imagen=b"\x00\x01")
    dao.actualizar(id_registro=5, columna="estado", valor="Activo")
    try:
        dao.eliminar(5)
    except ValueError:
        pass

    filas = list(reversed(audit.consultar_eventos()))
    assert [fila["detalle"] for fila in filas] == [
        "nombre=Ana; contrasena=[reservado]; imagen=[datos binarios: 2 bytes]",
        "estado=Activo",
    ]
    assert [fila["registro_id"] for fila in filas] == ["5", "5"]


def test_instrumentacion_repetida_y_nuevas_plantillas(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "ruta_auditoria", lambda: tmp_path / "actividad.db")

    class DAO:
        def insertar(self, valor):
            return valor

    for base in ("IPS", "DPEC"):
        dao = DAO()
        audit.instrumentar_dao(dao, base)
        audit.instrumentar_dao(dao, base)
        dao.insertar(1)
        dao.insertar(2)

    filas = list(reversed(audit.consultar_eventos()))
    assert [(fila["base"], fila["registro_id"]) for fila in filas] == [
        ("IPS", "1"), ("IPS", "2"), ("DPEC", "1"), ("DPEC", "2")
    ]


def test_sesiones_concurrentes_no_pierden_eventos(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "ruta_auditoria", lambda: tmp_path / "actividad.db")

    def sesion(usuario):
        for numero in range(12):
            audit.registrar_evento(
                "EDICION", usuario=usuario, base="IPS", registro_id=numero
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(sesion, ("Ana", "Luis")))

    filas = audit.consultar_eventos()
    assert len(filas) == 24
    assert {usuario: sum(f["usuario"] == usuario for f in filas)
            for usuario in ("Ana", "Luis")} == {"Ana": 12, "Luis": 12}


def test_auditoria_actividad_se_separa_de_estadisticas(monkeypatch):
    from PySide6.QtWidgets import QApplication, QTabWidget, QWidget
    from controller.dialogo_estadisticas import DialogoEstadisticas
    from controller.dialogo_auditoria_actividad import DialogoAuditoriaActividad

    app = QApplication.instance() or QApplication([])
    tabs = QTabWidget()
    movimiento, reportes, actividad = QWidget(), QWidget(), QWidget()
    tabs.addTab(movimiento, "Auditoría de movimientos")
    tabs.addTab(reportes, "Reportes de verificados")
    tabs.addTab(actividad, "Tab temporal")
    dialogo = SimpleNamespace(
        tabs=tabs,
        _tab_auditoria=movimiento,
        _tab_verificados=reportes,
        _cargar_campos_busqueda=lambda base: None,
    )

    DialogoEstadisticas._limpiar_tabs(dialogo)
    DialogoEstadisticas._restaurar_tabs_fijas(dialogo, "IPS")
    assert tabs.count() == 2
    assert tabs.indexOf(actividad) == -1

    monkeypatch.setattr(audit, "consultar_eventos", lambda **kwargs: [])
    ventana = DialogoAuditoriaActividad()
    assert ventana.windowTitle() == "Auditoría de actividad"
    assert ventana.tabla.columnCount() == 8
    assert ventana.tabla.rowCount() == 0
