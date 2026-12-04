# controller/helpers_campos.py
"""
Helpers para aplicar campos habilitados/deshabilitados en plantillas.
Los campos deshabilitados se guardan automáticamente como "-".
"""

from PySide6.QtCore import QEvent, QObject, QTimer, Qt
from PySide6.QtWidgets import QLineEdit
import unicodedata
from database.conexion import get_conn


def _sanitize_widget_col(col):
    """Convierte db_col con ñ/acentos a nombre de widget ASCII: año -> ano"""
    try:
        norm = unicodedata.normalize('NFD', col)
        ascii_col = norm.encode('ascii', 'ignore').decode('ascii')
        return ascii_col if ascii_col else col
    except Exception:
        return col.replace("ñ", "n").replace("Ñ", "N")


def aplicar_campos_habilitados(plantilla, campos_habilitados):
    """Deshabilita QLineEdit no seleccionados y los guarda como '-'."""
    if campos_habilitados is None:
        plantilla.campos_habilitados = None
        return

    habilitados = set(campos_habilitados)
    plantilla.campos_habilitados = habilitados
    for db_col in _todos_columnas_posibles(plantilla):
        widget = None
        sanit = _sanitize_widget_col(db_col)
        sanit_lower = sanit.lower()
        db_lower = db_col.lower()
        alias = {
            "ultimo_movimiento": "line_ult_mov",
            "hh_cc": "line_hh_cc",
            "n_lote": "line_n_lote",
            "timbrado_fiscal": "line_timbrado_fiscal",
            "nombre_apellido": "line_nombre_apellido",
            "año": "line_ano",
            "anio": "line_anio_listado_nuevo",
            "señal": "line_senal",
            "carpetas": "line_carpetas_listado_nuevo",
            "caja": "line_caja_listado_nuevo",
            "observacion": "line_observaciones_listado_nuevo",
            "prefijo": "line_prefijo_listado_nuevo",
            "legajo": "line_legajo_listado_nuevo",
            "legajoo": "line_legajo_listado_nuevo",
            "localidad": "line_localidad_listado_nuevo",
            "entidad": "line_entidad_listado_nuevo",
            "expediente": "line_expediente_listado_nuevo",
            "documento": "line_documento_listado_nuevo",
            "estado": "line_estado_listado_nuevo",
            "ingreso": "line_ingreso_listado_nuevo",
            "egreso": "line_egreso_listado_nuevo",
        }
        nombres_a_probar = []
        if db_col in alias:
            nombres_a_probar.append(alias[db_col])
        nombres_a_probar.extend([
            f"line_{sanit}", f"line_{sanit_lower}", f"line_{db_col}",
            f"line_{db_lower}",
        ])
        mapeo = getattr(plantilla, "MAPEO_COLUMNAS_DB", {})
        for display, mapped in mapeo.items():
            if mapped == db_col:
                nombres_a_probar.extend([
                    f"line_{_sanitize_widget_col(display)}",
                    f"line_{str(display).lower()}",
                ])
        for candidate in dict.fromkeys(nombres_a_probar):
            widget = _find_line_edit(plantilla, candidate)
            if widget is not None:
                break
        if widget is None:
            continue
        if db_col not in habilitados:
            if widget.property("_orig_style_saved") is not True:
                widget.setProperty("_orig_style", widget.styleSheet())
                widget.setProperty("_orig_style_saved", True)
            widget.setText("-")
            widget.setEnabled(False)
            widget.setReadOnly(True)
            obj = widget.objectName()
            widget.setStyleSheet(
                "QLineEdit#%s:disabled { background-color: #321010; color: #ffdddd; "
                "border: 2px solid #ff5555; font-weight: bold; font-style: italic; "
                "padding: 4px 10px; selection-background-color: #4a1a1a; }"
                "QLineEdit#%s:disabled:hover { border: 2px solid #ff7777; }"
                % (obj, obj)
            )
            try:
                widget.style().unpolish(widget)
                widget.style().polish(widget)
                widget.update()
            except Exception:
                pass
        else:
            widget.setEnabled(True)
            widget.setReadOnly(False)
            if widget.text() == "-":
                widget.clear()
            try:
                orig = widget.property("_orig_style")
                widget.setStyleSheet(orig if isinstance(orig, str) else "")
                widget.setProperty("_orig_style_saved", False)
                widget.style().unpolish(widget)
                widget.style().polish(widget)
                widget.update()
            except Exception:
                pass


def _find_line_edit(plantilla, object_name):
    ui = getattr(plantilla, "ui", plantilla)
    widget = getattr(ui, object_name, None)
    if isinstance(widget, QLineEdit):
        return widget
    for candidate in plantilla.findChildren(QLineEdit):
        if candidate.objectName() == object_name:
            return candidate
    return None


