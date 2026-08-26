# controller/creador_plantillas.py
"""
Generador de plantillas nuevas: .ui (Qt Designer), .py (wrapper), DAO y .db.

Crea los 4 archivos necesarios para que una plantilla sea cargada
automáticamente por cargador_plantillas.py y dialogo_campos_habilitados.py.
"""

import os
import sys
import sqlite3

from utils import obtener_ruta_bases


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
    form_name = f"Form_{nombre_lower}"

    # Generar widgets de campos (label + line_edit)
    items_labels = ""
    items_lines = ""
    row = 0
    for campo in campos:
        label_name = f"label_{campo}"
        line_name = f"line_{campo}"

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
        <width>300</width>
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

    # Fila del botón guardar
    btn_name = f"pushButton_guardar_carga_{nombre_lower}"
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

    # Fila del treeview
    tree_name = f"treeView_carga_{nombre_lower}"
    items_lines += f'''    <item row="{row}" column="0" colspan="2">
     <widget class="QTreeView" name="{tree_name}">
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
    <width>980</width>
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

    # Autocompletado (primer campo de texto)
    autocomplete_lines = ""
    if campos:
        autocomplete_lines = f"""
    def _init_autocompletado(self):
        self.autocomplete_campos = {{
            self.ui.line_{campos[0]}: "{campos[0]}",
        }}

        self._timer_autocomplete = QTimer(self)
        self._timer_autocomplete.setSingleShot(True)
        self._timer_autocomplete.timeout.connect(
            self._ejecutar_busqueda_autocomplete
        )

        self._texto_pendiente = ""
        self._lineedit_pendiente = None

        self.lista_autocomplete = QListWidget(self)
        self.lista_autocomplete.setWindowFlags(
            Qt.Popup | Qt.FramelessWindowHint
        )
        self.lista_autocomplete.setMaximumHeight(150)
        self.lista_autocomplete.setStyleSheet(
            "QListWidget {{ background-color: #1a1a1a; color: #f0f0f0;"
            " border: 1px solid #333333; font-size: 11px; }}"
        )
        self.lista_autocomplete.itemClicked.connect(
            self._seleccionar_autocomplete
        )

        for le in self.autocomplete_campos:
            le.textChanged.connect(
                lambda text, widget=le: self._iniciar_busqueda_autocomplete(text, widget)
            )
            le.installEventFilter(self)

    def _iniciar_busqueda_autocomplete(self, text, widget):
        self._texto_pendiente = text
        self._lineedit_pendiente = widget
        self._timer_autocomplete.start(300)

    def _ejecutar_busqueda_autocomplete(self):
        texto = self._texto_pendiente
        widget = self._lineedit_pendiente
        if not texto or not widget:
            self.lista_autocomplete.hide()
            return

        columna = self.autocomplete_campos.get(widget)
        if not columna:
            return

        ruta_db = os.path.join(_ruta_base(), f"{{self.base_actual}}.db")
        try:
            conn = sqlite3.connect(ruta_db)
            cur = conn.cursor()
            cur.execute(
                f"SELECT DISTINCT {{columna}} FROM Datcorr_database "
                f"WHERE {{columna}} LIKE ? LIMIT 30",
                (f"%{{texto}}%",)
            )
            resultados = [r[0] for r in cur.fetchall() if r[0]]
            conn.close()
        except Exception:
            resultados = []

        self.lista_autocomplete.clear()
        if not resultados:
            self.lista_autocomplete.hide()
            return

        for r in resultados:
            self.lista_autocomplete.addItem(str(r))

        pos = widget.mapToGlobal(widget.rect().bottomLeft())
        self.lista_autocomplete.move(pos)
        self.lista_autocomplete.show()
        self.lista_autocomplete.setFocus()

    def _seleccionar_autocomplete(self, item):
        if self._lineedit_pendiente:
            self._lineedit_pendiente.setText(item.text())
        self.lista_autocomplete.hide()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress:
            if event.key() == Qt.Key_Escape:
                self.lista_autocomplete.hide()
                return True
        return super().eventFilter(obj, event)
"""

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

from controller.helpers_campos import aplicar_campos_habilitados, obtener_valor_campo, es_campo_habilitado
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

        self._configurar_navegacion_enter()

        QTimer.singleShot(
            0,
            self.ui.line_{campos[0]}.setFocus
        )

        ruta_db = os.path.join(_ruta_base(), f"{{self.base_actual}}.db")

        self.dao = DatcorrDAO(ruta_db)

        try:
            aplicar_campos_habilitados(self, campos_habilitados)
        except Exception:
            pass

        self.ui.pushButton_guardar_carga_{nombre_lower}.clicked.connect(
            self.guardar_registro
        )

        self.modelo_sesion = QStandardItemModel(self)
        self.modelo_sesion.itemChanged.connect(self._item_editado)
        self.modelo_sesion.setHorizontalHeaderLabels([
{headers}
        ])

        self.ui.treeView_carga_{nombre_lower}.setModel(self.modelo_sesion)
        self.ui.treeView_carga_{nombre_lower}.setRootIsDecorated(False)
        self.ui.treeView_carga_{nombre_lower}.setAlternatingRowColors(True)
        self.ui.treeView_carga_{nombre_lower}.setFocusPolicy(Qt.StrongFocus)
        # Delegate para edición con altura completa (evita texto recortado en doble-click)
        self._delegate_carga = EditorAlturaCompletaDelegate(self.ui.treeView_carga_{nombre_lower})
        self.ui.treeView_carga_{nombre_lower}.setItemDelegate(self._delegate_carga)
        self.ui.treeView_carga_{nombre_lower}.setUniformRowHeights(False)

        self._init_autocompletado()

    def _configurar_navegacion_enter(self):
        campos_orden = [
{", ".join([f"self.ui.line_{c}" for c in campos])}
        ]
        for i, campo in enumerate(campos_orden):
            if i < len(campos_orden) - 1:
                siguiente = campos_orden[i + 1]
                campo.returnPressed.connect(siguiente.setFocus)

    def guardar_registro(self):
        campos_vals = {{}}
        for campo in [{", ".join([f'"{c}"' for c in campos])}]:
            le = getattr(self.ui, f"line_{{campo}}", None)
            if es_campo_habilitado(self, campo):
                val = le.text().strip() if le else ""
                campos_vals[campo] = val if val else "-"
            else:
                campos_vals[campo] = "-"

        # Validar al menos un campo habilitado con valor real (no "-" ni vacío)
        if not any(v and v != "-" for k, v in campos_vals.items() if es_campo_habilitado(self, k)):
            QMessageBox.warning(
                self,
                "Sin datos",
                "Complete al menos un campo habilitado para guardar.",
            )
            return

        try:
            id_nuevo = self.dao.insertar(**campos_vals)

            self.modelo_sesion.appendRow([
                QStandardItem(str(campos_vals[c]))
                for c in [{", ".join([f'"{c}"' for c in campos])}]
            ])

            for campo in [{", ".join([f'"{c}"' for c in campos])}]:
                if not es_campo_habilitado(self, campo):
                    continue
                le = getattr(self.ui, f"line_{{campo}}", None)
                if le:
                    le.clear()

            first_le = getattr(self.ui, f"line_{campos[0]}", None)
            if first_le:
                first_le.setFocus()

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
{autocomplete_lines}

    def _cargar_datos_existentes(self):
        try:
            registros = self.dao.obtener_todos()
            self.modelo_sesion.clear()
            self.modelo_sesion.setHorizontalHeaderLabels([
{headers}
            ])
            for reg in registros:
                self.modelo_sesion.appendRow([
                    QStandardItem(str(reg.get(c, "")))
                    for c in [{", ".join([f'"{c}"' for c in campos])}]
                ])
        except Exception:
            pass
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
    placeholders = ", ".join(["?"] * len(campos) + ["datetime('now','localtime')"])
    columnas = ", ".join(campos) + ", registro"
    valores = ", ".join([f"            {c}" for c in campos])

    dao = f'''import sqlite3
