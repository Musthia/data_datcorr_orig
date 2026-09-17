import sqlite3
from database.conexion import get_conn
import os

class DatcorrDAO:

    def __init__(self, ruta_db):
        self.ruta_db = ruta_db

    def insertar(self, ubicacion, n_caja_cliente, cliente, observaciones, estado, egreso):
        with get_conn(self.ruta_db) as conn:
            cursor = conn.cursor()

            cursor.execute("""
            INSERT INTO Datcorr_database (
                "ubicacion", "n_caja_cliente", "cliente", "observaciones", "estado", "egreso", "registro"
            )
            VALUES (?, ?, ?, ?, ?, ?, datetime('now','localtime'))
            """, (
            ubicacion,             n_caja_cliente,             cliente,             observaciones,             estado,             egreso
            ))

            conn.commit()
            id_insertado = cursor.lastrowid
        return id_insertado

    def actualizar(self, id_registro, columna, valor):
        # whitelist anti-SQL injection
        if columna not in {"cliente", "egreso", "estado", "id_Datcorr_database", "id_datcorr_database", "n_caja_cliente", "observaciones", "registro", "ubicacion"}:
            raise ValueError(f"Columna no permitida: {columna}")
        with get_conn(self.ruta_db) as conn:
            cursor = conn.cursor()
            # columna entre comillas para soportar ñ/acentos
            cursor.execute(
            f'UPDATE Datcorr_database SET "{columna}" = ? WHERE "id_Datcorr_database" = ?',
            (valor, id_registro)
            )
            conn.commit()

    def eliminar(self, id_registro):
        with get_conn(self.ruta_db) as conn:
            cursor = conn.cursor()
            cursor.execute(
            "DELETE FROM Datcorr_database WHERE id_datcorr_database = ?",
            (id_registro,)
            )
            conn.commit()

    def obtener_todos(self):
        with get_conn(self.ruta_db) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM Datcorr_database ORDER BY id_Datcorr_database")
            columnas = [desc[0] for desc in cursor.description]
            resultados = [dict(zip(columnas, row)) for row in cursor.fetchall()]
        return resultados