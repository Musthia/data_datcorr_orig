from controller import auditoria_actividad as audit


def test_registra_consulta_y_filtra_eventos(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "ruta_auditoria", lambda: tmp_path / "actividad.db")
    audit.registrar_evento("BUSQUEDA", usuario="Ana", base="IPS")
    audit.registrar_evento("EDICION", usuario="Luis", base="DPEC")

    filas = audit.consultar_eventos(usuario="Ana", base="IPS")
    assert len(filas) == 1
    assert filas[0]["accion"] == "BUSQUEDA"
    assert filas[0]["usuario"] == "Ana"


def test_instrumenta_mutaciones_dao_sin_datos_de_campos(tmp_path, monkeypatch):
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
    assert all("secreto" not in str(fila) and "privado" not in str(fila)
               for fila in filas)
