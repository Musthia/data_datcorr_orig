# migrate_passwords.py
"""
Migracion de contraseñas de texto plano a hashes bcrypt.
Ejecutar UNA SOLA VEZ antes de desplegar el nuevo código.
"""
import sqlite3
from database.conexion import get_conn
import bcrypt
import os
import shutil

db_path = os.path.join("database", "User_data.db")
if not os.path.exists(db_path):
    print(f"ERROR: No se encontro {db_path}")
    exit(1)

# Backup antes de migrar
backup_path = db_path + ".bak"
shutil.copy2(db_path, backup_path)
print(f"Backup creado: {backup_path}")

with get_conn(db_path) as conn:
    cur = conn.cursor()

    # Verificar si ya tiene hashes
    cur.execute("PRAGMA table_info(Usuarios_database)")
    cols = [c[1] for c in cur.fetchall()]
    if "contrasena_hash" in cols:
    print("Migracion ya realizada (columna contrasena_hash existe)")
    exit(0)

# Paso 1: Agregar columna temporal
cur.execute("ALTER TABLE Usuarios_database ADD COLUMN contrasena_hash TEXT")
print("Columna contrasena_hash agregada")

# Paso 2: Hashear contraseñas existentes
cur.execute("SELECT id_Usuarios_database, contrasena FROM Usuarios_database")
rows = cur.fetchall()
migrated = 0
for row_id, plaintext in rows:
    if plaintext:
        hashed = bcrypt.hashpw(plaintext.encode("utf-8"), bcrypt.gensalt())
        cur.execute(
            "UPDATE Usuarios_database SET contrasena_hash = ? WHERE id_Usuarios_database = ?",
            (hashed.decode("utf-8"), row_id)
        )
        migrated += 1
        print(f"  Migrado usuario id={row_id}")

conn.commit()

# Paso 3: Recrear tabla con hashes en columna contrasena
cur.execute("""
    CREATE TABLE Usuarios_database_new(
        id_Usuarios_database INTEGER PRIMARY KEY,
        nombre TEXT,
        apellido TEXT,
        usuario TEXT UNIQUE,
        contrasena TEXT,
        rol TEXT,
        nivel_de_seguridad TEXT,
        registro DATETIME DEFAULT CURRENT_TIMESTAMP
    )
""")
cur.execute("""
    INSERT INTO Usuarios_database_new
    SELECT id_Usuarios_database, nombre, apellido, usuario,
           contrasena_hash, rol, nivel_de_seguridad, registro
    FROM Usuarios_database
""")
cur.execute("DROP TABLE Usuarios_database")
cur.execute("ALTER TABLE Usuarios_database_new RENAME TO Usuarios_database")

conn.commit()
conn.close()

print(f"\nMigracion completa: {migrated} usuarios migrados a bcrypt")
print("El backup esta en:", backup_path)