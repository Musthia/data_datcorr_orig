# controller/creador_plantillas.py
"""
Generador de plantillas nuevas: .ui (Qt Designer), .py (wrapper), DAO y .db.

Crea los 4 archivos necesarios para que una plantilla sea cargada
automáticamente por cargador_plantillas.py y dialogo_campos_habilitados.py.
"""

import os
import sys
import sqlite3
from database.conexion import get_conn
import unicodedata

from utils import obtener_ruta_bases

def _sanitize_widget_col(col):
    """Sanitiza nombre de widget para QUiLoader: año->ano, señal->senal"""
    try:
        norm = unicodedata.normalize('NFD', col)
        ascii_col = norm.encode('ascii', 'ignore').decode('ascii')
        # reemplazar caracteres no alnum por _
        sanit = ''.join(c if c.isalnum() or c == '_' else '_' for c in ascii_col)
        # evitar empezar con número
        if sanit and sanit[0].isdigit():
            sanit = '_' + sanit
        return sanit.lower() if sanit else col
    except Exception:
        return col.replace("ñ","n").replace("Ñ","N")


def _ruta_base_archivos():
    """
    Devuelve la carpeta raíz donde se guardan los archivos generados.
    En producción (PyInstaller --onefile) usa la carpeta del exe;
    en desarrollo usa la carpeta del proyecto.
    """
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.abspath(".")


# ======================================================================
# Plantilla XML .ui (mínima pero válida para Qt Designer)
# ======================================================================

def _generar_ui_xml(nombre, campos):
    """
    Genera el contenido XML de un archivo .ui válido para Qt Designer.
    """
    nombre_lower = nombre.lower()
    nombre_upper = nombre.upper()
    # QUiLoader no tolera caracteres no ASCII en objectName/<class> (p. ej. ñ)
    # y puede fallar en C++. Los nombres visibles/de archivo conservan el nombre
    # original; solo los identificadores internos de Qt se normalizan a ASCII.
    nombre_qt = _sanitize_widget_col(nombre)
    form_name = f"Form_{nombre_qt}"

    # Generar widgets de campos (label + line_edit)
    # IMPORTANTE: objectName debe ser ASCII para QUiLoader (año -> ano)
    items_labels = ""
    items_lines = ""
    row = 0
    for campo in campos:
        campo_widget = _sanitize_widget_col(campo)
        label_name = f"label_{campo_widget}"
        line_name = f"line_{campo_widget}"

        items_labels += f'''    <item row="{row}" column="0">
     <widget class="QLabel" name="{label_name}">
      <property name="text">
       <string>{campo.replace('_', ' ').title()}</string>
      </property>
      <property name="font">
       <font>
        <pointsize>10</pointsize>
        <family>Segoe UI</family>
       </font>
      </property>
      <property name="styleSheet">
       <string notr="true">color: #000012;</string>
      </property>
     </widget>
    </item>
'''
        items_lines += f'''    <item row="{row}" column="1">
     <widget class="QLineEdit" name="{line_name}">
      <property name="minimumSize">
       <size>
        <width>220</width>
        <height>0</height>
       </size>
      </property>
      <property name="font">
       <font>
        <pointsize>10</pointsize>
        <family>Segoe UI</family>
       </font>
      </property>
      <property name="readOnly">
       <bool>false</bool>
      </property>
     </widget>
    </item>
'''
        row += 1

    # Fila del botón guardar (solo sobre las columnas de campos, col 0-1)
    btn_name = f"pushButton_guardar_carga_{nombre_qt}"
    items_lines += f'''    <item row="{row}" column="0" colspan="2">
     <widget class="QPushButton" name="{btn_name}">
      <property name="text">
       <string>Guardar</string>
      </property>
      <property name="font">
       <font>
        <pointsize>10</pointsize>
        <family>Segoe UI</family>
        <weight>75</weight>
        <bold>true</bold>
       </font>
      </property>
     </widget>
    </item>
'''
    row += 1

    # Treeview AL LADO de los campos (columna 2, abarcando todas las filas
    # de campos + botón) para mostrar la lista de la sesión activa a la derecha.
    tree_name = f"treeView_carga_{nombre_qt}"
    items_lines += f'''    <item row="0" column="2" rowspan="{row}">
     <widget class="QTreeView" name="{tree_name}">
      <property name="sizePolicy">
       <sizepolicy hsizetype="Expanding" vsizetype="Expanding">
        <horstretch>1</horstretch>
        <verstretch>0</verstretch>
       </sizepolicy>
      </property>
      <property name="minimumSize">
       <size>
        <width>450</width>
        <height>300</height>
       </size>
      </property>
      <property name="alternatingRowColors">
       <bool>true</bool>
      </property>
     </widget>
    </item>
'''

    xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<ui version="4.0">
 <class>{form_name}</class>
 <widget class="QWidget" name="{form_name}">
   <property name="geometry">
    <rect>
     <x>0</x>
     <y>0</y>
     <width>1150</width>
     <height>683</height>
    </rect>
   </property>
   <property name="windowTitle">
    <string>Form</string>
   </property>
   <property name="styleSheet">
    <string notr="true">background-color: rgb(246, 255, 255);</string>
   </property>
   <layout class="QGridLayout" name="gridLayout">
    <property name="horizontalSpacing">
     <number>12</number>
    </property>
{items_labels}{items_lines}  </layout>
 </widget>
 <resources/>
 <connections/>
