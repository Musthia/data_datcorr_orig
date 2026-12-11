# =========================
# UI principal (Qt Designer)
# =========================
from ui.AplicacionPrincipal_ui import Ui_MainWindow

from shiboken6 import isValid

# =========================
# PySide6 - Widgets
# =========================
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QDialog,
    QLabel,
    QLineEdit,
    QComboBox,
    QPushButton,
    QFormLayout,
    QFileDialog,
    QMessageBox,
    QInputDialog,
    QTreeView,
    QTableView,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QMenu,
    QWidgetAction,
    QStyledItemDelegate,
    QStyle,
    QSizePolicy,
    QProgressBar,
)

# =========================
# PySide6 - Core
# =========================
from PySide6.QtCore import (
    Qt,
    QRect,
    QPoint,
    Signal,
    QThread,
    QSortFilterProxyModel,
    QUrl,
)

# =========================
# PySide6 - Gui
# =========================
from PySide6.QtGui import (
    QIcon,
    QAction,
    QColor,
    QCursor,
    QDesktopServices,
    QStandardItemModel,
    QStandardItem,
)

# =========================
# Controladores / Proyecto
# =========================
from controller.selector_bases import SelectorBasesDialog
from controller.cargador_plantillas import cargar_plantilla
from controller.gestionador_backups import GestorBackups


class _VerificadorAuditoriaWorker(QThread):
    terminado = Signal(object)
    fallido = Signal(str)

    def run(self):
        try:
            from controller.migracion_auditoria import migrar_bases_auditoria
            from utils import obtener_ruta_bases, ruta_base_appdata

            resultados = migrar_bases_auditoria(
                obtener_ruta_bases(asegurar_permisos=False),
                crear_backup=True,
                carpeta_respaldos=ruta_base_appdata() / "backups_bases",
            )
            self.terminado.emit(resultados)
        except Exception as exc:
            self.fallido.emit(str(exc))


from ui.styles import (
    style_dialog_dark, style_dialog_light,
    style_pushbutton_dark, style_pushbutton_light,
    style_combobox_dark, style_combobox_light,
)

from ui.theme import aplicar_tema_dark, aplicar_tema_light
from ui.estilos_principal import aplicar_estilos_principal
from ui.fondo_manager import aplicar_fondo_efecto_actual

def _es_claro():
    try:
        from ui.theme import _obtener_tema
        return _obtener_tema() == "light"
    except Exception:
        return False

def _push_style():
    return style_pushbutton_light() if _es_claro() else style_pushbutton_dark()

def _combo_style():
    return style_combobox_light() if _es_claro() else style_combobox_dark()

def _dialog_style():
    return style_dialog_light() if _es_claro() else style_dialog_dark()

from utils import obtener_ruta_bases, ruta_recurso, ruta_user_db
from planillas_impresion import GestorPlanillas

# =========================
# Librerías estándar
# =========================
import os
import sys
import json
import sqlite3
from database.conexion import get_conn, get_conn_raw
import subprocess
import logging
import importlib


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RUNTIME_DIR = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else BASE_DIR
LAUNCHER_DATA = os.path.join(RUNTIME_DIR, "launcher_data.json")

#DEBUG = True  # <- Poner False cuando ya esté todo ok
EXTENSIONES_SQLITE = (".db", ".sqlite", ".sqlite3")

def asegurar_carpeta_bases():
    ruta = obtener_ruta_bases()
    if not os.path.exists(ruta):
        os.makedirs(ruta)
    return ruta

def listar_bases_sin_extension():
    """
    Devuelve una lista con los nombres de bases sin extensión.
    """
    ruta = asegurar_carpeta_bases()
    bases = []
    for archivo in os.listdir(ruta):
        nombre, ext = os.path.splitext(archivo)
        if ext.lower() in EXTENSIONES_SQLITE:
            bases.append(nombre)
    return bases

from PySide6.QtCore import QPropertyAnimation, QEasingCurve, QParallelAnimationGroup

class WidgetColapsable(QWidget):
    """
    Contenedor personalizado que expande y colapsa su contenido
    mediante una animación fluida de su propiedad 'maximumHeight'.
    """
    def __init__(self, titulo="Opciones Periódicas", parent=None):
        super().__init__(parent)
        self.titulo = titulo
        
        # Layout principal vertical
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(5)

        # Botón disparador (El que hace el clic)
        self.toggle_button = QPushButton(f"▼ {titulo}")
        self.toggle_button.setCheckable(True)
        self.toggle_button.setChecked(False)
        self.toggle_button.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        
        # Contenedor interno para los botones reales
        self.content_area = QWidget()
        self.content_layout = QVBoxLayout(self.content_area)
        self.content_layout.setContentsMargins(5, 5, 5, 5)
        self.content_layout.setSpacing(6)
        
        # Añadir al layout principal
        self.main_layout.addWidget(self.toggle_button)
        self.main_layout.addWidget(self.content_area)

        # Animación
        self.toggle_animation = QPropertyAnimation(self, b"maximumHeight")
        self.toggle_animation.setDuration(300) # Duración en milisegundos
        self.toggle_animation.setEasingCurve(QEasingCurve.InOutQuad)
        self._has_finished_connection = False

        # Conectar la señal de clic
        self.toggle_button.toggled.connect(self.operar_animacion)

        # Estado inicial: Colapsado (Oculto)
        self.content_area.setMaximumHeight(0)
        self.content_area.setVisible(False)
        self.setMaximumHeight(self.toggle_button.sizeHint().height())

    def agregar_widget(self, widget):
        """Método para meter tus botones de PySide6 aquí dentro"""
        self.content_layout.addWidget(widget)

    def operar_animacion(self, expandido):
        # Cambiar flecha del botón
        self.toggle_button.setText(f"▲ {self.titulo}" if expandido else f"▼ {self.titulo}")
        
        # Calcular alturas de destino
        alto_boton = self.toggle_button.sizeHint().height()
        alto_contenido = self.content_layout.sizeHint().height()
        
        alto_inicio = self.height()
        alto_fin = alto_boton + (alto_contenido if expandido else 0)

        if expandido:
            self.content_area.setVisible(True)
            self.content_area.setMaximumHeight(alto_contenido)

        self.toggle_animation.setStartValue(alto_inicio)
        self.toggle_animation.setEndValue(alto_fin)
        
        # Al terminar de ocultar, desactivar visibilidad para que no robe focus/eventos
        if self._has_finished_connection:
            try:
                self.toggle_animation.finished.disconnect()
            except:
                pass
            self._has_finished_connection = False
        if not expandido:
            self.toggle_animation.finished.connect(lambda: self.content_area.setVisible(False))
            self._has_finished_connection = True

        self.toggle_animation.start()


