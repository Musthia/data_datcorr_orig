# ui/plantilla_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.py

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
    from model.datcorr_dao_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino import DatcorrDAO
except ImportError:
    import importlib.util
    _dao_candidates = []
    if getattr(sys, 'frozen', False):
        _exe_dir = os.path.dirname(sys.executable)
        _dao_candidates.append(os.path.join(_exe_dir, "model", "datcorr_dao_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.py"))
        _meipass = getattr(sys, '_MEIPASS', None)
        if _meipass:
            _dao_candidates.append(os.path.join(_meipass, "model", "datcorr_dao_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.py"))
    _dao_candidates.append(os.path.join(os.path.dirname(__file__), "..", "model", "datcorr_dao_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.py"))
    _dao_candidates.append(os.path.join(os.path.abspath("."), "model", "datcorr_dao_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.py"))
    _DaoMod = None
    for _p in _dao_candidates:
        if os.path.isfile(_p):
            _spec = importlib.util.spec_from_file_location("model.datcorr_dao_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino", _p)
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
        candidatos.append(os.path.join(os.path.dirname(__file__), "plantilla_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.ui"))
    except Exception:
        pass
    if getattr(sys, 'frozen', False):
        exe_dir = os.path.dirname(sys.executable)
        candidatos.append(os.path.join(exe_dir, "ui", "plantilla_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.ui"))
        candidatos.append(os.path.join(exe_dir, "plantilla_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.ui"))
        meipass = getattr(sys, '_MEIPASS', None)
        if meipass:
            candidatos.append(os.path.join(meipass, "ui", "plantilla_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.ui"))
    else:
        try:
            base_proj = os.path.abspath(".")
            candidatos.append(os.path.join(base_proj, "ui", "plantilla_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.ui"))
        except Exception:
            pass
    for p in candidatos:
        if os.path.isfile(p):
            return p
    return candidatos[0] if candidatos else os.path.join(os.path.dirname(__file__), "plantilla_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.ui")


def _ruta_base():
    """Resuelve la carpeta de la base de datos."""
    return obtener_ruta_bases()


class Plantilla(QWidget):
    CAMPOS_CARGA_POR_ORIGEN = {
        "ubicacion": [
            "ubicacion",
            "n_caja_cliente",
            "cliente",
            "observaciones",
            "estado",
            "egreso",
        ],
    }

    MAPEO_COLUMNAS_DB = {
        "Ubicacion": "ubicacion",
        "N Caja Cliente": "n_caja_cliente",
        "Cliente": "cliente",
        "Observaciones": "observaciones",
        "Estado": "estado",
        "Egreso": "egreso",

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

        w_first = self._widget_for_campo("ubicacion")
        if w_first:
            QTimer.singleShot(0, w_first.setFocus)

        ruta_db = os.path.join(_ruta_base(), f"{self.base_actual}.db")

        self.dao = DatcorrDAO(ruta_db)

        try:
            aplicar_campos_habilitados(self, campos_habilitados)
        except Exception:
            pass

        # Checks "mantener valor" por input (activado = conserva, sin check = limpia).
        # Dinámicos: pueden activarse/desactivarse en cualquier momento de la carga.
        try:
            instalar_checks_mantener(self, [(c, self._widget_for_campo(c)) for c in ["ubicacion", "n_caja_cliente", "cliente", "observaciones", "estado", "egreso"]])
        except Exception:
            pass

        self.ui.pushButton_guardar_carga_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.clicked.connect(
            self.guardar_registro
        )

        self.modelo_sesion = QStandardItemModel(self)
        self.modelo_sesion.itemChanged.connect(self._item_editado)
        self.modelo_sesion.setHorizontalHeaderLabels([
"Ubicacion", "N Caja Cliente", "Cliente", "Observaciones", "Estado", "Egreso"
        ])

        self.ui.treeView_carga_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.setModel(self.modelo_sesion)
        self.ui.treeView_carga_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.setRootIsDecorated(False)
        self.ui.treeView_carga_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.setAlternatingRowColors(True)
        self.ui.treeView_carga_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.setFocusPolicy(Qt.StrongFocus)
        # Delegate para edición con altura completa (evita texto recortado en doble-click)
        self._delegate_carga = EditorAlturaCompletaDelegate(self.ui.treeView_carga_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino)
        self.ui.treeView_carga_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.setItemDelegate(self._delegate_carga)
        self.ui.treeView_carga_alondra_saltos_mocona_escribania_gestion_gastronomico_esm_entretenimiento_itacuara_casino.setUniformRowHeights(False)

    def _configurar_navegacion_enter(self):
        campos_orden = [
self._widget_for_campo("ubicacion"), self._widget_for_campo("n_caja_cliente"), self._widget_for_campo("cliente"), self._widget_for_campo("observaciones"), self._widget_for_campo("estado"), self._widget_for_campo("egreso")
        ]
        campos_orden = [c for c in campos_orden if c is not None]
        for i, campo in enumerate(campos_orden):
            if i < len(campos_orden) - 1:
                siguiente = campos_orden[i + 1]
                campo.returnPressed.connect(siguiente.setFocus)

    def guardar_registro(self):
        campos_vals = {}
        for campo in ["ubicacion", "n_caja_cliente", "cliente", "observaciones", "estado", "egreso"]:
            le = self._widget_for_campo(campo)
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
                for c in ["ubicacion", "n_caja_cliente", "cliente", "observaciones", "estado", "egreso"]
            ])

            for campo in ["ubicacion", "n_caja_cliente", "cliente", "observaciones", "estado", "egreso"]:
                if not es_campo_habilitado(self, campo):
                    continue
                le = self._widget_for_campo(campo)
                if le and debe_limpiar_campo(self, campo):
                    le.clear()

            first_le = self._widget_for_campo("ubicacion")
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

    def _widget_for_campo(self, campo):
        """Mapea db_col con ñ a widget ASCII (año->line_ano), con fallback a line_{campo}"""
        sanit = campo
        try:
            import unicodedata
            norm = unicodedata.normalize('NFD', campo)
            sanit = norm.encode('ascii','ignore').decode('ascii')
            sanit = ''.join(c if c.isalnum() or c=='_' else '_' for c in sanit).lower() or campo
        except Exception:
            sanit = campo.replace('ñ','n').replace('Ñ','N')
        for cand in [f"line_{sanit}", f"line_{campo}"]:
            w = getattr(self.ui, cand, None)
            if w is not None:
                return w
        # fallback findChild
        for w in self.findChildren(QWidget):
            try:
                from PySide6.QtWidgets import QLineEdit
                if isinstance(w, QLineEdit) and w.objectName() in (f"line_{sanit}", f"line_{campo}"):
                    return w
            except Exception:
                pass
        return None


    def _cargar_datos_existentes(self):
        try:
            registros = self.dao.obtener_todos()
            self.modelo_sesion.clear()
            self.modelo_sesion.setHorizontalHeaderLabels([
"Ubicacion", "N Caja Cliente", "Cliente", "Observaciones", "Estado", "Egreso"
            ])
            for reg in registros:
                self.modelo_sesion.appendRow([
                    QStandardItem(str(reg.get(c, "")))
                    for c in ["ubicacion", "n_caja_cliente", "cliente", "observaciones", "estado", "egreso"]
                ])
        except Exception:
            pass
