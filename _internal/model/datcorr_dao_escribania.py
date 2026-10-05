import sqlite3
from database.conexion import get_conn
import os

# model/datcorr_dao_escribania.py

class DatcorrDAO:    

    def __init__(self, ruta_db):
        self.ruta_db = ruta_db

    def insertar(
        self,
        paquete,
        legajo, 
        nombre_apellido, 
        timbrado_fiscal,
        localidad, 
        estado,     
        egreso,
        observaciones        
        
    ):
        with get_conn(self.ruta_db) as conn:
            cursor = conn.cursor()

            cursor.execute("""
            INSERT INTO Datcorr_database (
                paquete,
                legajo, 
                nombre_apellido, 
                timbrado_fiscal,
                localidad, 
                estado,     
                egreso,
                observaciones,
                registro
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now','localtime'))
            """, (
            paquete,
            legajo,
            nombre_apellido,
            timbrado_fiscal,
            localidad,
            estado,
            egreso,
            observaciones
            ))

            conn.commit()
            id_insertado = cursor.lastrowid  # ✅ CLAVE


        return id_insertado
    
    def actualizar(self, id_registro, columna, valor):
        # whitelist anti-SQL injection
        if columna not in {"egreso", "estado", "id_Datcorr_database", "id_datcorr_database", "legajo", "localidad", "nombre_apellido", "observaciones", "paquete", "registro", "timbrado_fiscal"}:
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