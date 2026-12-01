# inicio_sesion.py

from PySide6.QtWidgets import QMainWindow, QMessageBox, QApplication
from PySide6.QtGui import QIcon
import sqlite3
import os
import sys
import logging
import threading
from database.conexion import get_conn

# En producción (--onefile), agregar la carpeta del exe a sys.path
# para que las plantillas creadas en runtime se puedan importar
if getattr(sys, 'frozen', False):
    # El código empaquetado va primero: el directorio de producción puede
    # contener .py antiguos que, si preceden, reemplazan DAO y plantillas
    # corregidos (por ejemplo, el que no guarda el nombre en "registro").
    _exe_dir = os.path.dirname(sys.executable)
    if _exe_dir not in sys.path:
        sys.path.append(_exe_dir)

# UI
from ui.inicio_sesion_ui import Ui_MainWindow

# Tema claro por defecto
from ui.theme import aplicar_tema_app, aplicar_tema_dark, aplicar_tema_light

# Utilidades (rutas de recursos empaquetados)
from utils import ruta_recurso, ruta_user_db, migrar_si_necesario, RecursoExternoError, obtener_ruta_bases, ruta_base_appdata


def configurar_logging():
    # INFO por defecto: el modo DEBUG llenaba la consola y hacía más lento el arranque.
    # Se puede activar con DATCORR_LOG_LEVEL=DEBUG para diagnóstico puntual.
    nivel_txt = os.environ.get("DATCORR_LOG_LEVEL", "INFO").upper()
    nivel = logging.getLevelName(nivel_txt)
    if not isinstance(nivel, int):
        nivel = logging.INFO

    logging.basicConfig(
        level=nivel,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
        ]
    )
    logging.info("Logging inicializado (nivel=%s)", logging.getLevelName(nivel))


configurar_logging()


_migrador_auditoria = None


def _limpiar_migrador():
    global _migrador_auditoria
    _migrador_auditoria = None


class _MigradorAuditoria(threading.Thread):
    """Migra las bases en segundo plano para no retrasar la ventana de sesión.

    Es daemon: si el usuario cierra la app durante un respaldo por red, el
    proceso no queda esperando a que termine la copia.
    """

    def __init__(self, carpeta, carpeta_respaldos):
        super().__init__(daemon=True, name="datcorr-migracion-auditoria")
        self.carpeta = str(carpeta)
        self.carpeta_respaldos = str(carpeta_respaldos)

    def run(self):
        try:
            # Los permisos se corrigen una sola vez, fuera del hilo de la interfaz.
            from utils import asegurar_permisos_bases
            asegurar_permisos_bases()

            from controller.migracion_auditoria import migrar_bases_auditoria
            resultados = migrar_bases_auditoria(
                self.carpeta,
                crear_backup=True,
                carpeta_respaldos=self.carpeta_respaldos,
            )
        except Exception as exc:
            logging.exception("Migración de auditoría en segundo plano falló")
            resultados = [{
                'ruta': self.carpeta,
                'estado': 'error',
                'backup': None,
                'detalle': str(exc),
            }]
        try:
            _registrar_resultados_migracion(resultados)
        finally:
            _limpiar_migrador()


def _registrar_resultados_migracion(resultados):
    # El detalle por base queda en DEBUG; en INFO sólo se informa el resumen.
    for resultado in resultados:
        logging.debug("Migración auditoría: %s", resultado)
    actualizadas = sum(1 for r in resultados if r.get('estado') == 'actualizada')
    errores = sum(1 for r in resultados if r.get('estado') == 'error')
    logging.info(
        "Migración auditoría finalizada: %d bases, %d actualizadas, %d errores",
        len(resultados), actualizadas, errores,
    )


def programar_migracion_auditoria():
    """Arranca la migración después de mostrar el login; no bloquea la interfaz."""
    global _migrador_auditoria
    if _migrador_auditoria is not None:
        return

    _migrador_auditoria = _MigradorAuditoria(
        obtener_ruta_bases(asegurar_permisos=False),
        ruta_base_appdata() / 'backups_bases',
    )
    _migrador_auditoria.start()


def iniciar_aplicacion_principal(*args, **kwargs):
    # Import diferido: VentanaPrincipal arrastra muchos módulos y retrasaba el login.
    from ventana_principal import VentanaPrincipal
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

    def _registrar_sesion(self, nombre_sesion):
        """Audita el inicio antes de abrir la ventana principal (fail-closed)."""
        from controller.sesion_usuario import iniciar_sesion
        try:
            iniciar_sesion(nombre_sesion)
        except Exception as exc:
            logging.exception("No se pudo registrar la auditoría de la sesión")
            QMessageBox.critical(
                self,
                "Error de auditoría",
                f"No se pudo registrar el inicio de sesión:\n{exc}",
            )
            return False
        return True

    def validar_login(self):
        import bcrypt
        from config.settings import MASTER_USERNAME, MASTER_PASSWORD_HASH
        from controller.sesion_usuario import solicitar_nombre

        # El nombre de sesión es obligatorio: sin él no se intenta siquiera la
        # autenticación. Viene de entry_usuario_sesion, no del usuario de la DB.
        nombre_sesion = solicitar_nombre(self.ui.entry_usuario_sesion, self)
        if nombre_sesion is None:
            return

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
                    if not self._registrar_sesion(nombre_sesion):
                        return
                    self.hide()
                    self.ventana_principal = iniciar_aplicacion_principal(
                        nivel_de_seguridad="master",
                        nombre_usuario=usuario,
                        rol="superadmin",
                        nombre_sesion=nombre_sesion,
                    )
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
                        if not self._registrar_sesion(nombre_sesion):
                            return
                        self.hide()
                        self.ventana_principal = iniciar_aplicacion_principal(
                            nivel_de_seguridad,
                            nombre_usuario,
                            rol,
                            nombre_sesion=nombre_sesion,
                        )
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
        # Validación rápida de recursos externos (sin quick_check ni escaneo de bases).
        migrar_si_necesario()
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
    # La auditoría se migra en segundo plano: la sesión ya es usable.
    programar_migracion_auditoria()
    sys.exit(app.exec())