</ui>
'''
    return xml


# ======================================================================
# Plantilla Python wrapper
# ======================================================================

def _generar_wrapper_py(nombre, campos):
    """
    Genera el contenido del archivo .py wrapper de la plantilla.
    """
    nombre_lower = nombre.lower()
    nombre_upper = nombre.upper()
    # Mismo criteria que el .ui: los objectName de Qt deben ser ASCII.
    nombre_qt = _sanitize_widget_col(nombre)

    # Mapeo de columnas DB
    mapeo_lines = ""
    for campo in campos:
        titulo = campo.replace("_", " ").title()
        mapeo_lines += f'        "{titulo}": "{campo}",\n'

    # Campos carga por origen (mismo patrón que las demás)
    campos_carga_lines = ""
    for campo in campos:
        campos_carga_lines += f'            "{campo}",\n'
    campos_carga = "\n".join([
        f'        "{campos[0]}": [',
        campos_carga_lines + "        ],",
    ])

    # Headers para treeview
    headers = ", ".join([
        f'"{c.replace("_", " ").title()}"'
        for c in campos
    ])

    # Helper para mapear db_col con ñ a widget ASCII (año->ano) - siempre necesario para QUiLoader
    widget_helper_lines = f"""
    def _widget_for_campo(self, campo):
        \"\"\"Mapea db_col con ñ a widget ASCII (año->line_ano), con fallback a line_{{campo}}\"\"\"
        sanit = campo
        try:
            import unicodedata
            norm = unicodedata.normalize('NFD', campo)
            sanit = norm.encode('ascii','ignore').decode('ascii')
            sanit = ''.join(c if c.isalnum() or c=='_' else '_' for c in sanit).lower() or campo
        except Exception:
            sanit = campo.replace('ñ','n').replace('Ñ','N')
        for cand in [f\"line_{{sanit}}\", f\"line_{{campo}}\"]:
            w = getattr(self.ui, cand, None)
            if w is not None:
                return w
        # fallback findChild
        for w in self.findChildren(QWidget):
            try:
                from PySide6.QtWidgets import QLineEdit
                if isinstance(w, QLineEdit) and w.objectName() in (f\"line_{{sanit}}\", f\"line_{{campo}}\"):
                    return w
            except Exception:
                pass
        return None
"""
    # Autocompletado eliminado por pedido del usuario
    autocomplete_lines = ""

    py = f'''# ui/plantilla_{nombre_lower}.py

import os
import sys
import sqlite3

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QMessageBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
)

from PySide6.QtCore import (
    Qt,
    QFile,
    QTimer,
    QEvent,
    QPoint,
)

from PySide6.QtGui import (
    QStandardItemModel,
    QStandardItem,
)

from PySide6.QtUiTools import QUiLoader

try:
    from model.datcorr_dao_{nombre_lower} import DatcorrDAO
except ImportError:
    import importlib.util
    _dao_candidates = []
    if getattr(sys, 'frozen', False):
        _exe_dir = os.path.dirname(sys.executable)
        _dao_candidates.append(os.path.join(_exe_dir, "model", "datcorr_dao_{nombre_lower}.py"))
        _meipass = getattr(sys, '_MEIPASS', None)
        if _meipass:
            _dao_candidates.append(os.path.join(_meipass, "model", "datcorr_dao_{nombre_lower}.py"))
    _dao_candidates.append(os.path.join(os.path.dirname(__file__), "..", "model", "datcorr_dao_{nombre_lower}.py"))
    _dao_candidates.append(os.path.join(os.path.abspath("."), "model", "datcorr_dao_{nombre_lower}.py"))
    _DaoMod = None
    for _p in _dao_candidates:
        if os.path.isfile(_p):
            _spec = importlib.util.spec_from_file_location("model.datcorr_dao_{nombre_lower}", _p)
            _mod = importlib.util.module_from_spec(_spec)
            _spec.loader.exec_module(_mod)
            _DaoMod = _mod
            break
    if _DaoMod is not None:
        DatcorrDAO = _DaoMod.DatcorrDAO
    else:
        raise