import os

class DatcorrDAO:

    def __init__(self, ruta_db):
        self.ruta_db = ruta_db

    def insertar(self, {params}):
        conn = sqlite3.connect(self.ruta_db)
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
        conn.close()
        return id_insertado

    def actualizar(self, id_registro, columna, valor):
        conn = sqlite3.connect(self.ruta_db)
        cursor = conn.cursor()
        cursor.execute(
            f"UPDATE Datcorr_database SET {{columna}} = ? WHERE id_Datcorr_database = ?",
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

    columnas_sql = ["id_Datcorr_database INTEGER PRIMARY KEY AUTOINCREMENT"]
    for campo in campos:
        columnas_sql.append(f'"{campo}" TEXT')
    columnas_sql.append("registro TEXT")

    schema = ", ".join(columnas_sql)
    sql = f"CREATE TABLE IF NOT EXISTS Datcorr_database ({schema})"

    conn = sqlite3.connect(ruta_db)
    conn.execute(sql)
    conn.commit()
    conn.close()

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

    base_dir = _ruta_base_archivos()
    ui_dir = os.path.join(base_dir, "ui")
    model_dir = os.path.join(base_dir, "model")

    os.makedirs(ui_dir, exist_ok=True)
    os.makedirs(model_dir, exist_ok=True)
    os.makedirs(obtener_ruta_bases(), exist_ok=True)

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
