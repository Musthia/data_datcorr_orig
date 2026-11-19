# controller/dialogo_campos_habilitados.py
"""
Diálogo para elegir qué campos habilitar en la plantilla de carga.
Los campos deshabilitados se guardarán automáticamente como "-".
"""

import os
import sqlite3
from database.conexion import get_conn
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QCheckBox, QPushButton, QScrollArea, QWidget,
    QMessageBox, QComboBox, QLineEdit
)
from PySide6.QtCore import Qt

from ui.styles import (
    style_combobox_dark,
    style_combobox_light,
    style_dialog_dark,
    style_dialog_light,
    style_pushbutton_dark,
    style_pushbutton_light,
)
from ui.fondo_manager import aplicar_fondo_efecto_actual
from utils import obtener_ruta_bases


def _es_claro():
    try:
        from ui.theme import _obtener_tema
        return _obtener_tema() == "light"
    except Exception:
        return False


def _dialog_style():
    return style_dialog_light() if _es_claro() else style_dialog_dark()


def _push_style():
    return style_pushbutton_light() if _es_claro() else style_pushbutton_dark()


def _scroll_style():
    if _es_claro():
        return (
            "QScrollArea { background: transparent; border: 1px solid #d0d0ca; border-radius: 6px; }"
            "QScrollBar:vertical { background: #e8e8e2; width: 8px; }"
            "QScrollBar::handle:vertical { background: #c8c8c2; border-radius: 4px; }"
            "QScrollBar::handle:vertical:hover { background: #a0a09a; }"
        )
    return (
        "QScrollArea { background: transparent; border: 1px solid #333333; border-radius: 6px; }"
        "QScrollBar:vertical { background: #1a1a1a; width: 8px; }"
        "QScrollBar::handle:vertical { background: #3a3a3a; border-radius: 4px; }"
    )


def _checkbox_style():
    if _es_claro():
        return (
            "QCheckBox { color: #2d2d2d; spacing: 8px; padding: 4px; background: transparent; }"
            "QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid #c0c0ba; border-radius: 3px; background: #ffffff; }"
            "QCheckBox::indicator:checked { background: #2979b9; border: 1px solid #2979b9; }"
        )
    return (
        "QCheckBox { color: #f0f0f0; spacing: 8px; padding: 4px; background: transparent; }"
        "QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid #555555; border-radius: 3px; background: #1a1a1a; }"
        "QCheckBox::indicator:checked { background: #3daee9; border: 1px solid #3daee9; }"
    )


def _obtener_columnas_db(nombre_base):
    """Obtiene columnas reales de la tabla Datcorr_database para la base."""
    ruta_db = os.path.join(obtener_ruta_bases(), f"{nombre_base}.db")
    if not os.path.exists(ruta_db):
        return []
    try:
        with get_conn(ruta_db) as conn:
            cur = conn.cursor()
            cur.execute("PRAGMA table_info(Datcorr_database)")
            cols = [row[1] for row in cur.fetchall()]
        # Filtrar PK y registro automático si se desea mostrar, pero incluir todo excepto id
        excluir = {"id_Datcorr_database", "id_datcorr_database", "id", "registro"}
        return [c for c in cols if c not in excluir]
    except Exception:
        return []


def _obtener_campos_plantilla(nombre_base):
    """
    Intenta obtener los campos desde la plantilla (MAPEO_COLUMNAS_DB o CAMPOS_CARGA_POR_ORIGEN),
    si no, usa las columnas de la DB.
    Retorna lista de (db_col, display_name).
    """
    # Una plantilla editada debe usar su manifiesto/esquema actual, no el
    # MAPEO_COLUMNAS_DB histórico que puede contener nombres ya remapeados.
    try:
        from controller.gestor_plantillas import get_fields, manifest_path
        if manifest_path(nombre_base).is_file():
            return [(field.name, field.label) for field in get_fields(nombre_base)]
    except Exception:
        pass

    try:
        from controller.cargador_plantillas import _cargar_modulo_desde_disco
        import importlib
        mod = None
        try:
            mod = importlib.import_module(f"ui.plantilla_{nombre_base}")
        except ModuleNotFoundError:
            mod = _cargar_modulo_desde_disco(nombre_base)
        if mod and hasattr(mod, "Plantilla") and hasattr(mod.Plantilla, "MAPEO_COLUMNAS_DB"):
            mapeo = mod.Plantilla.MAPEO_COLUMNAS_DB
            # Invertir: db_col -> display
            # mapeo es {"Denominación": "denominacion", ...} -> queremos list de (db_col, display)
            result = []
            for display, db_col in mapeo.items():
                result.append((db_col, display))
            # También asegurar que estén todas las columnas DB que aparecen en el mapeo + las no mapeadas
            db_cols = _obtener_columnas_db(nombre_base)
            for c in db_cols:
                if c not in [r[0] for r in result]:
                    result.append((c, c))
            return result
    except Exception:
        pass

    # Fallback: usar columnas DB directamente
    db_cols = _obtener_columnas_db(nombre_base)
    return [(c, c) for c in db_cols]