from utils import obtener_ruta_bases

from ui.styles import (
    style_messagebox_dark,
    style_lineedit_error,
    style_lineedit_validation,
)

from controller.helpers_campos import aplicar_campos_habilitados, obtener_valor_campo, es_campo_habilitado, instalar_checks_mantener, debe_limpiar_campo
from controller.delegates_carga import EditorAlturaCompletaDelegate

try:
    import ui.labels_png_rc
except ImportError:
    pass


def _ruta_ui():
    """Resuelve la ruta del .ui según entorno (desarrollo o producción)."""
    candidatos = []
    try:
        candidatos.append(os.path.join(os.path.dirname(__file__), "plantilla_{nombre_lower}.ui"))
    except Exception:
        pass
    if getattr(sys, 'frozen', False):
        exe_dir = os.path.dirname(sys.executable)
        candidatos.append(os.path.join(exe_dir, "ui", "plantilla_{nombre_lower}.ui"))
        candidatos.append(os.path.join(exe_dir, "plantilla_{nombre_lower}.ui"))
        meipass = getattr(sys, '_MEIPASS', None)
        if meipass:
            candidatos.append(os.path.join(meipass, "ui", "plantilla_{nombre_lower}.ui"))
    else:
        try:
            base_proj = os.path.abspath(".")
            candidatos.append(os.path.join(base_proj, "ui", "plantilla_{nombre_lower}.ui"))
        except Exception:
            pass
    for p in candidatos:
        if os.path.isfile(p):
            return p
    return candidatos[0] if candidatos else os.path.join(os.path.dirname(__file__), "plantilla_{nombre_lower}.ui")


def _ruta_base():
    """Resuelve la carpeta de la base de datos."""
    return obtener_ruta_bases()