def _todos_columnas_posibles(plantilla):
    """Obtiene todas las db_cols posibles desde MAPEO o DB."""
    cols = set()
    if hasattr(plantilla, "MAPEO_COLUMNAS_DB"):
        cols.update(plantilla.MAPEO_COLUMNAS_DB.values())
    if hasattr(plantilla, "dao") and hasattr(plantilla.dao, "ruta_db"):
        try:
            import os
            ruta = plantilla.dao.ruta_db
            if os.path.exists(ruta):
                with get_conn(ruta) as conn:
                    for row in conn.execute("PRAGMA table_info(Datcorr_database)").fetchall():
                        if row[1] not in ("id_Datcorr_database", "id_datcorr_database", "id"):
                            cols.add(row[1])
        except Exception:
            pass
    return cols


def obtener_valor_campo(plantilla, db_col, widget):
    """Retorna '-' para un campo deshabilitado o vacío."""
    habilitados = getattr(plantilla, "campos_habilitados", None)
    if habilitados is not None and db_col not in habilitados:
        return "-"
    if widget is None:
        return "-"
    try:
        texto = widget.text().strip()
        return texto if texto else "-"
    except Exception:
        return "-"


def es_campo_habilitado(plantilla, db_col):
    habilitados = getattr(plantilla, "campos_habilitados", None)
    return habilitados is None or db_col in habilitados