# ----------------------------
# Ventana Principal
# ----------------------------
class VentanaPrincipal(QMainWindow):
    def __init__(self, *args, **kwargs):
        # Compat: aceptar nivel_de_seguridad, nombre_usuario, rol si vienen de base_datcorr.validar_login
        # args puede ser (nivel, nombre, rol) o kwargs con esas claves; se ignoran pero se guardan por compatibilidad
        self.nivel_de_seguridad = kwargs.get("nivel_de_seguridad", args[0] if len(args) >= 1 else None)
        self.nombre_usuario = kwargs.get("nombre_usuario", args[1] if len(args) >= 2 else None)
        self.rol_usuario = kwargs.get("rol", args[2] if len(args) >= 3 else kwargs.get("rol_usuario"))
        super().__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)

        # El nombre viene de entry_usuario_sesion y se muestra junto al título.
        from controller.sesion_usuario import (
            establecer_nombre,
            hay_nombre_sesion,
            nombre_sesion,
            titulo_con_usuario,
        )
        nombre_recibido = kwargs.get("nombre_sesion")
        if nombre_recibido:
            self.nombre_sesion = establecer_nombre(nombre_recibido)
        elif hay_nombre_sesion():
            self.nombre_sesion = nombre_sesion()
        else:
            self.nombre_sesion = ""
        if self.nombre_sesion:
            self.setWindowTitle(titulo_con_usuario(self.windowTitle(), self.nombre_sesion))

        # Tema claro por defecto
        aplicar_tema_light(self)
        # Estilos de la plantilla AplicacionPrincipal.ui (definidos en
        # codigo, no en la .ui): van DESPUES del tema porque los del
        # .ui tienen prioridad y hoy el tema los tapaba. No tocan botones
        # (esos usan _push_style()).
        aplicar_estilos_principal(self.ui, self, claro=_es_claro())
        # Efecto Matrix por defecto (on/off)
        try:
            from ui.fondo_manager import aplicar_fondo_efecto_actual
            aplicar_fondo_efecto_actual(self)
        except Exception:
            pass

        # Base dedicada de planillas (carpeta impresiones); no depende de
        # User_data.db para poder imprimir aunque falle esa validación.
        self.gestor_planillas = GestorPlanillas(self.nombre_sesion)
        self.base_actual = None  # 👈 CLAVE

        self.ui.entry_consultar.textChanged.connect(self.actualizar_resaltado)

        self.ui.combo_bases.currentIndexChanged.connect(
            self.enfocar_entry_busqueda
        )

        self.ui.combo_bases.activated.connect(
            lambda: self.ui.entry_consultar.setFocus()
        )

        # 🔌 CONEXIÓN DEL BOTÓN
        self.ui.pushButton_carga_datos.clicked.connect(
            self.on_pushButton_carga_datos_clicked
        )

        self.colores_columnas = {
            "n_lote": QColor(180, 0, 255, 140),
            #"cuit": QColor(255, 200, 200, 140),
            "hh.cc": QColor(200, 25, 200, 140),
            "expediente": QColor(200, 25, 200, 140),
            "documento": QColor(0, 230, 150, 140),
            "denominacion": QColor(0, 20, 255, 140),
        }

        self.pestanas_consulta = {
            "nombre_base": {
                "widget": QWidget,
                "view": QTableView,
                "model": QStandardItemModel
            }
        }
        
        # Ícono de la ventana
        self.setWindowIcon(QIcon(ruta_recurso("img/datcorr.ico")))

        # Asegurar que exista central widget si el UI no lo define
        if not self.centralWidget():
            widget_central = QWidget()
            self.setCentralWidget(widget_central)

        # Diccionario: base -> (treeview, model, proxy)
        self.pestanas_resultados = {}

        # Conectar búsqueda
        self.ui.entry_consultar.returnPressed.connect(self.buscar_en_base)

        self.ui.pushButton_consulta_bases.clicked.connect(
            self.consultar_base_seleccionada
        )

        self.pestanas_consulta = {}

        # Ruta de base de datos (aún no usada, pero válida)
        self.db_path = "database/User_data.db"

        # cargar bases al iniciar
        self.cargar_bases_en_combo()
        
        self.ruta_aplicaciones = os.path.join(RUNTIME_DIR, "aplicaciones")
        self.launcher_data = self.cargar_launcher_data()

        

        self.ui.tabwidget_resultados_consulta.setTabsClosable(True)
        self.ui.tabwidget_resultados_consulta.tabCloseRequested.connect(
            self.cerrar_pestana_resultado
        )

        self.gestor_backups = GestorBackups(self)

        # ==========================================
        # Configuración de Botones y Contenedor Animado
        # ==========================================
        
        # 1. Botón cotidiano: exportar
        self.ui.pushButton_exportar_a_excel.setStyleSheet(_push_style())
        self.ui.pushButton_exportar_a_excel.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.ui.pushButton_exportar_a_excel.setToolTip("Exportar filas seleccionadas de la pestaña activa a Excel")
        self.ui.pushButton_exportar_a_excel.clicked.connect(self.exportar_a_excel)

        # 2. Crear pushButton_estadisticas si no existe en el UI
        if not hasattr(self.ui, "pushButton_estadisticas"):
            self.ui.pushButton_estadisticas = QPushButton("Estadísticas", self.ui.centralwidget)
            self.ui.pushButton_estadisticas.setObjectName("pushButton_estadisticas")
            self.ui.pushButton_estadisticas.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            self.ui.pushButton_estadisticas.setStyleSheet(_push_style())

        # 3. Grupo colapsable: Herramientas Básicas (carga datos + base datos)
        self.seccion_basica = WidgetColapsable(titulo="Herramientas Básicas", parent=self)
        self.seccion_basica.toggle_button.setStyleSheet(_push_style())

        self.ui.pushButton_carga_datos.setStyleSheet(_push_style())
        self.ui.pushButton_carga_datos.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.ui.pushButton_carga_datos.setToolTip("Iniciar sesión de carga de datos")
        self.seccion_basica.agregar_widget(self.ui.pushButton_carga_datos)

        self.ui.pushButton_consulta_bases.setStyleSheet(_push_style())
        self.ui.pushButton_consulta_bases.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.ui.pushButton_consulta_bases.setToolTip("Consultar base de datos completa")
        self.seccion_basica.agregar_widget(self.ui.pushButton_consulta_bases)

        # Botón Lectura Email (mbox de recursos/, plantilla lectura_email.ui)
        self.ui.pushButton_lectura_email = QPushButton("Lectura Email", self.ui.centralwidget)
        self.ui.pushButton_lectura_email.setObjectName("pushButton_lectura_email")
        self.ui.pushButton_lectura_email.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.ui.pushButton_lectura_email.setStyleSheet(_push_style())
        self.ui.pushButton_lectura_email.setToolTip("Leer email_datcorr.galpon.mbox (carpeta recursos)")
        self.ui.pushButton_lectura_email.clicked.connect(self.abrir_lector_email)
        self.seccion_basica.agregar_widget(self.ui.pushButton_lectura_email)

        self.ui.pushButton_cargar_pdfs_ocr = QPushButton(
            "Cargar PDF para OCR", self.ui.centralwidget
        )
        self.ui.pushButton_cargar_pdfs_ocr.setObjectName(
            "pushButton_cargar_pdfs_ocr"
        )
        self.ui.pushButton_cargar_pdfs_ocr.setCursor(
            QCursor(Qt.CursorShape.PointingHandCursor)
        )
        self.ui.pushButton_cargar_pdfs_ocr.setStyleSheet(_push_style())
        self.ui.pushButton_cargar_pdfs_ocr.setToolTip(
            "Copiar archivos PDF a pdf para consultarlos con la búsqueda OCR"
        )
        self.ui.pushButton_cargar_pdfs_ocr.clicked.connect(self.cargar_pdfs_ocr)
        self.seccion_basica.agregar_widget(self.ui.pushButton_cargar_pdfs_ocr)

        # 4. Grupo colapsable: Herramientas Avanzadas
        self.seccion_periodica = WidgetColapsable(titulo="Herramientas Avanzadas", parent=self)
        self.seccion_periodica.toggle_button.setStyleSheet(_push_style())

        self.seccion_periodica.agregar_widget(self.ui.pushButton_respaldar_bases)
        self.seccion_periodica.agregar_widget(self.ui.pushButton_restaurar_bases)
        self.seccion_periodica.agregar_widget(self.ui.pushButton_estadisticas)

        self.ui.pushButton_auditoria_actividad = QPushButton(
            "Auditoría de actividad", self.ui.centralwidget
        )
        self.ui.pushButton_auditoria_actividad.setObjectName(
            "pushButton_auditoria_actividad"
        )
        self.ui.pushButton_auditoria_actividad.setCursor(
            QCursor(Qt.CursorShape.PointingHandCursor)
        )
        self.ui.pushButton_auditoria_actividad.setStyleSheet(_push_style())
        self.ui.pushButton_auditoria_actividad.setToolTip(
            "Consultar inicios de sesión, búsquedas, cambios y exportaciones"
        )
        self.ui.pushButton_auditoria_actividad.clicked.connect(
            self.abrir_dialogo_auditoria_actividad
        )
        self.seccion_periodica.agregar_widget(
            self.ui.pushButton_auditoria_actividad
        )

        # Crear botón "Crear Plantilla" dinámicamente
        self.ui.pushButton_crea_plantilla = QPushButton("Crear Plantilla", self.ui.centralwidget)
        self.ui.pushButton_crea_plantilla.setObjectName("pushButton_crea_plantilla")
        self.ui.pushButton_crea_plantilla.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.ui.pushButton_crea_plantilla.setStyleSheet(_push_style())
        self.ui.pushButton_crea_plantilla.setToolTip("Crear una nueva plantilla y base de datos")
        self.ui.pushButton_crea_plantilla.clicked.connect(self.abrir_dialogo_crear_plantilla)
        self.seccion_periodica.agregar_widget(self.ui.pushButton_crea_plantilla)

        # Crear botón "Eliminar Plantilla" dinámicamente
        self.ui.pushButton_eliminar_plantilla = QPushButton("Eliminar Plantilla", self.ui.centralwidget)
        self.ui.pushButton_eliminar_plantilla.setObjectName("pushButton_eliminar_plantilla")
        self.ui.pushButton_eliminar_plantilla.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        # Estilo rojo para acción destructiva pero respetando tema
        if _es_claro():
            self.ui.pushButton_eliminar_plantilla.setStyleSheet("QPushButton { background-color: #e8d5d5; color: #8b0000; border: 1px solid #c8a0a0; border-radius: 4px; padding: 6px 12px; font-weight: bold; } QPushButton:hover { background-color: #f0c0c0; }")
        else:
            self.ui.pushButton_eliminar_plantilla.setStyleSheet("QPushButton { background-color: #3a1a1a; color: #ff6b6b; border: 1px solid #8b0000; border-radius: 4px; padding: 6px 12px; font-weight: bold; } QPushButton:hover { background-color: #4a2020; }")
        self.ui.pushButton_eliminar_plantilla.setToolTip("Eliminar plantilla y mover DB a archivados_bd (requiere doble confirmación)")
        self.ui.pushButton_eliminar_plantilla.clicked.connect(self.abrir_dialogo_eliminar_plantilla)
        self.seccion_periodica.agregar_widget(self.ui.pushButton_eliminar_plantilla)

        # Editor estructural: sincroniza esquema SQLite, manifiesto y .ui.
        self.ui.pushButton_editar_plantilla = QPushButton("Editar Plantilla", self.ui.centralwidget)
        self.ui.pushButton_editar_plantilla.setObjectName("pushButton_editar_plantilla")
        self.ui.pushButton_editar_plantilla.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.ui.pushButton_editar_plantilla.setStyleSheet(_push_style())
        self.ui.pushButton_editar_plantilla.setToolTip("Remapear, agregar o eliminar campos y actualizar la plantilla")
        self.ui.pushButton_editar_plantilla.clicked.connect(self.abrir_dialogo_editar_plantilla)
        self.seccion_periodica.agregar_widget(self.ui.pushButton_editar_plantilla)

        self.ui.pushButton_verificar_auditoria = QPushButton(
            "Verificar / reparar auditoría", self.ui.centralwidget
        )
        self.ui.pushButton_verificar_auditoria.setObjectName(
            "pushButton_verificar_auditoria"
        )
        self.ui.pushButton_verificar_auditoria.setCursor(
            QCursor(Qt.CursorShape.PointingHandCursor)
        )
        self.ui.pushButton_verificar_auditoria.setStyleSheet(_push_style())
        self.ui.pushButton_verificar_auditoria.setToolTip(
            "Revisar bases y, si hace falta, instalar la estructura de auditoría. "
            "Se crea una copia antes de instalarla."
        )
        self.ui.pushButton_verificar_auditoria.clicked.connect(
            self.verificar_auditoria_manual
        )
        self.seccion_periodica.agregar_widget(
            self.ui.pushButton_verificar_auditoria
        )

        # Configuración de botones avanzados
        self.ui.pushButton_respaldar_bases.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.ui.pushButton_respaldar_bases.setToolTip("Realizar y programar respaldos de las bases de datos")
        self.ui.pushButton_respaldar_bases.clicked.connect(self.abrir_dialogo_backups)
        self.ui.pushButton_restaurar_bases.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.ui.pushButton_restaurar_bases.setToolTip("Restaurar bases de datos desde un respaldo previo")
        self.ui.pushButton_restaurar_bases.clicked.connect(self.abrir_dialogo_restaurar_backups)
        self.ui.pushButton_estadisticas.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.ui.pushButton_estadisticas.setToolTip("Ver estadísticas y gráficos de las bases de datos")
        self.ui.pushButton_estadisticas.clicked.connect(self.abrir_dialogo_estadisticas)

        # 5. Distribución solicitada: desplegables a la derecha, selector a la izquierda
        #     Nuevo: frame izquierdo fijo que NO se expande con los desplegables
        for sec in (self.seccion_basica, self.seccion_periodica):
            try:
                sec.toggle_button.setStyleSheet(_push_style() + " QPushButton { font-weight: bold; }")
            except Exception:
                pass
            # Evitar que el contenido empuje horizontalmente al expandirse
            try:
                sec.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
                sec.content_area.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
            except Exception:
                pass

        # Limpiar posiciones previas
        for w in [self.seccion_basica, self.seccion_periodica, self.ui.combo_bases,
                  self.ui.mi_data_cons, self.ui.entry_consultar, self.ui.pushButton_exportar_a_excel]:
            try:
                self.ui.gridLayout_2.removeWidget(w)
            except Exception:
                pass
        if hasattr(self.ui, "frame_botones_contenedor") and self.ui.frame_botones_contenedor is not None:
            try:
                self.ui.gridLayout_2.removeWidget(self.ui.frame_botones_contenedor)
            except Exception:
                pass

        # Crear frame izquierdo fijo (no se expande con los desplegables)
        from PySide6.QtWidgets import QFrame
        self.frame_izquierdo = QFrame(self.ui.centralwidget)
        self.frame_izquierdo.setObjectName("frame_izquierdo_fijo")
        self.frame_izquierdo.setFrameShape(QFrame.Shape.NoFrame)
        self.frame_izquierdo.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.frame_izquierdo.setMinimumWidth(560)
        self.frame_izquierdo.setMaximumWidth(900)
        layout_izq = QVBoxLayout(self.frame_izquierdo)
        layout_izq.setContentsMargins(5, 5, 5, 5)
        layout_izq.setSpacing(8)

        # Dentro del frame izquierdo: selector arriba, luego label+campo, luego switch centrado, luego exportar
        # Fila combo
        fila_combo = QHBoxLayout()
        lbl_sel = QLabel("Base:")
        lbl_sel.setStyleSheet("color: #2d2d2d; font-weight: bold; background: transparent;" if _es_claro() else "color: #f0f0f0; font-weight: bold; background: transparent;")
        fila_combo.addWidget(lbl_sel)
        fila_combo.addWidget(self.ui.combo_bases)
        layout_izq.addLayout(fila_combo)

        # Fila de buscadores: Dato | Rango | OCR, lado a lado para
        # dejar más espacio vertical libre debajo para el tab.
        fila_buscadores = QHBoxLayout()
        fila_buscadores.setSpacing(10)

        # Columna: Dato de Consulta
        col_dato = QVBoxLayout()
        col_dato.setSpacing(2)
        self.ui.mi_data_cons.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        col_dato.addWidget(self.ui.mi_data_cons, alignment=Qt.AlignmentFlag.AlignLeft)
        col_dato.addWidget(self.ui.entry_consultar)
        fila_buscadores.addLayout(col_dato, 3)

        # Columna: Buscar por Rango
        col_rango = QVBoxLayout()
        col_rango.setSpacing(2)
        self._lbl_rango = QLabel("Buscar por Rango:")
        self._lbl_rango.setObjectName("lbl_buscar_rango")
        self._lbl_rango.setStyleSheet("color: #2d2d2d; font-weight: bold; background: transparent;" if _es_claro() else "color: #f0f0f0; font-weight: bold; background: transparent;")
        col_rango.addWidget(self._lbl_rango, alignment=Qt.AlignmentFlag.AlignLeft)
        self._entry_buscar_rango = QLineEdit()
        self._entry_buscar_rango.setPlaceholderText("Ej: 1500")
        self._entry_buscar_rango.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._entry_buscar_rango.returnPressed.connect(self._buscar_por_rango)
        col_rango.addWidget(self._entry_buscar_rango)
        fila_buscadores.addLayout(col_rango, 2)

        # Columna: Buscar texto OCR (pdf)
        col_ocr = QVBoxLayout()
        col_ocr.setSpacing(2)
        self._lbl_ocr = QLabel("Buscar texto OCR (PDF):")
        self._lbl_ocr.setObjectName("lbl_buscar_ocr")
        self._lbl_ocr.setStyleSheet("color: #2d2d2d; font-weight: bold; background: transparent;" if _es_claro() else "color: #f0f0f0; font-weight: bold; background: transparent;")
        col_ocr.addWidget(self._lbl_ocr, alignment=Qt.AlignmentFlag.AlignLeft)
        fila_ocr_campo = QHBoxLayout()
        fila_ocr_campo.setSpacing(4)
        self._entry_buscar_ocr = QLineEdit()
        self._entry_buscar_ocr.setObjectName("entry_buscar_ocr")
        self._entry_buscar_ocr.setPlaceholderText("Ej: limpieza… (Enter)")
        self._entry_buscar_ocr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._entry_buscar_ocr.setToolTip("Busca texto dentro de los PDF de pdf (texto nativo + OCR)")
        self._entry_buscar_ocr.returnPressed.connect(self._buscar_por_ocr)
        fila_ocr_campo.addWidget(self._entry_buscar_ocr, 1)
        self._btn_buscar_ocr = QPushButton("Buscar OCR")
        self._btn_buscar_ocr.setObjectName("pushButton_buscar_ocr")
        self._btn_buscar_ocr.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._btn_buscar_ocr.setStyleSheet(_push_style())
        self._btn_buscar_ocr.setToolTip("Busca dentro del texto por OCR en pdf y abre el visor")
        self._btn_buscar_ocr.clicked.connect(self._buscar_por_ocr)
        fila_ocr_campo.addWidget(self._btn_buscar_ocr, 0)
        col_ocr.addLayout(fila_ocr_campo)
        fila_buscadores.addLayout(col_ocr, 4)

        layout_izq.addLayout(fila_buscadores)

        # Switches + exportar en una sola fila compacta
        fila_switch = QHBoxLayout()
        fila_switch.setAlignment(Qt.AlignmentFlag.AlignLeft)
        from ui.theme import SwitchTema
        self._switch_tema = SwitchTema()
        self._switch_tema._toggle.clicked.connect(self._cambiar_tema)
        fila_switch.addWidget(self._switch_tema, alignment=Qt.AlignmentFlag.AlignLeft)
        # Nuevo: switch para efecto Matrix (on/off)
        from ui.fondo_manager import SwitchEfecto
        self._switch_efecto = SwitchEfecto()
        # Conectar toggle on/off del efecto Matrix
        # El SwitchEfecto usa QMatrixToggle interno con señal toggled
        self._switch_efecto._toggle.toggled.connect(self._on_switch_efecto_toggled)
        fila_switch.addWidget(self._switch_efecto)
        fila_switch.addSpacing(12)
        fila_switch.addWidget(self.ui.pushButton_exportar_a_excel, alignment=Qt.AlignmentFlag.AlignLeft)

        # Imprimir planilla de la sesión actual o creada anteriormente
        self.ui.pushButton_imprimir_planilla = QPushButton(
            "Imprimir planilla", self.ui.centralwidget
        )
        self.ui.pushButton_imprimir_planilla.setObjectName(
            "pushButton_imprimir_planilla"
        )
        self.ui.pushButton_imprimir_planilla.setCursor(
            QCursor(Qt.CursorShape.PointingHandCursor)
        )
        self.ui.pushButton_imprimir_planilla.setStyleSheet(_push_style())
        self.ui.pushButton_imprimir_planilla.setToolTip(
            "Imprimir planilla de la sesión actual o creada anteriormente"
        )
        self.ui.pushButton_imprimir_planilla.clicked.connect(
            self.abrir_planillas_impresion
        )
        fila_switch.addWidget(
            self.ui.pushButton_imprimir_planilla,
            alignment=Qt.AlignmentFlag.AlignLeft,
        )
        self.ui.pushButton_abrir_carpeta_impresiones = QPushButton(
            "Abrir carpeta de impresiones", self.ui.centralwidget
        )
        self.ui.pushButton_abrir_carpeta_impresiones.setObjectName(
            "pushButton_abrir_carpeta_impresiones"
        )
        self.ui.pushButton_abrir_carpeta_impresiones.setCursor(
            QCursor(Qt.CursorShape.PointingHandCursor)
        )
        self.ui.pushButton_abrir_carpeta_impresiones.setStyleSheet(_push_style())
        self.ui.pushButton_abrir_carpeta_impresiones.setToolTip(
            "Abrir la carpeta donde se guardan las planillas de impresión"
        )
        self.ui.pushButton_abrir_carpeta_impresiones.clicked.connect(
            self.abrir_carpeta_impresiones
        )
        fila_switch.addWidget(
            self.ui.pushButton_abrir_carpeta_impresiones,
            alignment=Qt.AlignmentFlag.AlignLeft,
        )
        self._actualizar_boton_imprimir()
        layout_izq.addLayout(fila_switch)
        layout_izq.addStretch(1)

        # Frame derecho para desplegables (se expande verticalmente pero no empuja al izquierdo)
        frame_derecho = None
        if hasattr(self.ui, "frame_botones_contenedor") and self.ui.frame_botones_contenedor is not None:
            frame_derecho = self.ui.frame_botones_contenedor
            # Limpiar y configurar
            if frame_derecho.layout():
                while frame_derecho.layout().count():
                    item = frame_derecho.layout().takeAt(0)
                    w = item.widget()
                    if w:
                        w.setParent(None)
            else:
                QVBoxLayout(frame_derecho)
            frame_derecho.layout().setContentsMargins(0, 0, 0, 0)
            frame_derecho.layout().setSpacing(5)
            frame_derecho.layout().addWidget(self.seccion_basica)
            frame_derecho.layout().addWidget(self.seccion_periodica)
            frame_derecho.layout().addStretch(1)
            frame_derecho.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        else:
            frame_derecho = QFrame(self.ui.centralwidget)
            frame_derecho.setObjectName("frame_derecho_desplegables")
            frame_derecho.setFrameShape(QFrame.Shape.NoFrame)
            lay_der = QVBoxLayout(frame_derecho)
            lay_der.setContentsMargins(0, 0, 0, 0)
            lay_der.setSpacing(5)
            lay_der.addWidget(self.seccion_basica)
            lay_der.addWidget(self.seccion_periodica)
            lay_der.addStretch(1)
            frame_derecho.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        # Contenedor horizontal que divide izquierda (fijo) y derecha (expandible)
        # Usar un QHBoxLayout en un widget contenedor para evitar que la expansión vertical de la derecha afecte el ancho de la izquierda
        contenedor_top = QWidget(self.ui.centralwidget)
        contenedor_top.setObjectName("contenedor_top_distribucion")
        layout_top = QHBoxLayout(contenedor_top)
        layout_top.setContentsMargins(0, 0, 0, 0)
        layout_top.setSpacing(10)
        layout_top.addWidget(self.frame_izquierdo, 0)  # stretch 0 = fijo
        layout_top.addWidget(frame_derecho, 1)  # stretch 1 = expandible pero solo vertical

        self.ui.gridLayout_2.addWidget(contenedor_top, 10, 1, 5, 7)

        # Cerrar diálogo de estadísticas al cerrar ventana principal
        self._dialogo_estadisticas = None

    def verificar_auditoria_manual(self):
        if getattr(self, "_worker_verificar_auditoria", None) is not None:
            if self._worker_verificar_auditoria.isRunning():
                QMessageBox.information(
                    self, "Verificación en curso",
                    "La verificación de auditoría ya está ejecutándose.",
                )
                return

        respuesta = QMessageBox.question(
            self,
            "Verificación de auditoría",
            "Se revisarán las bases disponibles. Si alguna necesita instalar "
            "la auditoría, se creará primero una copia de seguridad. "
            "¿Desea continuar?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if respuesta != QMessageBox.StandardButton.Yes:
            return

        self.ui.pushButton_verificar_auditoria.setEnabled(False)
        self._worker_verificar_auditoria = _VerificadorAuditoriaWorker(self)
        self._worker_verificar_auditoria.terminado.connect(
            self._mostrar_resultado_verificacion_auditoria
        )
        self._worker_verificar_auditoria.fallido.connect(
            self._mostrar_error_verificacion_auditoria
        )
        self._worker_verificar_auditoria.start()

    def _mostrar_resultado_verificacion_auditoria(self, resultados):
        self.ui.pushButton_verificar_auditoria.setEnabled(True)
        total = len(resultados)
        actualizadas = sum(
            r.get("estado") == "actualizada" for r in resultados
        )
        errores = [r for r in resultados if r.get("estado") == "error"]
        vigentes = sum(r.get("estado") == "vigente" for r in resultados)
        omitidas = total - actualizadas - len(errores) - vigentes
        lineas = [
            f"Bases revisadas: {total}",
            f"Ya vigentes: {vigentes}",
            f"Actualizadas: {actualizadas}",
            f"Omitidas (sin esquema aplicable): {omitidas}",
            f"Errores: {len(errores)}",
        ]
        if errores:
            lineas.append("")
            lineas.extend(
                f"{r.get('ruta')}: {r.get('detalle')}" for r in errores[:10]
            )
        QMessageBox.warning(
            self, "Resultado de verificación",
            "\n".join(lineas),
        ) if errores else QMessageBox.information(
            self, "Resultado de verificación", "\n".join(lineas)
        )

    def _mostrar_error_verificacion_auditoria(self, mensaje):
        self.ui.pushButton_verificar_auditoria.setEnabled(True)
        QMessageBox.critical(
            self, "Error de verificación de auditoría", mensaje
        )

    def _buscar_por_rango(self):
        texto = self._entry_buscar_rango.text().strip()
        base = self.ui.combo_bases.currentText().strip()

        if not texto:
            QMessageBox.warning(self, "Campo vacío", "Ingrese un número para buscar por rango.")
            return
        if not base:
            QMessageBox.warning(self, "Sin base", "Seleccione una base de datos primero.")
            return

        try:
            num_buscar = int(texto)
        except ValueError:
            QMessageBox.warning(self, "Formato inválido", "El valor debe ser un número entero.")
            return

        ruta_db = os.path.join(obtener_ruta_bases(), f"{base}.db")
        if not os.path.exists(ruta_db):
            QMessageBox.critical(self, "Error", f"No se encontró la base '{base}'.")
            return

        try:
            from controller.auditoria_actividad import registrar_evento
            conn = get_conn_raw(ruta_db)
            cursor = conn.cursor()

            cursor.execute("PRAGMA table_info(Datcorr_database)")
            columnas_info = cursor.fetchall()
            columnas = [col[1] for col in columnas_info if col[1].lower() != "id_datcorr_database"]

            if "rango" not in [c.lower() for c in columnas]:
                conn.close()
                QMessageBox.warning(
                    self,
                    "Campo 'rango' no encontrado",
                    f"La base '{base}' no tiene el campo 'rango'.\n"
                    f"No se puede realizar esta búsqueda."
                )
                return

            # Encontrar el nombre exacto de la columna rango (respetando caso)
            col_rango = next(c for c in columnas if c.lower() == "rango")

            # Traer TODOS los registros con rango no vacío
            # El filtrado numérico se hace en Python porque SQL LIKE
            # no puede comparar rangos "min-max" con un número
            query = f"""
                SELECT id_datcorr_database, {", ".join(columnas)}
                FROM Datcorr_database
                WHERE {col_rango} IS NOT NULL AND {col_rango} != ''
            """

            cursor.execute(query)
            todos = cursor.fetchall()
            conn.close()

            # Filtrado numérico en Python
            idx_rango = columnas.index(col_rango)
            resultados = []
            for fila in todos:
                valor_rango = str(fila[idx_rango + 1])  # +1 porque columna 0 es id

                if not valor_rango or valor_rango.strip() == "":
                    continue

                valor_rango = valor_rango.strip()

                # Rango "min-max"
                if "-" in valor_rango:
                    partes = valor_rango.split("-", 1)
                    try:
                        min_r = int(partes[0].strip())
                        max_r = int(partes[1].strip())
                        if min_r <= num_buscar <= max_r:
                            resultados.append(fila)
                    except ValueError:
                        pass
                else:
                    # Valor exacto sin rango
                    try:
                        if int(valor_rango) == num_buscar:
                            resultados.append(fila)
                    except ValueError:
                        pass

            logging.debug(f"[BUSCAR RANGO] num={num_buscar} resultados={len(resultados)}")
            registrar_evento("BUSQUEDA_RANGO", origen="ventana_principal",
                             base=base,
                             detalle=f"rango={num_buscar}; resultados={len(resultados)}")

            if not resultados:
                QMessageBox.information(
                    self,
                    "Sin resultados",
                    f"No se encontraron registros con rango que incluya {num_buscar} "
                    f"en la base '{base}'."
                )
                return

            self.crear_o_actualizar_pestana(
                base=base,
                columnas=columnas,
                resultados=resultados
            )

        except Exception as e:
            logging.exception("[BUSCAR RANGO] Error")
            QMessageBox.critical(self, "Error", str(e))

    def cargar_pdfs_ocr(self):
        """Carga varios PDF en la misma carpeta que consulta el buscador OCR."""
        rutas, _ = QFileDialog.getOpenFileNames(
            self, "Seleccionar PDF para OCR", "", "Archivos PDF (*.pdf)"
        )
        if not rutas:
            return
        try:
            from controller.cargador_pdfs_ocr import importar_pdfs
            from controller.buscador_ocr import preparar_carpeta_pdf
            from controller.auditoria_actividad import registrar_evento_seguro

            carpeta = preparar_carpeta_pdf()
            importados, errores = importar_pdfs(rutas, carpeta=carpeta)
            for ruta in importados:
                registrar_evento_seguro(
                    "CARGA_PDF_OCR", origen="ventana_principal",
                    detalle=f"archivo={ruta.name}",
                )
            mensaje = f"PDF disponibles para búsqueda OCR: {len(importados)}\nCarpeta: {carpeta}"
            if errores:
                mensaje += "\n\nNo se pudieron cargar:\n" + "\n".join(errores[:10])
            if errores:
                QMessageBox.warning(self, "Carga de PDF para OCR", mensaje)
            else:
                QMessageBox.information(self, "Carga de PDF para OCR", mensaje)
        except Exception as exc:
            logging.exception("Error al cargar archivos PDF para OCR")
            QMessageBox.critical(self, "Carga de PDF para OCR", str(exc))

    def _buscar_por_ocr(self):
        """Busca texto dentro de pdf (texto nativo + OCR) y abre el visor."""
        texto = ""
        try:
            texto = self._entry_buscar_ocr.text().strip()
        except Exception:
            texto = ""
        if not texto:
            QMessageBox.warning(self, "Campo vacío",
                                "Ingrese el texto a buscar dentro de los PDF (OCR).")
            return
        try:
            from controller.buscador_ocr import (
                buscar_texto_en_pdfs, diagnostico_ocr, listar_pdfs,
                obtener_carpeta_pdf,
            )
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo cargar el buscador OCR:\n{e}")
            return

        carpeta = obtener_carpeta_pdf()
        pdfs = listar_pdfs(carpeta)
        if not pdfs:
            QMessageBox.information(
                self, "Sin PDFs",
                f"No hay archivos .pdf en la carpeta:\n{carpeta}\n\n"
                f"Copie los PDF junto al exe en pdf/ "
                f"y repita la búsqueda.")
            return

        # Pre-chequeo de Tesseract (el instalador no siempre queda en PATH).
        # Sin él, los PDF escaneados no dan texto y la búsqueda sale vacía.
        diag = diagnostico_ocr()
        if diag.get("error", "").startswith("pytesseract no instalado"):
            QMessageBox.critical(
                self, "Dependencia OCR faltante",
                "La aplicación no incluye la biblioteca Python de OCR. "
                "El instalador de Tesseract no resuelve este problema:\n"
                + diag["error"],
            )
            return
        if not diag.get("exe"):
            from controller.requisitos_sistema import buscar_instalador, instalar
            instalador = buscar_instalador("tesseract")
            if instalador is not None:
                instalar_ahora = QMessageBox.question(
                    self, "Instalar Tesseract OCR",
                    "Tesseract OCR no está disponible en esta PC. Se necesita "
                    "para consultar PDF escaneados; los PDF con texto nativo "
                    "pueden consultarse sin él.\n\n"
                    f"Instalador disponible: {instalador}\n\n"
                    "¿Desea instalarlo en esta PC? Windows solicitará permiso "
                    "de administrador. La instalación no se hace en el servidor.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if instalar_ahora == QMessageBox.StandardButton.Yes:
                    try:
                        instalar("tesseract")
                    except Exception as exc:
                        QMessageBox.critical(
                            self, "Instalación de Tesseract", str(exc)
                        )
                    else:
                        QMessageBox.information(
                            self, "Instalación de Tesseract",
                            "Complete el instalador y repita la búsqueda OCR. "
                            "Si no se detecta Tesseract, reinicie la aplicación.",
                        )
                    return
            r = QMessageBox.warning(
                self, "Tesseract no encontrado",
                f"{diag.get('error')}\n\n"
                f"¿Continuar de todos modos (solo texto nativo, sin OCR)?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                return

        # Diálogo de progreso cancelable (el OCR puede tardar la 1ª vez;
        # las siguientes usan caché y son instantáneas).
        from PySide6.QtWidgets import QProgressDialog
        dlg = QProgressDialog(
            f"Buscando '{texto}' en {len(pdfs)} PDF(s)…\n"
            f"La primera vez aplica OCR (lento); luego usa caché.",
            "Cancelar", 0, 100, self)
        dlg.setWindowTitle("Búsqueda OCR")
        dlg.setMinimumDuration(0)
        dlg.setModal(True)
        dlg.setValue(0)
        QApplication.processEvents()

        def _progreso(actual, total, detalle=""):
            try:
                if total and total > 0:
                    dlg.setMaximum(total)
                    dlg.setValue(actual)
                    if detalle:
                        dlg.setLabelText(f"OCR {detalle}\n'{texto}'")
                QApplication.processEvents()
            except Exception:
                pass

        def _debe_cancelar():
            try:
                return dlg.wasCanceled()
            except Exception:
                return False

        resultados = []
        info_ocr = {}
        try:
            resultados = buscar_texto_en_pdfs(
                texto, carpeta=carpeta, progress_callback=_progreso,
                debe_cancelar=_debe_cancelar, info=info_ocr)
        except Exception as e:
            logging.exception("[BUSCAR OCR] Error")
            QMessageBox.critical(self, "Error OCR", str(e))
        finally:
            try:
                dlg.close()
            except Exception:
                pass

        if _debe_cancelar() and not resultados:
            logging.debug("[BUSCAR OCR] cancelado por usuario")
            return

        from controller.auditoria_actividad import registrar_evento
        registrar_evento("BUSQUEDA_OCR", origen="ventana_principal",
                         detalle=f"texto={texto}; pdfs={len(pdfs)}; resultados={len(resultados)}")
        logging.debug(f"[BUSCAR OCR] texto='{texto}' resultados={len(resultados)}")

        if not resultados:
            detalle = (f"PDFs: {info_ocr.get('pdfs', 0)}, "
                       f"páginas: {info_ocr.get('paginas', 0)} "
                       f"(nativas: {info_ocr.get('nativas', 0)}, "
                       f"OCR: {info_ocr.get('ocr', 0)}).")
            if info_ocr.get("ocr", 0) and info_ocr.get("ocr") == info_ocr.get("ocr_vacias", 0):
                detalle += ("\n\nEl OCR no extrajo texto de ninguna página: "
                            "verifique Tesseract-OCR y que los PDF sean "
                            "legibles (no fotos borrosas).")
            elif not info_ocr.get("tesseract_exe"):
                detalle += ("\n\nSin Tesseract no hay OCR: solo se buscó "
                            "texto nativo.")
            QMessageBox.information(
                self, "Sin resultados",
                f"No se encontró '{texto}' dentro de los PDF de pdf.\n{detalle}")
            return

        self._mostrar_resultados_ocr(texto, resultados)

    def _mostrar_resultados_ocr(self, texto, resultados):
        """Abre (o reutiliza) la pestaña visor OCR con treeView + frame_visor."""
        try:
            from controller.visor_ocr import VisorOCR
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo abrir el visor OCR:\n{e}")
            return

        # Reutilizar pestaña OCR existente si ya hay una
        visor = getattr(self, "_visor_ocr", None)
        try:
            from shiboken6 import isValid as _isValid
            valido = visor is not None and _isValid(visor)
        except Exception:
            valido = visor is not None
        if valido:
            try:
                idx = self.ui.tabwidget_resultados_consulta.indexOf(visor)
                if idx == -1:
                    valido = False
            except Exception:
                valido = False

        if not valido:
            visor = VisorOCR(parent=self)
            self._visor_ocr = visor
            titulo = f"OCR pdf ({len(resultados)})"
            self.ui.tabwidget_resultados_consulta.addTab(visor, titulo)
        else:
            idx = self.ui.tabwidget_resultados_consulta.indexOf(visor)
            if idx != -1:
                self.ui.tabwidget_resultados_consulta.setTabText(
                    idx, f"OCR '{texto}' ({len(resultados)})")

        try:
            visor.cargar_resultados(resultados, criterio=texto)
            # Volcar criterio en los campos internos de la plantilla
            if getattr(visor, "lineEdit", None) is not None:
                visor.lineEdit.setText(texto)
        except Exception as e:
            logging.exception("[VISOR OCR] cargar")
            QMessageBox.critical(self, "Error", f"No se pudieron cargar resultados:\n{e}")
            return

        self.ui.tabwidget_resultados_consulta.setCurrentWidget(visor)

    def abrir_lector_email(self):
        """Abre la pestaña de lectura del mbox (plantilla lectura_email.ui)."""
        try:
            from controller.visor_email import VisorEmail, ruta_mbox_galpon
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo cargar el lector:\n{e}")
            return

        if not os.path.exists(ruta_mbox_galpon()):
            QMessageBox.warning(
                self, "Mbox no encontrado",
                f"No existe el archivo:\n{ruta_mbox_galpon()}\n\n"
                f"Coloque email_datcorr.galpon.mbox en la carpeta recursos/.")
            return

        visor = getattr(self, "_visor_email", None)
        try:
            from shiboken6 import isValid as _isValid
            valido = visor is not None and _isValid(visor)
        except Exception:
            valido = visor is not None
        if valido:
            try:
                if self.ui.tabwidget_resultados_consulta.indexOf(visor) == -1:
                    valido = False
            except Exception:
                valido = False

        if not valido:
            try:
                visor = VisorEmail(parent=self)
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo abrir el lector:\n{e}")
                return
            self._visor_email = visor
            self.ui.tabwidget_resultados_consulta.addTab(visor, "EMAIL galpón")

        self.ui.tabwidget_resultados_consulta.setCurrentWidget(visor)
        try:
            # Si hay set particionado se abre del índice (sin releer mbox)
            visor.inicializar()
        except Exception as e:
            logging.exception("[EMAIL] inicializar")
            QMessageBox.critical(self, "Error", str(e))

    def _cambiar_tema(self):
        from ui.theme import cambiar_tema_app, _obtener_tema
        app = QApplication.instance()
        tema_nuevo = "light" if _obtener_tema() == "dark" else "dark"
        cambiar_tema_app(app, tema_nuevo, self)
        # Reponer estilos de la plantilla (el cambio de tema los borra).
        aplicar_estilos_principal(self.ui, self, claro=(tema_nuevo == "light"))
        # Actualizar fondo animado al nuevo tema (según efecto actual)
        try:
            from ui.fondo_manager import actualizar_fondo_tema
            actualizar_fondo_tema(self, light=(tema_nuevo == "light"))
            for w in self.findChildren(QWidget):
                try:
                    if w.objectName() in ("qt_scrollarea_viewport",):
                        continue
                    from PySide6.QtWidgets import QTableView, QTreeView, QListWidget
                    if isinstance(w, (QTableView, QTreeView, QListWidget)):
                        actualizar_fondo_tema(w.viewport() if hasattr(w, "viewport") else w, light=(tema_nuevo == "light"))
                except Exception:
                    pass
            # Actualizar label del switch efecto
            if hasattr(self, "_switch_efecto"):
                try:
                    # Forzar re-estilo del switch efecto
                    self._switch_efecto._lbl.setStyleSheet("color: #2d2d2d; font-size: 11px; font-weight: bold;" if tema_nuevo == "light" else "color: #ffffff; font-size: 11px; font-weight: bold;")
                    self._switch_efecto._toggle.setStyleSheet(self._switch_efecto._estilo_toggle())
                except Exception:
                    pass
        except Exception:
            pass
        # Re-aplicar estilos a botones con stylesheet propio (quedaban negros en claro)
        for btn in [
            self.ui.pushButton_consulta_bases,
            self.ui.pushButton_exportar_a_excel,
            self.ui.pushButton_carga_datos,
            self.ui.pushButton_respaldar_bases,
            self.ui.pushButton_restaurar_bases,
            self.ui.pushButton_estadisticas,
            getattr(self.ui, "pushButton_crea_plantilla", None),
            getattr(self.ui, "pushButton_editar_plantilla", None),
            getattr(self.ui, "pushButton_lectura_email", None),
            getattr(self, "_btn_buscar_ocr", None),
            getattr(self, "seccion_basica", None) and self.seccion_basica.toggle_button,
            getattr(self, "seccion_periodica", None) and self.seccion_periodica.toggle_button,
        ]:
            if btn and isinstance(btn, QPushButton):
                try:
                    btn.setStyleSheet(_push_style())
                except Exception:
                    pass
        # Botón eliminar plantilla (rojo, tema-dependiente)
        try:
            btn_del = getattr(self.ui, "pushButton_eliminar_plantilla", None)
            if btn_del:
                if _es_claro():
                    btn_del.setStyleSheet("QPushButton { background-color: #e8d5d5; color: #8b0000; border: 1px solid #c8a0a0; border-radius: 4px; padding: 6px 12px; font-weight: bold; } QPushButton:hover { background-color: #f0c0c0; }")
                else:
                    btn_del.setStyleSheet("QPushButton { background-color: #3a1a1a; color: #ff6b6b; border: 1px solid #8b0000; border-radius: 4px; padding: 6px 12px; font-weight: bold; } QPushButton:hover { background-color: #4a2020; }")
        except Exception:
            pass
        # Combo de bases
        try:
            self.ui.combo_bases.setStyleSheet(_combo_style())
        except Exception:
            pass
        # Labels de buscadores (rango / OCR)
        try:
            estilo_lbl = ("color: #2d2d2d; font-weight: bold; background: transparent;"
                          if _es_claro() else
                          "color: #f0f0f0; font-weight: bold; background: transparent;")
            for _lbl in (getattr(self, "_lbl_rango", None),
                         getattr(self, "_lbl_ocr", None)):
                if _lbl is not None:
                    _lbl.setStyleSheet(estilo_lbl)
        except Exception:
            pass
        # Actualizar también el diálogo selector si está abierto
        try:
            if hasattr(self, "dialogo_bases") and self.dialogo_bases and self.dialogo_bases.isVisible():
                from controller.selector_bases import SelectorBasesDialog
                # Forzar re-estilo si el diálogo tiene helpers
                if hasattr(self.dialogo_bases, "combo_bases"):
                    self.dialogo_bases.combo_bases.setStyleSheet(_combo_style())
                if hasattr(self.dialogo_bases, "btn_aceptar"):
                    self.dialogo_bases.btn_aceptar.setStyleSheet(_push_style())
                if hasattr(self.dialogo_bases, "label"):
                    self.dialogo_bases.label.setStyleSheet("color: #2d2d2d;" if _es_claro() else "color: #f0f0f0;")
                self.dialogo_bases.setStyleSheet(_dialog_style())
        except Exception:
            pass

    def _on_switch_efecto_toggled(self, activado: bool):
        """Maneja el toggle on/off del efecto Matrix."""
        try:
            from ui.fondo_manager import set_efecto_activado, aplicar_fondo_efecto_actual
            set_efecto_activado(activado)
            # Aplicar/quitar efecto en ventana principal y secundarias
            aplicar_fondo_efecto_actual(self)
            # Actualizar todos los widgets table/view
            for w in self.findChildren(QWidget):
                try:
                    from PySide6.QtWidgets import QTableView, QTreeView, QListWidget
                    if isinstance(w, (QTableView, QTreeView, QListWidget)):
                        vp = w.viewport() if hasattr(w, "viewport") else w
                        aplicar_fondo_efecto_actual(vp)
                except Exception:
                    pass
            # Actualizar diálogos abiertos
            for attr in ["_dialogo_estadisticas", "dialogo_bases"]:
                try:
                    dlg = getattr(self, attr, None)
                    if dlg and dlg.isVisible():
                        aplicar_fondo_efecto_actual(dlg)
                except Exception:
                    pass
            # Actualizar texto y estilo del botón toggle
            if activado:
                self._switch_efecto._toggle.setText("▦ Matrix ON")
                self._switch_efecto._toggle.setStyleMatrixOn()
            else:
                self._switch_efecto._toggle.setText("▦ Matrix OFF")
                self._switch_efecto._toggle.setStyleMatrixOff()
        except Exception as e:
            print(f"Error en _on_switch_efecto_toggled: {e}")

    def _cambiar_efecto(self, efecto):
        """Cambia entre fondo código y matrix en toda la app."""
        try:
            from ui.fondo_manager import aplicar_fondo_efecto_actual
            # Ventana principal
            aplicar_fondo_efecto_actual(self)
            # Todas las pestañas de carga y listas
            for w in self.findChildren(QWidget):
                try:
                    from PySide6.QtWidgets import QTableView, QTreeView, QListWidget
                    if isinstance(w, (QTableView, QTreeView, QListWidget)):
                        vp = w.viewport() if hasattr(w, "viewport") else w
                        aplicar_fondo_efecto_actual(vp)
                except Exception:
                    pass
            # También actualizar diálogos abiertos si existen
            for attr in ["_dialogo_estadisticas", "dialogo_bases"]:
                try:
                    dlg = getattr(self, attr, None)
                    if dlg and dlg.isVisible():
                        aplicar_fondo_efecto_actual(dlg)
                except Exception:
                    pass
        except Exception:
            pass

    def _limpiar_sesion_visual(self, widget):
        """Vacía la sesión visual antes de cerrar una pestaña o la aplicación."""
        if widget is None:
            return
        try:
            limpiar = getattr(widget, "limpiar_sesion", None)
            if callable(limpiar):
                limpiar()
                return
            modelo = getattr(widget, "modelo_sesion", None)
            if modelo is not None:
                modelo.clear()
        except Exception:
            pass

    def closeEvent(self, event):
        try:
            tab = self.ui.tabwidget_resultados_consulta
            for i in range(tab.count()):
                self._limpiar_sesion_visual(tab.widget(i))
        except Exception:
            pass
        if hasattr(self, "_dialogo_estadisticas") and self._dialogo_estadisticas is not None:
            try:
                if self._dialogo_estadisticas.isVisible():
                    self._dialogo_estadisticas.close()
            except RuntimeError:
                pass
            self._dialogo_estadisticas = None
        super().closeEvent(event)

    def abrir_dialogo_backups(self):
        from controller.dialogo_backups import DialogoBackups

        dialogo = DialogoBackups(self.gestor_backups, parent=self)
        dialogo.exec()

    def abrir_dialogo_restaurar_backups(self):
        from controller.dialogo_restaurar_backups import DialogoRestaurarBackups

        dialogo = DialogoRestaurarBackups(parent=self)
        dialogo.exec()

    def abrir_dialogo_estadisticas(self):
        from controller.dialogo_estadisticas import DialogoEstadisticas

        # Si ya está abierto, traer al frente
        if hasattr(self, "_dialogo_estadisticas") and self._dialogo_estadisticas is not None:
            try:
                if self._dialogo_estadisticas.isVisible():
                    self._dialogo_estadisticas.raise_()
                    self._dialogo_estadisticas.activateWindow()
                    return
            except RuntimeError:
                # Objeto ya destruido (WA_DeleteOnClose)
                self._dialogo_estadisticas = None

        self._dialogo_estadisticas = DialogoEstadisticas(parent=self)
        # Limpiar referencia al cerrar
        self._dialogo_estadisticas.finished.connect(lambda: setattr(self, "_dialogo_estadisticas", None))
        self._dialogo_estadisticas.show()
        self._dialogo_estadisticas.raise_()
        self._dialogo_estadisticas.activateWindow()

    def abrir_dialogo_auditoria_actividad(self):
        from controller.dialogo_auditoria_actividad import DialogoAuditoriaActividad

        if getattr(self, "_dialogo_auditoria_actividad", None) is not None:
            try:
                if self._dialogo_auditoria_actividad.isVisible():
                    self._dialogo_auditoria_actividad.raise_()
                    self._dialogo_auditoria_actividad.activateWindow()
                    return
            except RuntimeError:
                self._dialogo_auditoria_actividad = None

        self._dialogo_auditoria_actividad = DialogoAuditoriaActividad(parent=self)
        self._dialogo_auditoria_actividad.finished.connect(
            lambda: setattr(self, "_dialogo_auditoria_actividad", None)
        )
        self._dialogo_auditoria_actividad.show()
        self._dialogo_auditoria_actividad.raise_()
        self._dialogo_auditoria_actividad.activateWindow()

    def abrir_dialogo_crear_plantilla(self):
        from controller.dialogo_crear_plantilla import DialogoCrearPlantilla
        from controller.creador_plantillas import crear_plantilla

        dialogo = DialogoCrearPlantilla(parent=self)
        if dialogo.exec() != QDialog.Accepted:
            return

        nombre = dialogo.nombre
        campos = dialogo.campos

        try:
            archivos = crear_plantilla(nombre, campos)

            QMessageBox.information(
                self,
                "Plantilla creada",
                f"Se crearon los archivos:\n\n"
                f"UI: {archivos['ui']}\n"
                f"PY: {archivos['py']}\n"
                f"DAO: {archivos['dao']}\n"
                f"DB: {archivos['db']}\n\n"
                f"La plantilla ya está disponible en el selector de bases.",
            )

            # Refrescar combo de bases
            from controller.selector_bases import SelectorBasesDialog
            bases = [
                f.replace(".db", "")
                for f in os.listdir(obtener_ruta_bases())
                if f.endswith(".db")
            ]
            self.ui.combo_bases.clear()
            self.ui.combo_bases.addItems(sorted(bases))

        except Exception as e:
            QMessageBox.critical(
                self,
                "Error al crear plantilla",
                str(e),

            )

    def abrir_dialogo_editar_plantilla(self):
        from controller.dialogo_editar_plantilla import DialogoEditarPlantilla

        dialogo = DialogoEditarPlantilla(parent=self)
        dialogo.exec()
        base_editada = dialogo.combo.currentText().strip().upper()
        try:
            self.cargar_bases_en_combo()
        except Exception:
            pass
        # El widget histórico puede tener un esquema fijo; se cierra solo la
        # pestaña editada para que al abrirla de nuevo use el widget dinámico.
        if base_editada:
            tab = self.ui.tabwidget_resultados_consulta
            for i in range(tab.count() - 1, -1, -1):
                widget = tab.widget(i)
                if widget and str(widget.property("base_nombre") or "").upper() == base_editada:
                    tab.removeTab(i)
                    widget.deleteLater()

    def abrir_dialogo_eliminar_plantilla(self):
        from controller.eliminador_plantillas import DialogoEliminarPlantilla
        dialogo = DialogoEliminarPlantilla(parent=self)
        if dialogo.exec() == QDialog.Accepted:
            plantilla = dialogo.plantilla_eliminada()
            if plantilla:
                # Refrescar combo de bases (la DB fue movida a archivados_bd)
                try:
                    bases = [
                        f.replace(".db", "")
                        for f in os.listdir(obtener_ruta_bases())
                        if f.endswith(".db")
                    ]
                    self.ui.combo_bases.clear()
                    self.ui.combo_bases.addItems(sorted(bases))
                except Exception:
                    pass
                # También refrescar el selector de carga de datos si está abierto
                try:
                    if hasattr(self, "dialogo_bases") and self.dialogo_bases:
                        self.dialogo_bases._cargar_bases()
                except Exception:
                    pass

    def exportar_a_excel(self):
        from controller.exportador_excel import exportar_seleccion

        # Obtener la pestaña activa
        index = self.ui.tabwidget_resultados_consulta.currentIndex()
        if index < 0:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(
                self,
                "Sin pestaña activa",
                "No hay una pestaña abierta para exportar.",
            )
            return

        widget = self.ui.tabwidget_resultados_consulta.widget(index)
        if widget is None:
            return

        # Buscar la vista (QTableView o QTreeView) dentro del widget
        view = None
        from PySide6.QtWidgets import QTableView, QTreeView
        views = widget.findChildren(QTableView)
        if not views:
            views = widget.findChildren(QTreeView)
        if views:
            view = views[0]

        if view is None:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(
                self,
                "Sin datos",
                "No se encontraron datos en la pestaña activa.",
            )
            return

        exportar_seleccion(view, parent=self)

    def abrir_planillas_impresion(self):
        """Control total de impresión de planillas desde la ventana principal.

        Permite crear, seguir cargando, imprimir o exportar a Excel una
        planilla de la sesión actual o creada anteriormente (las filas salen
        del editor de resultados con doble clic y quedan guardadas en la base
        dedicada de la carpeta impresiones).
        """
        try:
            self.gestor_planillas.abrir_gestor(self)
        except Exception as exc:
            logging.exception("Error al abrir las planillas de impresión")
            QMessageBox.critical(self, "Planillas de impresión", str(exc))
        finally:
            self._actualizar_boton_imprimir()

    def abrir_carpeta_impresiones(self):
        """Abre la carpeta que utiliza el gestor de planillas actual."""
        try:
            carpeta = self.gestor_planillas.carpeta
            carpeta.mkdir(parents=True, exist_ok=True)
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(carpeta))):
                raise OSError(f"No se pudo abrir la carpeta: {carpeta}")
        except Exception as exc:
            QMessageBox.critical(self, "Carpeta de impresiones", str(exc))

    def _actualizar_boton_imprimir(self):
        """Deja visible en el botón la planilla que está recibiendo filas."""
        boton = getattr(self.ui, "pushButton_imprimir_planilla", None)
        if boton is None:
            return
        try:
            activa = self.gestor_planillas.descripcion_activa()
        except Exception:
            activa = None
        base = "Imprimir planilla de la sesión actual o creada anteriormente"
        boton.setToolTip(
            f"{base}\nPlanilla activa: {activa}" if activa
            else f"{base}\nSin planilla activa: creá una desde este botón"
        )

    def cerrar_pestana_resultado(self, index):

        widget = self.ui.tabwidget_resultados_consulta.widget(index)

        if widget is None:
            return

        # Eliminar del diccionario
        for base, datos in list(self.pestanas_resultados.items()):
            if datos["contenedor"] == widget:
                del self.pestanas_resultados[base]
                break

        self._limpiar_sesion_visual(widget)
        self.ui.tabwidget_resultados_consulta.removeTab(index)

        if widget:
            widget.deleteLater()

    def cargar_launcher_data(self):
        if not os.path.exists(LAUNCHER_DATA):
            return {"favoritos": [], "recientes": []}

        with open(LAUNCHER_DATA, "r", encoding="utf-8") as f:
            return json.load(f)


    def guardar_launcher_data(self):
        if not os.path.isfile(LAUNCHER_DATA):
            QMessageBox.warning(
                self, "Recurso faltante",
                f"No existe el recurso externo launcher_data.json:\n{LAUNCHER_DATA}\n\n"
                "La aplicación no lo creará automáticamente."
            )
            return
        try:
            with open(LAUNCHER_DATA, "w", encoding="utf-8") as f:
                json.dump(self.launcher_data, f, indent=4)
        except (OSError, TypeError) as e:
            QMessageBox.warning(self, "Recurso dañado o inaccesible", str(e))

    def mostrar_launcher(self):
        menu = QMenu(self)

        # Buscador
        buscador = QLineEdit()
        buscador.setPlaceholderText("Buscar aplicación...")
        buscador.setClearButtonEnabled(True)

        buscador_action = QWidgetAction(self)
        buscador_action.setDefaultWidget(buscador)
        menu.addAction(buscador_action)

        menu.addSeparator()

        archivos = [
            f for f in os.listdir(self.ruta_aplicaciones)
            if f.lower().endswith((".lnk", ".exe"))
        ]

        def refrescar_menu(texto=""):
            menu.clear()
            menu.addAction(buscador_action)
            menu.addSeparator()

            texto = texto.lower()

            def agregar_seccion(titulo, lista):
                if not lista:
                    return
                menu.addSection(titulo)
                for ruta in lista:
                    if texto and texto not in os.path.basename(ruta).lower():
                        continue
                    self.crear_accion_app(menu, ruta)

            # Favoritos
            agregar_seccion(
                "⭐ Favoritos",
                self.launcher_data["favoritos"]
            )

            # Recientes
            agregar_seccion(
                "🕘 Recientes",
                self.launcher_data["recientes"]
            )

            # Todas
            todas = [
                os.path.join(self.ruta_aplicaciones, f)
                for f in archivos
                if os.path.join(self.ruta_aplicaciones, f)
                not in self.launcher_data["favoritos"]
            ]

            agregar_seccion("📦 Aplicaciones", todas)

        buscador.textChanged.connect(refrescar_menu)

        refrescar_menu()

        boton = self.ui.pushButton_aplicaciones
        pos = boton.mapToGlobal(QPoint(0, boton.height()))
        menu.exec(pos)

    def crear_accion_app(self, menu, ruta):
        nombre = os.path.splitext(os.path.basename(ruta))[0]
        icono = QIcon(ruta)

        accion = QAction(icono, nombre, self)

        accion.triggered.connect(
            lambda checked=False, r=ruta: self.abrir_app(r)
        )

        # Menú contextual
        submenu = QMenu()

        abrir_admin = QAction("Abrir como administrador", self)
        abrir_admin.triggered.connect(
            lambda checked=False, r=ruta: self.abrir_como_admin(r)
        )

        fav = QAction("⭐ Agregar / Quitar favorito", self)
        fav.triggered.connect(
            lambda checked=False, r=ruta: self.toggle_favorito(r)
        )

        submenu.addAction(abrir_admin)
        submenu.addAction(fav)

        accion.setMenu(submenu)
        menu.addAction(accion)

    def abrir_app(self, ruta):
        subprocess.Popen(ruta, shell=True)

        if ruta in self.launcher_data["recientes"]:
            self.launcher_data["recientes"].remove(ruta)

        self.launcher_data["recientes"].insert(0, ruta)
        self.launcher_data["recientes"] = self.launcher_data["recientes"][:5]

        self.guardar_launcher_data()

    def abrir_como_admin(self, ruta):
        comando = f'Start-Process "{ruta}" -Verb RunAs'
        subprocess.Popen(
            ["powershell", "-Command", comando],
            shell=True
        )

    def toggle_favorito(self, ruta):
        if ruta in self.launcher_data["favoritos"]:
            self.launcher_data["favoritos"].remove(ruta)
        else:
            self.launcher_data["favoritos"].append(ruta)

        self.guardar_launcher_data()

    def _cerrar_pestana_consulta(self, index):
        widget = self.ui.tabwidget_resultados_consulta.widget(index)

        if widget is None:
            return

        base_a_eliminar = None
        for base, info in self.pestanas_consulta.items():
            if info["widget"] is widget:
                base_a_eliminar = base
                break

        if base_a_eliminar:
            info = self.pestanas_consulta[base_a_eliminar]

            # 🧠 Guardar en caché (modelo u otros datos útiles)
            self.cache_pestanas[base_a_eliminar] = {
                "model": info.get("model"),
                # podés agregar más cosas:
                # "filtros": ...
                # "scroll": ...
            }

            # ❌ eliminar de pestañas activas
            del self.pestanas_consulta[base_a_eliminar]

        # ❌ quitar del tab
        self.ui.tabwidget_resultados_consulta.removeTab(index)
        widget.deleteLater()

    def consultar_base_seleccionada(self):
        from PySide6.QtWidgets import QMessageBox
        from utils import obtener_ruta_bases

        base = self.ui.combo_bases.currentText().strip()

        if not base:
            return

        self.base_actual = base  # 👈 CLAVE

        # Ruta real de la DB
        ruta_db = os.path.join(
            obtener_ruta_bases(),
            f"{base}.db"
        )

        if not os.path.exists(ruta_db):
            QMessageBox.warning(
                self,
                "Base no encontrada",
                f"No existe la base:\n{ruta_db}"
            )
            return
        from controller.auditoria_actividad import registrar_evento
        registrar_evento("CARGA_BASE", origen="ventana_principal", base=base)

        # 🟢 1. SI YA ESTÁ ABIERTA → preguntar: solo ver o refresh pesado
        if base in self.pestanas_consulta:
            info = self.pestanas_consulta[base]
            widget = info["widget"]

            if not isValid(widget):
                # widget muerto → limpiar
                del self.pestanas_consulta[base]
            else:
                index = self.ui.tabwidget_resultados_consulta.indexOf(widget)

                if index != -1:
                    # Traer al frente siempre
                    self.ui.tabwidget_resultados_consulta.setCurrentIndex(index)

                    # Preguntar antes de recargar (operación pesada y bloqueante)
                    msg = QMessageBox(self)
                    msg.setWindowTitle("Base ya abierta")
                    msg.setIcon(QMessageBox.Question)
                    msg.setText(f"La base '{base}' ya está cargada en '{self.ui.tabwidget_resultados_consulta.tabText(index)}'.")
                    msg.setInformativeText(
                        "¿Quieres recargar los datos desde disco?\n\n"
                        "• Recargar = operación PESADA: re-lee toda la tabla\n"
                        "  Puede tardar varios segundos y la app quedará sin responder\n"
                        "  si la base es grande (10k+ registros).\n\n"
                        "• Solo ver = instantáneo, solo activa la pestaña."
                    )
                    btn_ver = msg.addButton("Solo ver pestaña", QMessageBox.RejectRole)
                    btn_recargar = msg.addButton("Recargar (pesado)", QMessageBox.AcceptRole)
                    msg.setDefaultButton(btn_ver)
                    msg.exec()
                    if msg.clickedButton() == btn_recargar:
                        self._cargar_datos_tabla(
                            base,
                            info["model"],
                            ruta_db=ruta_db
                        )
                    return
                else:
                    # widget huérfano (tab cerrada pero entrada no limpiada) → limpiar y seguir a crear
                    del self.pestanas_consulta[base]

        # 🟡 2. SI ESTÁ EN CACHÉ (fue cerrada) - requiere _crear_pestana_consulta con soporte model
        if hasattr(self, "cache_pestanas") and base in self.cache_pestanas:
            cache = self.cache_pestanas[base]
            # _crear_pestana_consulta actual no acepta 'model', se ignora y se crea normal
            # Si quieres reutilizar modelo, cambia su firma a def _crear_pestana_consulta(self, base, ruta_db, model=None)
            self._crear_pestana_consulta(
                base,
                ruta_db=ruta_db,
            )
            try:
                del self.cache_pestanas[base]
            except KeyError:
                pass
            return

        # 🔵 3. SI NO EXISTE → crear nueva
        self._crear_pestana_consulta(
            base,
            ruta_db=ruta_db
        )

    def _crear_pestana_consulta(self, base, ruta_db):
        from PySide6.QtWidgets import QMessageBox

        # 🔁 Si la pestaña ya existe → enfocar y refrescar
        if base in self.pestanas_consulta:

            pestaña = self.pestanas_consulta[base]
            self.ui.tabwidget_resultados_consulta.setCurrentWidget(
                pestaña["widget"]
            )
            self._cargar_datos_tabla(
                base,
                pestaña["model"],
                ruta_db
            )
            return

        if not os.path.exists(ruta_db):
            QMessageBox.warning(
                self,
                "ERROR",
                f"No existe la base:\n{ruta_db}"
            )
            return

        # ---------- CONSULTA DB ----------
        try:
            conn = get_conn_raw(ruta_db)
            cursor = conn.cursor()

            cursor.execute("PRAGMA table_info(Datcorr_database)")
            columnas_info = cursor.fetchall()

            columnas = [
                col[1] for col in columnas_info
                if col[1].lower() not in ("id", "id_datcorr_database")
            ]

            cursor.execute(f"""
                SELECT id_datcorr_database, {", ".join(columnas)}
                FROM Datcorr_database
            """)

            resultados = cursor.fetchall()
            conn.close()

        except Exception as e:
            logging.exception(e)
            QMessageBox.critical(
                self,
                "ERROR",
                str(e)
            )
            return

        cantidad = len(resultados)

        # ---------- UI ----------
        contenedor = QWidget()
        layout = QVBoxLayout(contenedor)
        layout.setContentsMargins(0, 0, 0, 0)

        view = QTableView()
        view.setAlternatingRowColors(True)
        view.setSortingEnabled(True)
        view.setSelectionBehavior(QTableView.SelectRows)
        view.setSelectionMode(QTableView.ExtendedSelection)
        view.setEditTriggers(QTableView.NoEditTriggers)

        model = QStandardItemModel()
        model.setHorizontalHeaderLabels(columnas)

        view.setModel(model)
        layout.addWidget(view)

        # ---------- CARGA DE DATOS ----------
        total = len(resultados)

        # Crear barra de progreso temporal (tema actual)
        progress = QProgressBar()
        progress.setMaximum(total if total > 0 else 1)
        progress.setValue(0)
        progress.setFormat(f"Creando pestaña {base}: %v de %m registros")
        if _es_claro():
            progress.setStyleSheet(
                "QProgressBar { background-color: #e8e8e2; border: 1px solid #d0d0ca; border-radius: 3px;"
                " text-align: center; color: #2d2d2d; font-size: 11px; }"
                "QProgressBar::chunk { background-color: #2979b9; border-radius: 3px; }"
            )
        else:
            progress.setStyleSheet(
                "QProgressBar { background-color: #1a1a1a; border: 1px solid #333333; border-radius: 3px;"
                " text-align: center; color: #ffffff; font-size: 11px; }"
                "QProgressBar::chunk { background-color: #3daee9; border-radius: 3px; }"
            )
        progress.setMinimumHeight(24)
        self.statusBar().addPermanentWidget(progress)
        progress.show()
        QApplication.processEvents()

        BATCH = 500
        for i, fila in enumerate(resultados):
            id_registro = fila[0]
            datos = fila[1:]

            items = []
            for valor in datos:
                texto = "" if valor is None else str(valor)
                item = QStandardItem(texto)
                item.setEditable(False)
                item.setData(id_registro, Qt.UserRole)
                items.append(item)

            model.appendRow(items)

            if (i + 1) % BATCH == 0 or (i + 1) == total:
                progress.setValue(i + 1)
                QApplication.processEvents()

        # Quitar barra después de un breve delay
        from PySide6.QtCore import QTimer
        QTimer.singleShot(1500, lambda: self.statusBar().removeWidget(progress))

        # ---------- TÍTULO ----------
        titulo = f"DATABASE {base} ({cantidad})"
        self.ui.tabwidget_resultados_consulta.addTab(contenedor, titulo)
        self.ui.tabwidget_resultados_consulta.setCurrentWidget(contenedor)

        # ---------- REGISTRO ----------
        self.pestanas_consulta[base] = {
            "widget": contenedor,
            "view": view,
            "model": model,
            "ruta_db": ruta_db   # 👈 clave
        }

    def _cargar_datos_tabla(self, base, model, ruta_db):
        from PySide6.QtWidgets import QMessageBox

        model.clear()

        if not os.path.exists(ruta_db):
            QMessageBox.warning(
                self,
                "ERROR",
                f"No existe la base:\n{ruta_db}"
            )
            return

        try:
            conn = get_conn_raw(ruta_db)
            cursor = conn.cursor()

            cursor.execute("SELECT * FROM Datcorr_database")
            filas = cursor.fetchall()

            columnas = [desc[0] for desc in cursor.description]
            conn.close()

        except Exception as e:
            logging.exception(e)
            QMessageBox.critical(
                self,
                "ERROR",
                str(e)
            )
            return

        total = len(filas)
        model.setColumnCount(len(columnas))
        model.setHorizontalHeaderLabels(columnas)

        # Crear barra de progreso temporal (tema actual)
        progress = QProgressBar()
        progress.setMaximum(total if total > 0 else 1)
        progress.setValue(0)
        progress.setFormat(f"Cargando {base}: %v de %m registros")
        if _es_claro():
            progress.setStyleSheet(
                "QProgressBar { background-color: #e8e8e2; border: 1px solid #d0d0ca; border-radius: 3px;"
                " text-align: center; color: #2d2d2d; font-size: 11px; }"
                "QProgressBar::chunk { background-color: #2979b9; border-radius: 3px; }"
            )
        else:
            progress.setStyleSheet(
                "QProgressBar { background-color: #1a1a1a; border: 1px solid #333333; border-radius: 3px;"
                " text-align: center; color: #ffffff; font-size: 11px; }"
                "QProgressBar::chunk { background-color: #3daee9; border-radius: 3px; }"
            )
        progress.setMinimumHeight(24)
        self.statusBar().addPermanentWidget(progress)
        progress.show()
        QApplication.processEvents()

        BATCH = 500
        for i, fila in enumerate(filas):
            items = []
            for valor in fila:
                texto = "" if valor is None else str(valor)
                item = QStandardItem(texto)
                item.setEditable(False)

                if texto.isdigit():
                    item.setData(int(texto), Qt.UserRole)
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                else:
                    item.setData(texto.lower(), Qt.UserRole)

                items.append(item)

            model.appendRow(items)

            if (i + 1) % BATCH == 0 or (i + 1) == total:
                progress.setValue(i + 1)
                QApplication.processEvents()

        # Quitar barra después de un breve delay
        from PySide6.QtCore import QTimer
        QTimer.singleShot(1500, lambda: self.statusBar().removeWidget(progress))


    def on_pushButton_carga_datos_clicked(self):
        from PySide6.QtWidgets import QMessageBox

        self.dialogo_bases = SelectorBasesDialog(self)

        self.dialogo_bases.btn_aceptar.clicked.connect(
            self._procesar_base_seleccionada
        )

        self.dialogo_bases.show()   # ❗ NO exec()

    def _procesar_base_seleccionada(self):
        from PySide6.QtWidgets import QMessageBox

        base = self.dialogo_bases.base_seleccionada()

        if not base:
            QMessageBox.warning(
                self,
                "DEBUG",
                "No se seleccionó ninguna base"
            )
            return

        cargar_plantilla(
            nombre_base=base,
            tabwidget=self.ui.tabwidget_resultados_consulta,
            parent=self
        )

        self.dialogo_bases.close()

    def enfocar_entry_busqueda(self):
        if self.ui.combo_bases.currentText():
            self.ui.entry_consultar.setFocus()

    def cargar_bases_en_combo(self):
        from PySide6.QtWidgets import QMessageBox
        from utils import obtener_ruta_bases

        self.ui.combo_bases.blockSignals(True)
        self.ui.combo_bases.clear()
        self.ui.combo_bases.setStyleSheet(_combo_style())

        # DEBUG: ruta real de bases
        ruta_bases = obtener_ruta_bases()

        if not os.path.exists(ruta_bases):
            QMessageBox.warning(
                self,
                "ERROR",
                f"No existe la carpeta bases_g:\n{ruta_bases}"
            )
            self.ui.combo_bases.blockSignals(False)
            return

        # Listar bases reales
        bases = [
            os.path.splitext(f)[0]
            for f in os.listdir(ruta_bases)
            if f.lower().endswith(".db")
        ]

        for base in bases:
            self.ui.combo_bases.addItem(base)

        self.ui.combo_bases.blockSignals(False)

        # 👉 Seleccionar la primera base si existe
        if bases:
            self.ui.combo_bases.setCurrentIndex(0)
            self.ui.combo_bases.setFocus()

    def buscar_en_base(self):
        criterio = self.ui.entry_consultar.text().strip()
        base = self.ui.combo_bases.currentText().strip()

        logging.debug(f"[BUSCAR] criterio='{criterio}' base='{base}'")

        if not criterio or not base:
            logging.debug("[BUSCAR] criterio o base vacíos")
            return

        self.base_actual = base  # 👈 GARANTIZA estado consistente

        ruta_db = os.path.join(obtener_ruta_bases(), f"{base}.db")
        logging.debug(f"[BUSCAR] ruta_db={ruta_db}")

        if not os.path.exists(ruta_db):
            logging.error(f"[BUSCAR] NO existe la base: {ruta_db}")
            return  # 👈 solo consola, sin QMessageBox

        try:
            from controller.auditoria_actividad import registrar_evento
            conn = get_conn_raw(ruta_db)
            cursor = conn.cursor()

            cursor.execute("PRAGMA table_info(Datcorr_database)")
            columnas_info = cursor.fetchall()

            columnas = [
                col[1] for col in columnas_info
                if col[1].lower() != "id_datcorr_database"
            ]

            if not columnas:
                logging.warning("[BUSCAR] no se detectaron columnas")
                return

            where = " OR ".join([f"{c} LIKE ?" for c in columnas])
            parametros = [f"%{criterio}%"] * len(columnas)

            query = f"""
                SELECT id_datcorr_database, {", ".join(columnas)}
                FROM Datcorr_database
                WHERE {where}
            """

            cursor.execute(query, parametros)
            resultados = cursor.fetchall()
            conn.close()

            registrar_evento("BUSQUEDA", origen="ventana_principal", base=base,
                             detalle=f"criterio={criterio}; resultados={len(resultados)}")
            logging.debug(f"[BUSCAR] filas encontradas={len(resultados)}")

            if not resultados:
                QMessageBox.information(
                    self,
                    "Sin resultados",
                    f"No se encontraron coincidencias en la base '{base}'."
                )
                return
                logging.info("[BUSCAR] sin resultados")
                return

            self.crear_o_actualizar_pestana(
                base=base,
                columnas=columnas,
                resultados=resultados
            )

        except Exception:
            logging.exception("[BUSCAR] Error inesperado")


        except Exception as e:
            logging.exception("[BUSCAR] Error inesperado")
            QMessageBox.critical(self, "Error", str(e))

    def crear_o_actualizar_pestana(self, base, columnas, resultados):

        if base in self.pestanas_resultados:

            datos_tab = self.pestanas_resultados[base]
            contenedor = datos_tab["contenedor"]
            tree = datos_tab["tree"]
            model = datos_tab["model"]
            delegate = datos_tab["delegate"]

            model.clear()

            cantidad = len(resultados)
            titulo = f"RESULTADO {base} ({cantidad})"

            index_tab = self.ui.tabwidget_resultados_consulta.indexOf(contenedor)
            if index_tab != -1:
                self.ui.tabwidget_resultados_consulta.setTabText(index_tab, titulo)

            delegate.set_criterio(self.ui.entry_consultar.text())

        else:

            contenedor = QWidget()
            layout = QVBoxLayout(contenedor)

            if _es_claro():
                contenedor.setStyleSheet("QWidget { background-color: #f0f0ea; }")
            else:
                contenedor.setStyleSheet("QWidget { background-color: #0d0d0d; }")

            tree = QTreeView()
            layout.addWidget(tree)

            model = QStandardItemModel()
            proxy = QSortFilterProxyModel()
            proxy.setSourceModel(model)
            proxy.setFilterCaseSensitivity(Qt.CaseInsensitive)
            proxy.setFilterKeyColumn(-1)
            proxy.setSortRole(Qt.UserRole)

            tree.setModel(proxy)

            delegate = ResaltadoCoincidenciaDelegate(
                self.ui.entry_consultar.text(),
                self.colores_columnas,
                tree
            )
            tree.setItemDelegate(delegate)

            tree.setAlternatingRowColors(True)
            tree.setSortingEnabled(True)
            tree.setSelectionMode(QTreeView.ExtendedSelection)
            tree.setEditTriggers(QTreeView.NoEditTriggers)

            header = tree.header()
            header.setSectionsClickable(True)
            header.setSortIndicatorShown(True)

            if _es_claro():
                tree.setStyleSheet("""
                QHeaderView::section {
                    background-color: #e8e8e2;
                    color: #2d2d2d;
                    padding: 4px;
                    border: 1px solid #d0d0ca;
                    font-weight: bold;
                }
                QHeaderView::section:hover { background-color: #d8d8d2; }
                QHeaderView::section:checked { background-color: #c0d4e4; }
                """)
            else:
                tree.setStyleSheet("""
                QHeaderView::section {
                    background-color: #1a1a1a;
                    color: #ffffff;
                    padding: 4px;
                    border: 1px solid #2a2a2a;
                    font-weight: bold;
                }
                QHeaderView::section:hover { background-color: #2a2a2a; }
                QHeaderView::section:checked { background-color: #1f3a4d; }
                """)            

            tree.doubleClicked.connect(
                lambda index, b=base: self.editar_fila(index, b)
            )

            cantidad = len(resultados)
            titulo = f"RESULTADO {base} ({cantidad})"

            self.ui.tabwidget_resultados_consulta.addTab(contenedor, titulo)

            self.pestanas_resultados[base] = {
                "contenedor": contenedor,
                "tree": tree,
                "model": model,
                "proxy": proxy,
                "delegate": delegate
            }

        # -----------------------------------------
        # CONFIGURAR HEADERS (SIEMPRE)
        # -----------------------------------------

        model.setColumnCount(len(columnas))
        model.setHorizontalHeaderLabels(columnas)

        # -----------------------------------------
        # CARGAR DATOS (SIEMPRE)
        # -----------------------------------------

        for fila in resultados:

            id_registro = fila[0]
            datos = fila[1:]

            items = []

            for valor in datos:
                texto = "" if valor is None else str(valor)
                item = QStandardItem(texto)
                item.setEditable(False)

                if texto.isdigit():
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    item.setData(int(texto), Qt.UserRole)
                else:
                    item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                    item.setData(texto.lower(), Qt.UserRole)

                items.append(item)

            if items:
                items[0].setData(id_registro, Qt.UserRole)

            model.appendRow(items)

        tree.resizeColumnToContents(0)
        # Ocultar columna ID
        #tree.setColumnHidden(0, True)

    def editar_fila(self, index, base):

        if base not in self.pestanas_resultados:
            return

        datos_tab = self.pestanas_resultados[base]

        tree = datos_tab["tree"]
        model = datos_tab["model"]
        proxy = datos_tab["proxy"]

        index_source = proxy.mapToSource(index)
        fila = index_source.row()

        if fila < 0:
            return

        # ID real del registro
        item_id = model.item(fila, 0)
        if item_id is None:
            return

        id_registro = item_id.data(Qt.UserRole)

        columnas = [
            model.headerData(i, Qt.Horizontal)
            for i in range(model.columnCount())
        ]

        valores = [
            model.item(fila, i).text()
            for i in range(model.columnCount())
        ]

        # ---------- RUTA DB ----------
        from utils import obtener_ruta_bases
        import os, logging

        ruta_db = os.path.join(
            obtener_ruta_bases(),
            f"{base}.db"
        )

        logging.debug(f"[EDITAR_FILA] Base: {base}")
        logging.debug(f"[EDITAR_FILA] Ruta DB: {ruta_db}")
        logging.debug(f"[EDITAR_FILA] ID registro: {id_registro}")

        if not os.path.exists(ruta_db):
            QMessageBox.critical(
                self,
                "ERROR",
                f"No existe la base de datos:\n{ruta_db}"
            )
            return

        # ---------- CREAR DIÁLOGO ----------
        self.ventana_edicion = VentanaEdicionRegistro(
            base=base,
            id_registro=id_registro,
            columnas=columnas,
            valores=valores,
            ruta_db=ruta_db,
            parent=self,
            gestor_planillas=self.gestor_planillas
        )

        self.ventana_edicion.datos_actualizados.connect(
            self.actualizar_fila_treeview
        )

        self.ventana_edicion.exec()

    def actualizar_fila_treeview(self, base, id_registro, datos_actualizados):

        datos = self.pestanas_resultados.get(base)
        if not datos:
            return

        model = datos["model"]

        for fila in range(model.rowCount()):
            item_id = model.item(fila, 0).data(Qt.UserRole)

            if item_id == id_registro:

                for col_index in range(model.columnCount()):
                    nombre_col = model.headerData(col_index, Qt.Horizontal)

                    if nombre_col in datos_actualizados:
                        model.item(fila, col_index).setText(
                            datos_actualizados[nombre_col]
                        )
                break

    def actualizar_resaltado(self, texto):

        index = self.ui.tabwidget_resultados_consulta.currentIndex()
        if index == -2:
            return

        widget_actual = self.ui.tabwidget_resultados_consulta.widget(index)

        for base, datos in self.pestanas_resultados.items():

            tree = datos["tree"]
            delegate = datos["delegate"]
            contenedor = datos["contenedor"]

            if contenedor == widget_actual:
                delegate.set_criterio(texto)
                tree.viewport().update()
                break

class VentanaEdicionRegistro(QDialog):

    datos_actualizados = Signal(str, int, dict)
    # base, id_registro, {col: valor}

    @staticmethod
    def texto_label_campo(nombre_campo):
        """Convierte nombres técnicos en etiquetas profesionales en mayúsculas."""
        import re

        texto = str(nombre_campo or "").strip()
        # El guion bajo delimita las palabras del nombre compuesto.
        texto = re.sub(r"_+", " ", texto)
        # También presenta correctamente camelCase/PascalCase si aparecieran.
        texto = re.sub(r"(?<=[a-záéíóúñ0-9])(?=[A-ZÁÉÍÓÚÑ])", " ", texto)
        texto = re.sub(r"\s+", " ", texto).strip()
        return texto.upper()

    def __init__(
        self, base, id_registro, columnas, valores, ruta_db, parent=None,
        *, gestor_planillas=None
    ):
        super().__init__(parent)

        # Ícono de la ventana
        self.setWindowIcon(QIcon(ruta_recurso("img/datcorr.ico")))

        # Tamaño fijo exacto
        self.resize(550, 500)

        from PySide6.QtWidgets import QMessageBox
        import os
        import logging

        # ---------- ASIGNACIONES PRIMERO ----------
        self.base = base
        self.id_registro = id_registro
        self.ruta_db = ruta_db      # 👈 AHORA SÍ, PRIMERO
        self.campos = {}
        self.gestor_planillas = gestor_planillas
        self._exportacion_realizada = False
        if gestor_planillas is not None:
            try:
                self._exportacion_realizada = gestor_planillas.registro_exportado(
                    self.base, self.id_registro
                )
            except Exception:
                logging.exception(
                    "No se pudo consultar si el registro ya fue exportado a planilla"
                )

        # ---------- VALIDACIÓN ----------
        if not isinstance(self.ruta_db, str) or not os.path.exists(self.ruta_db):
            logging.error(f"[EDICION] ruta_db inválida: {self.ruta_db}")
            QMessageBox.critical(
                self,
                "ERROR DE CONFIGURACIÓN",
                "Ruta de base de datos inválida.\n"
                f"{self.ruta_db}"
            )
            self.reject()
            return

        logging.debug(f"[EDICION] Usando DB: {self.ruta_db}")

        # ---------- UI (tema actual) ----------
        self.setStyleSheet(_dialog_style())
        self.setWindowTitle(f"Editar registro - {base}")

        layout = QFormLayout(self)

        from datetime import datetime

        for col, val in zip(columnas, valores):
            nombre_normalizado = str(col).strip().lower()
            if nombre_normalizado in ("id", "id_datcorr_database"):
                continue

            label = QLabel(self.texto_label_campo(col))
            label.setStyleSheet("font-weight: 600; letter-spacing: 0.4px;")
            label.setToolTip(f"Campo de base de datos: {col}")

            if nombre_normalizado == "estado":
                # VERIFICADO es la opción inicial solicitada, pero el usuario
                # puede seleccionar DATCORR o escribir otro valor si lo requiere.
                entry = QComboBox()
                entry.setEditable(True)
                entry.addItems(["VERIFICADO", "DATCORR"])
                valor_estado = "" if val is None else str(val).strip()
                if valor_estado and valor_estado.upper() not in ("VERIFICADO", "DATCORR"):
                    entry.addItem(valor_estado)
                entry.setCurrentText("VERIFICADO")
            else:
                valor = "" if val is None else str(val)
                if nombre_normalizado == "egreso":
                    # Se propone la fecha/hora del sistema al abrir el diálogo;
                    # sigue siendo un QLineEdit completamente editable.
                    valor = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                entry = QLineEdit(valor)

            # SOLO LECTURA
            if nombre_normalizado == "registro":
                entry.setReadOnly(True)
                entry.setStyleSheet("""
                    QLineEdit {
                        background-color: #2e2e2e;
                        color: #9e9e9e;
                    }
                """)

            layout.addRow(label, entry)
            self.campos[col] = entry

        if gestor_planillas is not None:
            btn_exportar = QPushButton("Exportar a planilla de impresión")
            btn_exportar.setStyleSheet(_push_style())
            btn_exportar.setAutoDefault(False)
            btn_exportar.setToolTip(
                "Exporta este registro a una planilla. Si ya se exportó, "
                "pregunta antes de repetir la exportación. "
                "El control total de impresión está en el botón "
                "«Imprimir planilla» de la ventana principal"
            )
            self.btn_exportar_planilla = btn_exportar
            btn_exportar.clicked.connect(self.exportar_a_planilla)
            layout.addRow(btn_exportar)

        btn_guardar = QPushButton("Guardar cambios")
        btn_guardar.setStyleSheet(_push_style())
        btn_guardar.clicked.connect(self.guardar_cambios)
        btn_guardar.setAutoDefault(False)

        layout.addRow(btn_guardar) 

    def exportar_a_planilla(self):
        if self.gestor_planillas is None:
            return
        if self._exportacion_realizada:
            respuesta = QMessageBox.question(
                self,
                "Registro ya exportado",
                "Este registro ya fue exportado a una planilla de impresión. "
                "¿Desea exportarlo nuevamente?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if respuesta != QMessageBox.StandardButton.Yes:
                return

        datos = {
            campo: (
                widget.currentText()
                if isinstance(widget, QComboBox)
                else widget.text()
            )
            for campo, widget in self.campos.items()
        }
        exportado = self.gestor_planillas.exportar_desde_editor(
            self, self.base, self.id_registro, datos
        )
        if exportado:
            self._exportacion_realizada = True

    def guardar_cambios(self):
        
        if not os.path.exists(self.ruta_db):
            QMessageBox.critical(
                self,
                "ERROR",
                f"No existe la base:\n{self.ruta_db}"
            )
            return

        if not self._exportacion_realizada:
            respuesta = QMessageBox.question(
                self,
                "Registro sin exportar",
                "Este registro no se exportó a una planilla de impresión. "
                "¿Desea continuar guardando los cambios sin exportarlo?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if respuesta != QMessageBox.StandardButton.Yes:
                return

        columnas = list(self.campos.keys())
        valores = []
        for columna in columnas:
            widget = self.campos[columna]
            if isinstance(widget, QComboBox):
                valores.append(widget.currentText().strip())
            else:
                valores.append(widget.text())

        # Los nombres provienen de PRAGMA/headers de la propia DB. Se citan
        # para soportar tildes, espacios y palabras reservadas correctamente.
        set_clause = ", ".join([f'"{c}"=?' for c in columnas])

        query = f"""
            UPDATE Datcorr_database
            SET {set_clause}
            WHERE id_datcorr_database = ?
        """

        try:
            conn = get_conn_raw(self.ruta_db)
            cursor = conn.cursor()

            cursor.execute(query, valores + [self.id_registro])
            conn.commit()
            conn.close()
            from controller.auditoria_actividad import detalle_campos, registrar_evento_seguro
            registrar_evento_seguro(
                "EDICION", origen="ventana_principal", base=self.base,
                registro_id=self.id_registro,
                detalle=detalle_campos(dict(zip(columnas, valores))),
            )

            # 👉 emitir señal con los datos nuevos
            self.datos_actualizados.emit(
                self.base,
                self.id_registro,
                dict(zip(columnas, valores))
            )

            self.accept()  # cerrar ventana

        except Exception as e:
            logging.exception(e)
            QMessageBox.critical(
                self,
                "ERROR",
                str(e)
            )

class ResaltadoCoincidenciaDelegate(QStyledItemDelegate):
    def __init__(self, criterio="", colores_por_columna=None, parent=None):
        super().__init__(parent)
        self.criterio = criterio.lower()
        self.colores = colores_por_columna or {}

    def set_criterio(self, texto):
        self.criterio = texto.lower()

    def paint(self, painter, option, index):
        painter.save()
        try:
            texto = index.data()
            if texto is None:
                return

            texto_str = str(texto)
            texto_lower = texto_str.lower()

            # 🔹 nombre REAL de la columna
            nombre_col = index.model().headerData(
                index.column(), Qt.Horizontal
            )

            # 🔹 color según nombre
            color_resaltado = self.colores.get(
                nombre_col,
                QColor(255, 230, 150, 140)  # color por defecto
            )

            # Fondo normal / selección
            if option.state & QStyle.State_Selected:
                painter.fillRect(option.rect, option.palette.highlight())
                painter.setPen(option.palette.highlightedText().color())
            else:
                painter.fillRect(option.rect, option.palette.base())
                painter.setPen(option.palette.text().color())

            # Texto
            painter.drawText(
                option.rect.adjusted(4, 0, -4, 0),
                Qt.AlignVCenter | Qt.AlignLeft,
                texto_str
            )

            # Resaltado parcial
            if self.criterio:
                inicio = texto_lower.find(self.criterio)
                if inicio != -1:
                    fm = option.fontMetrics
                    x = option.rect.x() + 4 + fm.horizontalAdvance(texto_str[:inicio])
                    ancho = fm.horizontalAdvance(
                        texto_str[inicio:inicio + len(self.criterio)]
                    )

                    painter.fillRect(
                        QRect(
                            x,
                            option.rect.y() + 2,
                            ancho,
                            option.rect.height() - 4
                        ),
                        color_resaltado
                    )
        finally:
            painter.restore()

# ----------------------------
# Inicio de la aplicación
# ----------------------------
if __name__ == "__main__":
    app = QApplication(sys.argv)
    from ui.theme import aplicar_tema_app
    aplicar_tema_app(app)
    ventana = VentanaPrincipal()
    ventana.show()
    sys.exit(app.exec())
