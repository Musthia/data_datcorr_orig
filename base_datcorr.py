# inicio_sesion.py

from PySide6.QtWidgets import QMainWindow, QMessageBox, QApplication
from PySide6.QtGui import QIcon
import sqlite3
import os
import sys
import logging
from database.conexion import get_conn

# En producción (--onefile), agregar la carpeta del exe a sys.path
# para que las plantillas creadas en runtime se puedan importar
if getattr(sys, 'frozen', False):
    _exe_dir = os.path.dirname(sys.executable)
    if _exe_dir not in sys.path:
        sys.path.insert(0, _exe_dir)

# UI
from ui.inicio_sesion_ui import Ui_MainWindow

# Ventana principal
from ventana_principal import VentanaPrincipal

# Tema claro por defecto
from ui.theme import aplicar_tema_app, aplicar_tema_dark, aplicar_tema_light

# Utilidades (rutas de recursos empaquetados)
from utils import ruta_recurso, ruta_user_db, migrar_si_necesario, RecursoExternoError, obtener_ruta_bases, ruta_base_appdata

def configurar_logging():
    nivel = logging.DEBUG  # en producción podés cambiar a INFO

    logging.basicConfig(
        level=nivel,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
        ]
    )

    logging.debug("Logging inicializado")

configurar_logging()
# Los recursos productivos son externos. Nunca se crean ni se migran al arrancar.
# La validación visual se realiza después de crear QApplication.

# Corregir atributos de recursos existentes, sin crear carpetas ni bases.
try:
    from utils import asegurar_permisos_bases as _fix_perm
    _fix_perm()
except Exception as e:
    logging.warning(f"Corrección permisos bases_g falló: {e}")

def iniciar_aplicacion_principal(*args, **kwargs):
    ventana = VentanaPrincipal(*args, **kwargs)
    ventana.show()
    return ventana

class InicioSesion(QMainWindow):
    def __init__(self):
        super().__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.ventana_principal = None  # ← Referencia guardada

        # Tema claro por defecto
        aplicar_tema_light(self)
        try:
            from ui.fondo_manager import aplicar_fondo_efecto_actual
            aplicar_fondo_efecto_actual(self)
        except Exception:
            pass

        # Configurar icono y fondo
        self.setWindowIcon(QIcon(ruta_recurso("img/Datcorr.ico")))
       # self.ui.imagen_fondo.setPixmap(QPixmap("img/fondo_login.png"))
        #self.ui.imagen_fondo.setScaledContents(True)

        # Conectar botón de login
        self.ui.boton_iniciar_sesion.clicked.connect(self.validar_login)        

    def validar_login(self):
        import bcrypt
        from config.settings import MASTER_USERNAME, MASTER_PASSWORD_HASH
        
        self.ui.entry_usuario.setFocus()
        usuario = self.ui.entry_usuario.text()
        contrasena = self.ui.entry_contrasena.text()
    
        # Ruta APPDATA + WAL via get_conn (fail-closed)
        db_path = str(ruta_user_db())
        with get_conn(db_path) as conn:
            cursor = conn.cursor()
    
            # Verificar contra hash de maestro desde config
            try:
                if (usuario == MASTER_USERNAME and MASTER_PASSWORD_HASH and
                    bcrypt.checkpw(contrasena.encode("utf-8"), MASTER_PASSWORD_HASH.encode("utf-8"))):
                    cursor.execute(
                        "SELECT 1 FROM Usuarios_database WHERE usuario = ?", (usuario,)
                    )
                    if not cursor.fetchone():
                        hashed = bcrypt.hashpw(contrasena.encode("utf-8"), bcrypt.gensalt())
                        cursor.execute(
                            "INSERT INTO Usuarios_database (nombre, apellido, usuario, contrasena, rol, nivel_de_seguridad) "
                            "VALUES (?, ?, ?, ?, ?, ?)",
                            ("Admin", "Sistema", usuario, hashed.decode("utf-8"), "superadmin", None)
                        )
                        conn.commit()
                    from controller.auditoria_movimientos import set_current_user
                    set_current_user(usuario)
                    self.hide()
                    self.ventana_principal = iniciar_aplicacion_principal(nivel_de_seguridad="master", nombre_usuario=usuario, rol="superadmin")
                    return
            except Exception as e:
                logging.warning(f"Error verificando maestro: {e}")
    
            # Usuarios regulares: verificar hash desde DB
            cursor.execute(
                "SELECT nombre, rol, nivel_de_seguridad, contrasena FROM Usuarios_database WHERE usuario = ?",
                (usuario,)
            )
            resultado = cursor.fetchone()
    
            if resultado:
                nombre_usuario, rol, nivel_de_seguridad, stored_hash = resultado
                try:
                    if stored_hash and bcrypt.checkpw(contrasena.encode("utf-8"), stored_hash.encode("utf-8")):
                        QMessageBox.information(
                            self,
                            "Inicio de Sesión",
                            f"Inicio de sesión exitoso. Rol: {rol}, Nivel de Seguridad: {nivel_de_seguridad}"
                        )
                        from controller.auditoria_movimientos import set_current_user
                        set_current_user(usuario)
                        self.hide()
                        self.ventana_principal = iniciar_aplicacion_principal(nivel_de_seguridad, nombre_usuario, rol)
                    else:
                        QMessageBox.critical(self, "Error", "Credenciales incorrectas.")
                except Exception as e:
                    logging.error(f"Error verificando contraseña: {e}")
                    QMessageBox.critical(self, "Error", "Error al verificar credenciales.")
            else:
                QMessageBox.critical(self, "Error", "Credenciales incorrectas.")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    aplicar_tema_app(app)
    try:
        migrar_si_necesario()
        from controller.migracion_auditoria import migrar_bases_auditoria
        resultados_migracion = migrar_bases_auditoria(obtener_ruta_bases(), crear_backup=True, carpeta_respaldos=ruta_base_appdata() / 'backups_bases')
        for resultado in resultados_migracion:
            logging.info("Migración auditoría: %s", resultado)
    except RecursoExternoError as e:
        logging.error(str(e))
        QMessageBox.critical(
            None,
            "Recurso externo faltante o dañado",
            f"{e}\n\nLa aplicación no crea bases de datos ni recursos. "
            "Agréguelos manualmente junto al ejecutable según GUIA_RECURSOS.txt."
        )
        sys.exit(2)
    ventana = InicioSesion()
    ventana.show()
    sys.exit(app.exec())
