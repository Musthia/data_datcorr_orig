import sqlite3
import os
from database.conexion import get_conn_raw

class DatcorrDAO:

    def __init__(self, ruta_db):
        self.ruta_db = ruta_db

    def insertar(self, n_cuenta, denominaciones, cuil_cuit, n_lote, id_cliente, estado, caja):
        conn = get_conn_raw(self.ruta_db)
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO Datcorr_database (
                "n_cuenta", "denominaciones", "cuil_cuit", "n_lote", "id_cliente", "estado", "caja", "registro"
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now','localtime'))
        """, (
            n_cuenta,             denominaciones,             cuil_cuit,             n_lote,             id_cliente,             estado,             caja
        ))

        conn.commit()
        id_insertado = cursor.lastrowid
        conn.close()
        return id_insertado

    def actualizar(self, id_registro, columna, valor):
        conn = get_conn_raw(self.ruta_db)
        cursor = conn.cursor()
        # columna entre comillas para soportar ñ/acentos
        cursor.execute(
            f'UPDATE Datcorr_database SET "{columna}" = ? WHERE "id_Datcorr_database" = ?',
            (valor, id_registro)
        )
        conn.commit()
        conn.close()

    def eliminar(self, id_registro):
        conn = get_conn_raw(self.ruta_db)
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM Datcorr_database WHERE id_datcorr_database = ?",
            (id_registro,)
        )
        conn.commit()
        conn.close()

    def obtener_todos(self):
        conn = get_conn_raw(self.ruta_db)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM Datcorr_database ORDER BY id_Datcorr_database")
        columnas = [desc[0] for desc in cursor.description]
        resultados = [dict(zip(columnas, row)) for row in cursor.fetchall()]
        conn.close()
        return resultados