class Plantilla(QWidget):
    CAMPOS_CARGA_POR_ORIGEN = {{
{campos_carga}
    }}

    MAPEO_COLUMNAS_DB = {{
{mapeo_lines}
    }}

    def __init__(self, base_actual, parent=None, campos_habilitados=None):
        super().__init__(parent)

        self.base_actual = base_actual
        self.campos_habilitados = campos_habilitados

        ruta_ui = _ruta_ui()

        loader = QUiLoader()
        archivo_ui = QFile(ruta_ui)
        archivo_ui.open(QFile.ReadOnly)

        self.ui = loader.load(archivo_ui, self)
        archivo_ui.close()

        self._actualizando = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.ui)

        self.setStyleSheet(style_lineedit_validation())

        w_first = self._widget_for_campo("{campos[0]}")
        if w_first:
            QTimer.singleShot(0, w_first.setFocus)

        ruta_db = os.path.join(_ruta_base(), f"{{self.base_actual}}.db")

        self.dao = DatcorrDAO(ruta_db)

        try:
            aplicar_campos_habilitados(self, campos_habilitados)
        except Exception:
            pass

        # Checks "mantener valor" por input (activado = conserva, sin check = limpia).
        # Dinámicos: pueden activarse/desactivarse en cualquier momento de la carga.
        try:
            instalar_checks_mantener(self, [(c, self._widget_for_campo(c)) for c in [{", ".join([f'"{c}"' for c in campos])}]])
        except Exception:
            pass

        self.ui.pushButton_guardar_carga_{nombre_qt}.clicked.connect(
            self.guardar_registro
        )

        self.modelo_sesion = QStandardItemModel(self)
        self.modelo_sesion.itemChanged.connect(self._item_editado)
        self.modelo_sesion.setHorizontalHeaderLabels([
{headers}
        ])

        self.ui.treeView_carga_{nombre_qt}.setModel(self.modelo_sesion)
        self.ui.treeView_carga_{nombre_qt}.setRootIsDecorated(False)
        self.ui.treeView_carga_{nombre_qt}.setAlternatingRowColors(True)
        self.ui.treeView_carga_{nombre_qt}.setFocusPolicy(Qt.StrongFocus)
        # Delegate para edición con altura completa (evita texto recortado en doble-click)
        self._delegate_carga = EditorAlturaCompletaDelegate(self.ui.treeView_carga_{nombre_qt})
        self.ui.treeView_carga_{nombre_qt}.setItemDelegate(self._delegate_carga)
        self.ui.treeView_carga_{nombre_qt}.setUniformRowHeights(False)

        self._configurar_navegacion_enter()

    def _configurar_navegacion_enter(self):
        from controller.helpers_campos import instalar_navegacion_enter
        instalar_navegacion_enter(self)

    def guardar_registro(self):
        campos_vals = {{}}
        for campo in [{", ".join([f'"{c}"' for c in campos])}]:
            le = self._widget_for_campo(campo)
            if es_campo_habilitado(self, campo):
                val = le.text().strip() if le else ""
                campos_vals[campo] = val
            else:
                campos_vals[campo] = "-"

        for campo, valor in campos_vals.items():
            if es_campo_habilitado(self, campo) and not valor:
                le = self._widget_for_campo(campo)
                QMessageBox.warning(self, "Campo obligatorio", f"El campo «{campo}» no puede estar vacío.")
                if le:
                    le.setFocus()
                    le.selectAll()
                return

        try:
            id_nuevo = self.dao.insertar(**campos_vals)

            fila = [
                QStandardItem(str(campos_vals[c]))
                for c in [{", ".join([f'"{c}"' for c in campos])}]
            ]
            for item in fila:
                item.setData(id_nuevo, Qt.UserRole)
            self.modelo_sesion.appendRow(fila)

            for campo in [{", ".join([f'"{c}"' for c in campos])}]:
                if not es_campo_habilitado(self, campo):
                    continue
                le = self._widget_for_campo(campo)
                if le and debe_limpiar_campo(self, campo):
                    le.clear()

            first_le = self._widget_for_campo("{campos[0]}")
            if first_le:
                first_le.setFocus()
            from controller.helpers_campos import enfocar_campo_seleccionado
            enfocar_campo_seleccionado(self)

            self._toast("Registro guardado correctamente")

        except Exception as e:
            QMessageBox.critical(
                self,
                "Error al guardar",
                str(e),
            )
            

    def _toast(self, mensaje):
        toast = QLabel(mensaje, self)
        toast.setStyleSheet(
            "background-color: #43a047; color: white; padding: 8px 16px;"
            " border-radius: 4px; font-weight: bold;"
        )
        toast.setAlignment(Qt.AlignmentFlag.AlignCenter)
        toast.adjustSize()
        toast.move(
            self.width() // 2 - toast.width() // 2,
            self.height() - 60
        )
        toast.show()
        QTimer.singleShot(2000, toast.deleteLater)

    def _item_editado(self, item):
        if self._actualizando:
            return
        columna = self.modelo_sesion.horizontalHeaderItem(item.column())
        if not columna:
            return
        nombre_col = columna.text()
        nombre_db = self.MAPEO_COLUMNAS_DB.get(nombre_col)
        if not nombre_db:
            return
        fila = item.row()
        index_id = self.modelo_sesion.index(fila, 0)
        id_registro = self.modelo_sesion.data(index_id, Qt.UserRole)
        if not id_registro:
            return
        self._actualizando = True
        self.dao.actualizar(id_registro, nombre_db, item.text())
        self._actualizando = False
{widget_helper_lines}

'''
    return py


# ======================================================================
# DAO
# ======================================================================

def _generar_dao_py(nombre, campos):
    """
    Genera el contenido del archivo DAO.
    """
    nombre_lower = nombre.lower()

    params = ", ".join(campos)
    placeholders = ", ".join(["?"] * len(campos) + ["dsh_registro_automatico()"])
    # Columnas entre comillas dobles para soportar ñ, acentos y espacios en SQLite
    columnas = ", ".join([f'"{c}"' for c in campos]) + ', "registro"'
    valores = ", ".join([f"            {c}" for c in campos])

    dao = f'''import sqlite3
import os
from database.conexion import get_conn