def instalar_checks_mantener(plantilla, pares):
    """Instala check de mantener y check exclusivo de retorno de foco."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QCheckBox, QGridLayout, QHBoxLayout, QWidget

    checks = dict(getattr(plantilla, "_checks_mantener", None) or {})
    focos_anteriores = dict(getattr(plantilla, "_checks_foco", None) or {})
    root = getattr(plantilla, "ui", plantilla)
    contenedores = set()
    for anterior in list(checks.values()) + list(focos_anteriores.values()):
        try:
            container = anterior.parentWidget()
            if container is not None and container not in contenedores:
                contenedores.add(container)
                grid_vieja = _grid_que_contiene(root, container)
                if grid_vieja is not None:
                    grid_vieja.removeWidget(container)
                container.deleteLater()
            elif anterior is not None:
                anterior.deleteLater()
        except Exception:
            pass
    checks = {}
    checks_foco = {}
    ubicaciones = []
    for db_col, widget in pares:
        if widget is None:
            continue
        grid = _grid_que_contiene(root, widget)
        if grid is None:
            continue
        try:
            idx = grid.indexOf(widget)
            fila, _col, _rs, _cs = grid.getItemPosition(idx)
            ubicaciones.append((db_col, widget, grid, fila))
        except Exception:
            continue
    if not ubicaciones:
        plantilla._checks_mantener = checks
        plantilla._checks_foco = checks_foco
        return checks

    grillas_vistas = set()
    for _db, _w, grid, _fila in ubicaciones:
        if id(grid) in grillas_vistas:
            continue
        grillas_vistas.add(id(grid))
        try:
            _abrir_columna_check(grid, _COL_CHECK)
        except Exception:
            continue

    for db_col, widget, grid, fila in ubicaciones:
        try:
            cb = QCheckBox()
            cb.setText("")
            cb.setChecked(True)
            cb.setCursor(Qt.CursorShape.PointingHandCursor)
            cb.setFixedWidth(22)
            cb.setToolTip(
                "Mantener valor tras guardar — activado: conserva el valor; "
                "desactivado: limpia el campo al guardar."
            )
            cb.setAccessibleName(f"Mantener {db_col}")
            cb.setAccessibleDescription(cb.toolTip())

            foco = QCheckBox()
            foco.setText("")
            foco.setChecked(False)
            foco.setCursor(Qt.CursorShape.PointingHandCursor)
            foco.setFixedWidth(22)
            foco.setStyleSheet(
                "QCheckBox::indicator { width: 13px; height: 13px; "
                "border: 1px solid #000000; background: #ffffff; }"
                "QCheckBox::indicator:checked { background: #000000; "
                "border: 1px solid #000000; }"
            )
            foco.setToolTip(f"Foco de retorno desactivado para «{db_col}».")
            foco.setAccessibleName(f"Foco de retorno {db_col}")
            foco.setAccessibleDescription(foco.toolTip())

            contenedor = QWidget()
            fila_checks = QHBoxLayout(contenedor)
            fila_checks.setContentsMargins(0, 0, 0, 0)
            fila_checks.setSpacing(2)
            fila_checks.addWidget(cb)
            fila_checks.addWidget(foco)
            grid.addWidget(contenedor, fila, _COL_CHECK, Qt.AlignmentFlag.AlignCenter)
            if not es_campo_habilitado(plantilla, db_col):
                cb.setEnabled(False)
                foco.setEnabled(False)
            checks[db_col] = cb
            checks_foco[db_col] = foco
        except Exception:
            continue
    plantilla._checks_mantener = checks
    configurar_checks_foco(plantilla, checks_foco)
    return checks


def configurar_checks_foco(plantilla, checks_foco):
    """Mantiene un único campo seleccionado para el retorno del foco."""
    plantilla._checks_foco = dict(checks_foco or {})
    for db_col, check in plantilla._checks_foco.items():
        try:
            check.stateChanged.connect(
                lambda state, campo=db_col, actual=check:
                _cambio_foco(plantilla, campo, actual, state)
            )
        except Exception:
            pass


def _cambio_foco(plantilla, campo, actual, state):
    from PySide6.QtCore import Qt
    checks = getattr(plantilla, "_checks_foco", {}) or {}
    seleccionado = state == Qt.CheckState.Checked.value
    if seleccionado:
        for otro_campo, otro in checks.items():
            if otro is actual:
                continue
            otro.blockSignals(True)
            otro.setChecked(False)
            otro.blockSignals(False)
            otro.setEnabled(False)
            otro.setToolTip(
                f"Foco de retorno bloqueado: «{campo}» está seleccionado."
            )
        actual.setToolTip(f"Foco de retorno seleccionado para «{campo}».")
    else:
        for otro_campo, otro in checks.items():
            if otro is not actual:
                otro.setEnabled(es_campo_habilitado(plantilla, otro_campo))
                otro.setToolTip(
                    f"Foco de retorno desactivado para «{otro_campo}»."
                )
        actual.setToolTip(f"Foco de retorno desactivado para «{campo}».")


def enfocar_campo_seleccionado(plantilla):
    """Devuelve el cursor al único campo marcado como foco de retorno."""
    for db_col, check in (getattr(plantilla, "_checks_foco", {}) or {}).items():
        if not check.isChecked():
            continue
        widget = None
        if hasattr(plantilla, "_widget_for_campo"):
            try:
                widget = plantilla._widget_for_campo(db_col)
            except Exception:
                pass
        if widget is None:
            widget = _find_line_edit(plantilla, f"line_{_sanitize_widget_col(db_col)}")
        if widget is not None and widget.isEnabled():
            widget.setFocus()
            widget.selectAll()
        return


def instalar_retorno_foco_sesion(plantilla):
    """Enfoca el campo elegido después de agregar una fila a la sesión."""
    modelo = getattr(plantilla, "modelo_sesion", None)
    if modelo is not None and not getattr(plantilla, "_retorno_foco_instalado", False):
        # Los wrappers históricos enfocan el primer campo al terminar el guardado.
        # Esperar al siguiente ciclo evita que sobrescriban la selección del usuario.
        modelo.rowsInserted.connect(
            lambda *_args: QTimer.singleShot(
                0, plantilla, lambda: enfocar_campo_seleccionado(plantilla)
            )
        )
        plantilla._retorno_foco_instalado = True


_COL_CHECK = 0


def _abrir_columna_check(grid, col_check=_COL_CHECK):
    """Inserta la columna de check antes del label y extiende botones debajo."""
    from PySide6.QtWidgets import QGridLayout, QPushButton
    if not isinstance(grid, QGridLayout) or getattr(grid, "_col_check_abierta", False):
        return
    infos = []
    for i in range(grid.count()):
        item = grid.itemAt(i)
        r, c, rs, cs = grid.getItemPosition(i)
        infos.append((item, item.widget(), r, c, rs, cs))
    for item, widget, _r, _c, _rs, _cs in infos:
        try:
            if widget is not None:
                grid.removeWidget(widget)
            else:
                grid.removeItem(item)
        except Exception:
            pass
    for item, widget, r, c, rs, cs in infos:
        nc, ncs = c, cs
        if c >= col_check:
            nc = c + 1
        elif c + cs > col_check:
            ncs = cs + 1
        try:
            if widget is not None:
                grid.addWidget(widget, r, nc, rs, ncs)
            else:
                grid.addItem(item, r, nc, rs, ncs)
        except Exception:
            pass
    try:
        total_columnas = max(1, grid.columnCount())
        tree_end = max(
            [r + rs for _item, widget, r, _c, rs, _cs in infos
             if widget is not None and widget.__class__.__name__ == "QTreeView"]
            or [0]
        )
        for _item, widget, r, _c, rs, _cs in infos:
            if isinstance(widget, QPushButton):
                fila_boton = max(r, tree_end)
                grid.removeWidget(widget)
                grid.addWidget(widget, fila_boton, 0, rs, total_columnas)
    except Exception:
        pass
    try:
        grid.setColumnStretch(0, 0)
        grid.setColumnStretch(col_check + 1, 0)
        grid.setColumnStretch(col_check + 2, 1)
        grid.setColumnStretch(col_check + 3, 2)
        grid.setColumnMinimumWidth(col_check, 26)
    except Exception:
        pass
    try:
        grid._col_check_abierta = True
    except Exception:
        pass


def _grid_que_contiene(root, widget):
    from PySide6.QtWidgets import QGridLayout
    try:
        candidatos = []
        directo = root.layout() if hasattr(root, "layout") else None
        if directo is not None:
            candidatos.append(directo)
        candidatos.extend(root.findChildren(QGridLayout))
        for grid in candidatos:
            if isinstance(grid, QGridLayout) and grid.indexOf(widget) >= 0:
                return grid
    except Exception:
        pass
    return None


def debe_limpiar_campo(plantilla, db_col):
    try:
        cb = (getattr(plantilla, "_checks_mantener", None) or {}).get(db_col)
        return True if cb is None else not cb.isChecked()
    except Exception:
        return True


def sincronizar_checks_habilitados(plantilla):
    for db_col, cb in (getattr(plantilla, "_checks_mantener", None) or {}).items():
        try:
            cb.setEnabled(es_campo_habilitado(plantilla, db_col))
        except Exception:
            pass
    for db_col, foco in (getattr(plantilla, "_checks_foco", None) or {}).items():
        try:
            habilitado = es_campo_habilitado(plantilla, db_col)
            if not habilitado and foco.isChecked():
                foco.setChecked(False)
            foco.setEnabled(habilitado)
        except Exception:
            pass


def instalar_navegacion_enter(plantilla):
    """Navega campos; desde el último Enter enfoca Guardar, no lo activa."""
    from PySide6.QtWidgets import QPushButton
    mapping = getattr(plantilla, "MAPEO_COLUMNAS_DB", {}) or {}
    campos = []
    vistos = set()
    for db_col in mapping.values():
        widget = None
        if hasattr(plantilla, "_widget_for_campo"):
            try:
                widget = plantilla._widget_for_campo(db_col)
            except Exception:
                pass
        if widget is None:
            widget = _find_line_edit(plantilla, f"line_{_sanitize_widget_col(db_col)}")
        if isinstance(widget, QLineEdit) and id(widget) not in vistos:
            vistos.add(id(widget))
            campos.append(widget)
    campos = [w for w in campos if w.isEnabled()]
    if not campos:
        return
    boton = None
    for candidate in plantilla.findChildren(QPushButton):
        name = candidate.objectName().lower()
        text = candidate.text().lower()
        if "guardar" in name or "guardar" in text:
            boton = candidate
            break
    if boton is None:
        return
    boton.setDefault(False)
    boton.setAutoDefault(False)
    # Consumir Enter evita ejecutar también las conexiones returnPressed de
    # wrappers antiguos. Reinstalar el helper no agrega conexiones ni guardados.
    filtro = getattr(plantilla, "_filtro_enter_campos", None)
    if filtro is None:
        filtro = _NavegacionEnter(plantilla)
        plantilla._filtro_enter_campos = filtro
    for anterior in filtro.campos:
        anterior.removeEventFilter(filtro)
    if filtro.boton is not None:
        filtro.boton.removeEventFilter(filtro)
    filtro.campos = campos
    filtro.boton = boton
    for campo in campos:
        campo.installEventFilter(filtro)
    boton.installEventFilter(filtro)


class _NavegacionEnter(QObject):
    def __init__(self, plantilla):
        super().__init__(plantilla)
        self.campos = []
        self.boton = None

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.KeyPress and event.key() in (
            Qt.Key.Key_Return, Qt.Key.Key_Enter
        ):
            if event.isAutoRepeat():
                return True
            if watched is self.boton:
                self.boton.click()
                event.accept()
                return True
            if watched in self.campos:
                index = self.campos.index(watched)
                if index + 1 < len(self.campos):
                    siguiente = self.campos[index + 1]
                    siguiente.setFocus()
                    siguiente.selectAll()
                elif self.boton is not None:
                    self.boton.setFocus()
                event.accept()
                return True
        return super().eventFilter(watched, event)


def instalar_checks_y_navegacion(plantilla, pares):
    """Punto único para plantillas futuras: checks, layout y Enter."""
    instalar_checks_mantener(plantilla, pares)
    instalar_navegacion_enter(plantilla)
