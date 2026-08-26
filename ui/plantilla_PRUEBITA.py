# ui/plantilla_pruebita.py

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

from model.datcorr_dao_pruebita import DatcorrDAO
from utils import obtener_ruta_bases

from ui.styles import (
    style_messagebox_dark,
    style_lineedit_error,
    style_lineedit_validation,
)

from controller.helpers_campos import aplicar_campos_habilitados, obtener_valor_campo, es_campo_habilitado
from controller.delegates_carga import EditorAlturaCompletaDelegate
from ui.fondo_manager import aplicar_fondo_efecto_actual

try:
    import ui.labels_png_rc
except ImportError:
    pass


def _ruta_ui():
    """Resuelve la ruta del .ui según entorno (desarrollo o producción)."""
    candidatos = []
    try:
        candidatos.append(os.path.join(os.path.dirname(__file__), "plantilla_pruebita.ui"))
    except Exception:
        pass
    if getattr(sys, 'frozen', False):
        exe_dir = os.path.dirname(sys.executable)
        candidatos.append(os.path.join(exe_dir, "ui", "plantilla_pruebita.ui"))
        candidatos.append(os.path.join(exe_dir, "plantilla_pruebita.ui"))
        meipass = getattr(sys, '_MEIPASS', None)
        if meipass:
            candidatos.append(os.path.join(meipass, "ui", "plantilla_pruebita.ui"))
    else:
        try:
            base_proj = os.path.abspath(".")
            candidatos.append(os.path.join(base_proj, "ui", "plantilla_pruebita.ui"))
        except Exception:
            pass
    for p in candidatos:
        if os.path.isfile(p):
            return p
    return candidatos[0] if candidatos else os.path.join(os.path.dirname(__file__), "plantilla_pruebita.ui")


def _ruta_base():
    """Resuelve la carpeta de la base de datos."""
    return obtener_ruta_bases()


class Plantilla(QWidget):
    CAMPOS_CARGA_POR_ORIGEN = {
        "rango": [
            "rango",
            "expediente",
            "caja",
        ],
    }

    MAPEO_COLUMNAS_DB = {
        "Rango": "rango",
        "Expediente": "expediente",
        "Caja": "caja",

    }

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
            self.ui.line_rango.setFocus
        )

        ruta_db = os.path.join(_ruta_base(), f"{self.base_actual}.db")

        self.dao = DatcorrDAO(ruta_db)

        try:
            aplicar_campos_habilitados(self, campos_habilitados)
        except Exception:
            pass
        try:
            aplicar_fondo_efecto_actual(self)
            # Para listas que aceptan fondo, también aplicar al viewport
            from PySide6.QtWidgets import QWidget as _FondoWidget
            for lst in self.findChildren(_FondoWidget):
                from PySide6.QtWidgets import QTreeView, QTableView, QListWidget
                if isinstance(lst, (QTreeView, QTableView, QListWidget)):
                    try:
                        vp = lst.viewport() if hasattr(lst, 'viewport') else lst
                        aplicar_fondo_efecto_actual(vp)
                        # Hacer que el viewport sea transparente para ver el fondo
                        vp.setStyleSheet("background: transparent;")
                    except Exception:
                        pass
        except Exception:
            pass

        self.ui.pushButton_guardar_carga_pruebita.clicked.connect(
            self.guardar_registro
        )

        self.modelo_sesion = QStandardItemModel(self)
        self.modelo_sesion.itemChanged.connect(self._item_editado)
        self.modelo_sesion.setHorizontalHeaderLabels([
"Rango", "Expediente", "Caja"
        ])

        self.ui.treeView_carga_pruebita.setModel(self.modelo_sesion)
        self.ui.treeView_carga_pruebita.setRootIsDecorated(False)
        self.ui.treeView_carga_pruebita.setAlternatingRowColors(True)
        self.ui.treeView_carga_pruebita.setFocusPolicy(Qt.StrongFocus)
        # Delegate para edición con altura completa (evita texto recortado en doble-click)
        self._delegate_carga = EditorAlturaCompletaDelegate(self.ui.treeView_carga_pruebita)
        self.ui.treeView_carga_pruebita.setItemDelegate(self._delegate_carga)
        self.ui.treeView_carga_pruebita.setUniformRowHeights(False)

        self._init_autocompletado()

    def _configurar_navegacion_enter(self):
        campos_orden = [
self.ui.line_rango, self.ui.line_expediente, self.ui.line_caja
        ]
        for i, campo in enumerate(campos_orden):
            if i < len(campos_orden) - 1:
                siguiente = campos_orden[i + 1]
                campo.returnPressed.connect(siguiente.setFocus)

    def guardar_registro(self):
        campos_vals = {}
        for campo in ["rango", "expediente", "caja"]:
            le = getattr(self.ui, f"line_{campo}", None)
            if es_campo_habilitado(self, campo):
                val = le.text().strip() if le else ""
                campos_vals[campo] = val if val else "-"
            else:
                campos_vals[campo] = "-"

        if not any(v and v != "-" for k, v in campos_vals.items() if es_campo_habilitado(self, k)):
            QMessageBox.warning(
                self,
                "Sin datos",
                "Complete al menos un campo para guardar.",
            )
            return

        try:
            id_nuevo = self.dao.insertar(**campos_vals)

            self.modelo_sesion.appendRow([
                QStandardItem(str(campos_vals[c]))
                for c in ["rango", "expediente", "caja"]
            ])

            for campo in ["rango", "expediente", "caja"]:
                if not es_campo_habilitado(self, campo):
                    continue
                le = getattr(self.ui, f"line_{campo}", None)
                if le:
                    le.clear()

            first_le = getattr(self.ui, f"line_rango", None)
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

    def _init_autocompletado(self):
        self.autocomplete_campos = {
            self.ui.line_rango: "rango",
        }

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
            "QListWidget { background-color: #1a1a1a; color: #f0f0f0;"
            " border: 1px solid #333333; font-size: 11px; }"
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

        ruta_db = os.path.join(_ruta_base(), f"{self.base_actual}.db")
        try:
            conn = sqlite3.connect(ruta_db)
            cur = conn.cursor()
            cur.execute(
                f"SELECT DISTINCT {columna} FROM Datcorr_database "
                f"WHERE {columna} LIKE ? LIMIT 30",
                (f"%{texto}%",)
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


    def _cargar_datos_existentes(self):
        try:
            registros = self.dao.obtener_todos()
            self.modelo_sesion.clear()
            self.modelo_sesion.setHorizontalHeaderLabels([
"Rango", "Expediente", "Caja"
            ])
            for reg in registros:
                self.modelo_sesion.appendRow([
                    QStandardItem(str(reg.get(c, "")))
                    for c in ["rango", "expediente", "caja"]
                ])
        except Exception:
            pass