class DatcorrDAO:

    def __init__(self, ruta_db):
        self.ruta_db = ruta_db

    def insertar(self, {params}):
        with get_conn(self.ruta_db) as conn:
            cursor = conn.cursor()

            cursor.execute("""
            INSERT INTO Datcorr_database (
                {columnas}
            )
            VALUES ({placeholders})
            """, (
    {valores}
            ))

            conn.commit()
            id_insertado = cursor.lastrowid
        return id_insertado

    def actualizar(self, id_registro, columna, valor):
        with get_conn(self.ruta_db) as conn:
            cursor = conn.cursor()
            # columna entre comillas para soportar ñ/acentos
            cursor.execute(
            f'UPDATE Datcorr_database SET "{{columna}}" = ? WHERE "id_Datcorr_database" = ?',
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
'''
    return dao


# ======================================================================
# Base de datos SQLite
# ======================================================================

def _crear_db(nombre, campos):
    """
    Crea la base de datos SQLite con la tabla Datcorr_database.
    """
    nombre_upper = nombre.upper()
    ruta_db = os.path.join(obtener_ruta_bases(), f"{nombre_upper}.db")

    # El campo estado es parte del contrato común de DATCORR: el trigger de
    # auditoría depende de él. Se fuerza incluso si el creador es invocado
    # directamente y no a través del diálogo.
    campos = list(campos)
    indice_estado = next(
        (i for i, campo in enumerate(campos)
         if str(campo).casefold() == "estado"),
        None,
    )
    if indice_estado is None:
        campos.append("estado")
    else:
        campos[indice_estado] = "estado"

    columnas_sql = ["id_Datcorr_database INTEGER PRIMARY KEY AUTOINCREMENT"]
    for campo in campos:
        columnas_sql.append(f'"{campo}" TEXT')
    columnas_sql.append("registro TEXT")

    schema = ", ".join(columnas_sql)
    sql = f"CREATE TABLE IF NOT EXISTS Datcorr_database ({schema})"

    with get_conn(ruta_db) as conn:
        conn.execute(sql)
        from controller.auditoria_movimientos import ensure_schema
        ensure_schema(conn)
        conn.commit()

    return ruta_db


# ======================================================================
# Función principal
# ======================================================================

def crear_plantilla(nombre, campos):
    """
    Crea los 4 archivos de una plantilla nueva:
        - ui/plantilla_{nombre}.ui
        - ui/plantilla_{NOMBRE}.py
        - model/datcorr_dao_{nombre}.py
        - bases_g/{NOMBRE}.db

    Args:
        nombre: Nombre de la plantilla (sin espacios, lowercase)
        campos: Lista de nombres de campos (TEXT)

    Returns:
        dict con las rutas de los archivos creados
    """
    nombre_lower = nombre.lower()
    nombre_upper = nombre.upper()
    # Incluir estado en UI, DAO y base para mantenerlos sincronizados y
    # garantizar que las plantillas nuevas tengan auditoría de estados.
    campos = list(campos)
    indice_estado = next(
        (i for i, campo in enumerate(campos)
         if str(campo).casefold() == "estado"),
        None,
    )
    if indice_estado is None:
        campos.append("estado")
    else:
        campos[indice_estado] = "estado"

    base_dir = _ruta_base_archivos()
    ui_dir = os.path.join(base_dir, "ui")
    model_dir = os.path.join(base_dir, "model")

    # Evitar que CREATE TABLE IF NOT EXISTS deje artefactos y esquema
    # desincronizados cuando ya existe una base con el mismo nombre.
    ruta_bases = obtener_ruta_bases()
    ruta_db_existente = os.path.join(ruta_bases, f"{nombre_upper}.db")
    if os.path.exists(ruta_db_existente):
        raise FileExistsError(
            f"Ya existe la base de la plantilla '{nombre_upper}': {ruta_db_existente}"
        )

    os.makedirs(ui_dir, exist_ok=True)
    os.makedirs(model_dir, exist_ok=True)
    os.makedirs(ruta_bases, exist_ok=True)

    # 1. Generar .ui
    ui_path = os.path.join(ui_dir, f"plantilla_{nombre_lower}.ui")
    with open(ui_path, "w", encoding="utf-8") as f:
        f.write(_generar_ui_xml(nombre_lower, campos))

    # 2. Generar .py wrapper
    py_path = os.path.join(ui_dir, f"plantilla_{nombre_upper}.py")
    with open(py_path, "w", encoding="utf-8") as f:
        f.write(_generar_wrapper_py(nombre_lower, campos))

    # 3. Generar DAO
    dao_path = os.path.join(model_dir, f"datcorr_dao_{nombre_lower}.py")
    with open(dao_path, "w", encoding="utf-8") as f:
        f.write(_generar_dao_py(nombre_lower, campos))

    # 4. Crear base de datos
    db_path = _crear_db(nombre_lower, campos)

    return {
        "ui": ui_path,
        "py": py_path,
        "dao": dao_path,
        "db": db_path,
    }
