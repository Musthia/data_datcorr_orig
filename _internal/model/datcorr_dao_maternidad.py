import sqlite3
from database.conexion import get_conn
import os

# model/datcorr_dao_maternidad.py

class DatcorrDAO:

    def __init__(self, ruta_db):
        self.ruta_db = ruta_db

    def insertar(
        self,
         caja,
         estado,
         caratula,
         expediente,
         ingreso,
         egreso,
         observaciones,
        denominacion,       
        documento,
        fecha       
    ):
        with get_conn(self.ruta_db) as conn:
            cursor = conn.cursor()

            cursor.execute("""
            INSERT INTO Datcorr_database (
                caja,
                 estado,
                 caratula,
                 expediente,
                 ingreso,
                 egreso,
                 observaciones,
                denominacion,       
                documento,
                fecha ,
                registro
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now','localtime'))
            """, (
                caja,
                 estado,
                 caratula,
                 expediente,
                 ingreso,
                 egreso,
                 observaciones,
                denominacion,       
                documento,
                fecha 
            ))

            conn.commit()
            id_insertado = cursor.lastrowid  # ✅ CLAVE


        return id_insertado
    
    def actualizar(self, id_registro, columna, valor):
        # whitelist anti-SQL injection
        if columna not in {"caja", "caratula", "denominacion", "documento", "egreso", "estado", "expediente", "fecha", "id_Datcorr_database", "id_datcorr_database", "ingreso", "observaciones", "registro"}:
            raise ValueError(f"Columna no permitida: {columna}")
        with get_conn(self.ruta_db) as conn:
            cursor = conn.cursor()
    
            query = f"""
            UPDATE Datcorr_database
            SET {columna} = ?
            WHERE id_Datcorr_database = ?
            """
    
            cursor.execute(query, (valor, id_registro))
            conn.commit()

    def eliminar(self, id_registro):
        with get_conn(self.ruta_db) as conn:
            cursor = conn.cursor()
    
            cursor.execute(
            "DELETE FROM Datcorr_database WHERE id_datcorr_database = ?",
            (id_registro,)
            )
    
            conn.commit()