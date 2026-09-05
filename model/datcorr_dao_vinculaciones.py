import sqlite3
import os

class DatcorrDAO:

    def __init__(self, ruta_db):
        self.ruta_db = ruta_db

    def insertar(self, 
                 n_cuenta, 
                 denominacion, 
                 cuil_cuit, 
                 n_lote, 
                 id_cliente, 
                 caja):
        conn = sqlite3.connect(self.ruta_db)
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO Datcorr_database (
                n_cuenta, 
                denominacion, 
                cuil_cuit, 
                n_lote, 
                id_cliente, 
                caja, 
                registro
            )
            VALUES (?, ?, ?, ?, ?, ?, datetime('now','localtime'))
        """, (
            n_cuenta,             
            denominacion,             
            cuil_cuit,             
            n_lote,             
            id_cliente,             
            caja
        ))     

        conn.commit()
        id_insertado = cursor.lastrowid
        return id_insertado
        conn.close()

    def actualizar(self, id_registro, columna, valor):
        conn = sqlite3.connect(self.ruta_db)
        cursor = conn.cursor()
        cursor.execute(
            f"UPDATE Datcorr_database SET {columna} = ? WHERE id_Datcorr_database = ?",
            (valor, id_registro)
        )
        conn.commit()
        conn.close()

    def eliminar(self, id_registro):
        conn = sqlite3.connect(self.ruta_db)
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM Datcorr_database WHERE id_datcorr_database = ?",
            (id_registro,)
        )
        conn.commit()
        conn.close()

    def obtener_todos(self):
        conn = sqlite3.connect(self.ruta_db)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM Datcorr_database ORDER BY id_Datcorr_database")
        columnas = [desc[0] for desc in cursor.description]
        resultados = [dict(zip(columnas, row)) for row in cursor.fetchall()]
        conn.close()
        return resultados
