import sqlite3
from database.conexion import get_conn
import os

# model/datcorr_dao_iGPJ_LISTADO_NUEVO.py

class DatcorrDAO:
    

    def __init__(self, ruta_db):
        self.ruta_db = ruta_db

    def insertar(
        self,
        carpetas,
        caja,
        observacion,
        prefijo,
        legajo,
        localidad,
        entidad,
        anio,
        expediente,
        documento,
        estado, 
        ingreso,  
        egreso   
    ):
        with get_conn(self.ruta_db) as conn:
            cursor = conn.cursor()

            cursor.execute("""
            INSERT INTO Datcorr_database (
                carpetas,
                caja,
                observacion,
                prefijo,
                legajo,
                localidad,
                entidad,
                anio,
                expediente,
                documento,
                estado, 
                ingreso,  
                egreso,        
                registro
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now','localtime'))
            """, (
            carpetas,
            caja,
            observacion,
            prefijo,
            legajo,
            localidad,
            entidad,
            anio,
            expediente,
            documento,
            estado,        
            ingreso,  
            egreso
            ))

            conn.commit()
            id_insertado = cursor.lastrowid  # ✅ CLAVE


        return id_insertado
    
    def actualizar(self, id_registro, columna, valor):
        # whitelist anti-SQL injection
        if columna not in {"anio", "caja", "carpetas", "documento", "egreso", "entidad", "estado", "expediente", "id_Datcorr_database", "id_datcorr_database", "ingreso", "legajo", "localidad", "observacion", "prefijo", "registro"}:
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