class DialogoCamposHabilitados(QDialog):
    def __init__(self, nombre_base, parent=None):
        super().__init__(parent)
        self.nombre_base = nombre_base
        self.campos_habilitados = None  # set de db_col habilitados

        self.setWindowTitle(f"Campos habilitados — {nombre_base}")
        self.setMinimumSize(380, 420)
        self.resize(420, 520)
        self.setStyleSheet(_dialog_style())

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
        self.setWindowModality(Qt.WindowModality.ApplicationModal)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(12, 12, 12, 12)

        # Título
        titulo = QLabel(f"Seleccione campos a habilitar para\n<b>{nombre_base}</b>")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        titulo.setStyleSheet(
            "color: #1a1a1a; font-size: 13px; padding: 6px; background: transparent;" if _es_claro()
            else "color: #ffffff; font-size: 13px; padding: 6px; background: transparent;"
        )
        titulo.setWordWrap(True)
        layout.addWidget(titulo)

        info = QLabel("Los campos deshabilitados se guardarán automáticamente como \"-\"")
        info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        info.setStyleSheet(
            "color: #5a5a5a; font-style: italic; font-size: 11px; background: transparent;" if _es_claro()
            else "color: #999999; font-style: italic; font-size: 11px; background: transparent;"
        )
        layout.addWidget(info)

        # Botones seleccionar/deseleccionar
        fila_sel = QHBoxLayout()
        self.btn_todos = QPushButton("Todos")
        self.btn_todos.setStyleSheet(_push_style())
        self.btn_todos.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_todos.clicked.connect(self._seleccionar_todos)
        fila_sel.addWidget(self.btn_todos)

        self.btn_ninguno = QPushButton("Ninguno")
        self.btn_ninguno.setStyleSheet(_push_style())
        self.btn_ninguno.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_ninguno.clicked.connect(self._deseleccionar_todos)
        fila_sel.addWidget(self.btn_ninguno)
        fila_sel.addStretch(1)
        layout.addLayout(fila_sel)

        # Scroll con checkboxes
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet(_scroll_style())
        self.contenedor_checks = QWidget()
        self.layout_checks = QVBoxLayout(self.contenedor_checks)
        self.layout_checks.setSpacing(4)
        self.layout_checks.setContentsMargins(8, 8, 8, 8)
        self.scroll.setWidget(self.contenedor_checks)
        layout.addWidget(self.scroll)

        self.checks = {}  # db_col -> QCheckBox
        self.combo_estado = None  # QComboBox para estado si existe
        self.estado_existe = False
        self.edit_caratula = None  # QLineEdit para caratula si existe
        self.caratula_existe = False

        campos = _obtener_campos_plantilla(nombre_base)
        if not campos:
            lbl = QLabel("No se encontraron campos para esta plantilla.")
            lbl.setStyleSheet("color: #b71c1c; background: transparent;" if _es_claro() else "color: #e53935; background: transparent;")
            self.layout_checks.addWidget(lbl)
        else:
            # Ordenar: primero los más comunes (caja, estado, etc. al inicio)
            orden_prioridad = ["caja", "estado", "ingreso", "egreso", "registro", "caratula", "denominacion", "documento"]
            def sort_key(x):
                db_col = x[0]
                try:
                    return orden_prioridad.index(db_col)
                except ValueError:
                    return 999
            campos_sorted = sorted(campos, key=sort_key)
            for db_col, display in campos_sorted:
                if db_col.lower() == "caratula":
                    self.caratula_existe = True
                    # Carátula siempre habilitada, texto predefinido = nombre base en mayúsculas
                    fila = QWidget()
                    fila.setStyleSheet("background: transparent;")
                    lay = QHBoxLayout(fila)
                    lay.setContentsMargins(4, 2, 4, 2)
                    lay.setSpacing(8)
                    lbl = QLabel(f"{display}  ({db_col})  →")
                    lbl.setStyleSheet("color: #2d2d2d; font-weight: bold; background: transparent;" if _es_claro() else "color: #f0f0f0; font-weight: bold; background: transparent;")
                    lay.addWidget(lbl)
                    edit = QLineEdit()
                    edit.setText(self.nombre_base.upper())
                    edit.setPlaceholderText(self.nombre_base.upper())
                    edit.setMinimumWidth(140)
                    edit.setCursor(Qt.CursorShape.IBeamCursor)
                    try:
                        # estilo acorde al tema
                        if _es_claro():
                            edit.setStyleSheet("QLineEdit { background-color: #ffffff; color: #2d2d2d; border: 1px solid #c0c0ba; padding: 4px; font-size: 12px; } QLineEdit:focus { border: 1px solid #2979b9; }")
                        else:
                            edit.setStyleSheet("QLineEdit { background-color: #1a1a1a; color: #f0f0f0; border: 1px solid #333333; padding: 4px; font-size: 12px; } QLineEdit:focus { border: 1px solid #3daee9; }")
                    except Exception:
                        pass
                    lay.addWidget(edit)
                    lay.addStretch(1)
                    hint = QLabel("siempre habilitado")
                    hint.setStyleSheet("color: #6a6a6a; font-size: 10px; font-style: italic; background: transparent;" if _es_claro() else "color: #888888; font-size: 10px; font-style: italic; background: transparent;")
                    lay.addWidget(hint)
                    self.layout_checks.addWidget(fila)
                    self.edit_caratula = edit
                    continue
                if db_col.lower() == "estado":
                    self.estado_existe = True
                    # Estado siempre habilitado, con ComboBox DATCORR/VERIFICADO
                    fila = QWidget()
                    fila.setStyleSheet("background: transparent;")
                    lay = QHBoxLayout(fila)
                    lay.setContentsMargins(4, 2, 4, 2)
                    lay.setSpacing(8)
                    lbl = QLabel(f"{display}  ({db_col})  →")
                    lbl.setStyleSheet("color: #2d2d2d; font-weight: bold; background: transparent;" if _es_claro() else "color: #f0f0f0; font-weight: bold; background: transparent;")
                    lay.addWidget(lbl)
                    combo = QComboBox()
                    combo.addItems(["DATCORR", "VERIFICADO"])
                    combo.setCurrentText("DATCORR")
                    # estilo combobox según tema
                    try:
                        combo.setStyleSheet(style_combobox_light() if _es_claro() else style_combobox_dark())
                    except Exception:
                        pass
                    combo.setCursor(Qt.CursorShape.PointingHandCursor)
                    combo.setMinimumWidth(140)
                    lay.addWidget(combo)
                    lay.addStretch(1)
                    # hint
                    hint = QLabel("siempre habilitado")
                    hint.setStyleSheet("color: #6a6a6a; font-size: 10px; font-style: italic; background: transparent;" if _es_claro() else "color: #888888; font-size: 10px; font-style: italic; background: transparent;")
                    lay.addWidget(hint)
                    self.layout_checks.addWidget(fila)
                    self.combo_estado = combo
                    # no se agrega a self.checks, siempre habilitado
                    continue
                # No permitir deshabilitar 'registro' si es automático, pero igual lo mostramos desmarcable con aviso
                cb = QCheckBox(f"{display}  ({db_col})")
                cb.setChecked(True)  # por defecto todos habilitados
                cb.setStyleSheet(_checkbox_style())
                cb.setCursor(Qt.CursorShape.PointingHandCursor)
                # Guardar db_col en property
                cb.setProperty("db_col", db_col)
                self.layout_checks.addWidget(cb)
                self.checks[db_col] = cb

        self.layout_checks.addStretch(1)

        # Botones Aceptar/Cancelar
        fila_btn = QHBoxLayout()
        fila_btn.addStretch(1)
        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_cancelar.setStyleSheet(_push_style())
        self.btn_cancelar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cancelar.clicked.connect(self.reject)
        fila_btn.addWidget(self.btn_cancelar)

        self.btn_aceptar = QPushButton("Aceptar")
        self.btn_aceptar.setStyleSheet(_push_style())
        self.btn_aceptar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_aceptar.clicked.connect(self.accept)
        # Enter no debe cerrar accidentalmente, pero Aceptar sí es default
        self.btn_aceptar.setAutoDefault(False)
        self.btn_aceptar.setDefault(False)
        fila_btn.addWidget(self.btn_aceptar)

        layout.addLayout(fila_btn)

    def _seleccionar_todos(self):
        for cb in self.checks.values():
            cb.setChecked(True)

    def _deseleccionar_todos(self):
        for cb in self.checks.values():
            cb.setChecked(False)

    def accept(self):
        habilitados = {db_col for db_col, cb in self.checks.items() if cb.isChecked()}
        # Estado siempre habilitado si existe (con valor del combobox)
        if getattr(self, 'estado_existe', False):
            habilitados.add("estado")
        # Carátula siempre habilitada si existe (con texto predefinido base.upper())
        if getattr(self, 'caratula_existe', False):
            habilitados.add("caratula")
        if not habilitados:
            QMessageBox.warning(self, "Sin campos", "Debe habilitar al menos un campo.")
            return
        self.campos_habilitados = habilitados
        super().accept()

    def get_campos_habilitados(self):
        """Retorna set de db_col habilitados o None si se canceló."""
        return self.campos_habilitados

    def get_valor_estado(self):
        """Retorna DATCORR o VERIFICADO si existe campo estado, si no None."""
        if getattr(self, 'combo_estado', None) is not None:
            try:
                return self.combo_estado.currentText().strip()
            except Exception:
                return "DATCORR"
        return None

    def get_valor_caratula(self):
        """Retorna texto predefinido para carátula (BASE.upper()) si existe, si no None."""
        if getattr(self, 'caratula_existe', False):
            try:
                if getattr(self, 'edit_caratula', None) is not None:
                    txt = self.edit_caratula.text().strip()
                    return txt if txt else self.nombre_base.upper()
                return self.nombre_base.upper()
            except Exception:
                return self.nombre_base.upper()
        return None