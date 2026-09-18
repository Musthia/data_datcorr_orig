# controller/helpers_campos.py
"""
Helpers para aplicar campos habilitados/deshabilitados en plantillas.
Los campos deshabilitados se guardan automáticamente como "-".
"""

from PySide6.QtWidgets import QLineEdit
import unicodedata
from database.conexion import get_conn

def _sanitize_widget_col(col):
    """Convierte db_col con ñ/acentos a nombre de widget ASCII: año -> ano"""
    try:
        # NFD descompone ñ -> n + ̃, luego ascii ignore elimina tildes
        norm = unicodedata.normalize('NFD', col)
        ascii_col = norm.encode('ascii', 'ignore').decode('ascii')
        # fallback si queda vacío
        return ascii_col if ascii_col else col
    except Exception:
        return col.replace("ñ","n").replace("Ñ","N")

def aplicar_campos_habilitados(plantilla, campos_habilitados):
    """
    Deshabilita los QLineEdit cuyo db_col no está en campos_habilitados.
    - Los pone en "-" y deshabilitados (setEnabled False).
    - Guarda el set en plantilla.campos_habilitados para uso en validación/guardado.
    """
    if campos_habilitados is None:
        # Todos habilitados
        plantilla.campos_habilitados = None
        return

    # Normalizar a set
    habilitados = set(campos_habilitados)
    plantilla.campos_habilitados = habilitados

    # Mapeo db_col -> widget lineEdit (inferido)
    # Intentar usar MAPEO_COLUMNAS_DB inverso + búsqueda por objectName
    mapeo = getattr(plantilla, 'MAPEO_COLUMNAS_DB', {})
    # Crear mapeo inverso db_col -> display, pero necesitamos widget
    # Buscar todos los QLineEdit en la plantilla
    # Los widgets suelen nombrarse como line_{db_col} o line_{display lower}
    # Hacemos búsqueda heurística

    # Recolectar todos los QLineEdit hijos
    line_edits = plantilla.findChildren(QLineEdit)

    # Construir dict db_col -> widget si podemos inferir
    # Usar el mapeo: para cada db_col, buscar widget cuyo objectName contiene db_col
    for db_col in list(plantilla.__dict__.get('_todos_db_cols', [])) + list(habilitados):
        pass  # placeholder

    # Método directo: intentar mapear por convención line_{db_col}
    # Soporta sufijos _listado_nuevo, _ips, etc. y sanitizado ñ->n
    for db_col in _todos_columnas_posibles(plantilla):
        widget = None
        sanit = _sanitize_widget_col(db_col)
        sanit_lower = sanit.lower()
        db_lower = db_col.lower()
        # Algunos usan line_ult_mov para ultimo_movimiento, etc.
        alias = {
            "ultimo_movimiento": "line_ult_mov",
            "hh_cc": "line_hh_cc",
            "n_lote": "line_n_lote",
            "timbrado_fiscal": "line_timbrado_fiscal",
            "nombre_apellido": "line_nombre_apellido",
            "año": "line_ano",
            "anio": "line_anio_listado_nuevo",
            "señal": "line_senal",
            # IGPJ LISTADO NUEVO: db_col -> widget con sufijo _listado_nuevo
            "carpetas": "line_carpetas_listado_nuevo",
            "caja": "line_caja_listado_nuevo",
            "observacion": "line_observaciones_listado_nuevo",
            "prefijo": "line_prefijo_listado_nuevo",
            "legajo": "line_legajo_listado_nuevo",
            "legajoo": "line_legajo_listado_nuevo",  # typo MAPEO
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
        # variantes sanitizadas y originales + con sufijos comunes
        for base in [sanit, db_col]:
            for cand in [f"line_{base}", f"line_{base}_listado_nuevo", f"line_{base}_listado", f"line_{base}_ips"]:
                if cand not in nombres_a_probar:
                    nombres_a_probar.append(cand)
        # Probar exactos
        for nombre_widget in nombres_a_probar:
            if hasattr(plantilla, 'ui') and hasattr(plantilla.ui, nombre_widget):
                try:
                    w = getattr(plantilla.ui, nombre_widget)
                    if w is not None:
                        widget = w
                        break
                except Exception:
                    pass
            for le in line_edits:
                if le.objectName().lower() == nombre_widget.lower():
                    widget = le
                    break
            if widget:
                break
        # Fallback genérico: cualquier line_* que contenga el db_col/sanit
        if widget is None:
            for le in line_edits:
                oname = le.objectName().lower()
                # debe empezar con line_ y contener sanit o db_lower
                if oname.startswith("line_") and (sanit_lower in oname or db_lower in oname):
                    # evitar falsos positivos muy cortos (ej: "a" en "caja")
                    if len(sanit_lower) >= 3 and len(db_lower) >= 3:
                        widget = le
                        break
                    elif sanit_lower == db_lower and sanit_lower in oname:
                        widget = le
                        break
        if widget and isinstance(widget, QLineEdit):
            if db_col not in habilitados:
                widget.setText("-")
                widget.setEnabled(False)
                widget.setReadOnly(True)
                # Estilo visual para deshabilitado - alto contraste
                # Guardar estilo original del .ui para restaurar al habilitar
                try:
                    if not widget.property("_orig_style_saved"):
                        widget.setProperty("_orig_style", widget.styleSheet())
                        widget.setProperty("_orig_style_saved", True)
                except Exception:
                    pass
                try:
                    from ui.theme import _obtener_tema
                    claro = _obtener_tema() == "light"
                except Exception:
                    claro = False
                # Usar selector ID #objectName para vencer al estilo superior del .ui / tema global
                obj = widget.objectName() or "line_edit"
                if claro:
                    css = (
                        f"QLineEdit#{obj}:disabled {{"
                        " background-color: #ffdddd;"
                        " color: #8b0000;"
                        " border: 2px solid #ff4444;"
                        " border-radius: 4px;"
                        " font-weight: bold;"
                        " font-style: italic;"
                        " padding: 4px 10px;"
                        " }"
                        f"QLineEdit#{obj}:disabled:hover {{ border: 2px solid #ff2222; }}"
                    )
                else:
                    css = (
                        f"QLineEdit#{obj}:disabled {{"
                        " background-color: #4a1a1a;"
                        " color: #ffcc66;"
                        " border: 2px solid #ff5555;"
                        " border-radius: 4px;"
                        " font-weight: bold;"
                        " font-style: italic;"
                        " padding: 4px 10px;"
                        " selection-background-color: #4a1a1a;"
                        " }"
                        f"QLineEdit#{obj}:disabled:hover {{ border: 2px solid #ff7777; }}"
                    )
                widget.setStyleSheet(css)
                # Forzar repolish para que Qt reaplique el estilo por encima del .ui
                try:
                    widget.style().unpolish(widget)
                    widget.style().polish(widget)
                    widget.update()
                except Exception:
                    pass
            else:
                widget.setEnabled(True)
                widget.setReadOnly(False)
                # Si estaba en "-", limpiar para permitir ingreso
                if widget.text() == "-":
                    widget.clear()
                # Restaurar estilo original del .ui (guardado al deshabilitar)
                try:
                    orig = widget.property("_orig_style")
                    if isinstance(orig, str) and orig:
                        widget.setStyleSheet(orig)
                    else:
                        widget.setStyleSheet("")
                    # limpiar flag para próximo ciclo
                    try:
                        widget.setProperty("_orig_style_saved", False)
                    except Exception:
                        pass
                    widget.style().unpolish(widget)
                    widget.style().polish(widget)
                    widget.update()
                except Exception:
                    try:
                        widget.setStyleSheet("")
                    except Exception:
                        pass


def _todos_columnas_posibles(plantilla):
    """Obtiene todas las db_cols posibles desde MAPEO o DB."""
    cols = set()
    if hasattr(plantilla, 'MAPEO_COLUMNAS_DB'):
        for db_col in plantilla.MAPEO_COLUMNAS_DB.values():
            cols.add(db_col)
    # También desde DAO si existe
    if hasattr(plantilla, 'dao') and hasattr(plantilla.dao, 'ruta_db'):
        try:
            import os
            # Intentar obtener columnas de la DB con WAL
            ruta = plantilla.dao.ruta_db
            if os.path.exists(ruta):
                with get_conn(ruta) as conn:
                    cur = conn.cursor()
                    cur.execute("PRAGMA table_info(Datcorr_database)")
                    for row in cur.fetchall():
                        col = row[1]
                        if col not in ("id_Datcorr_database", "id_datcorr_database", "id"):
                            cols.add(col)
        except Exception:
            pass
    return cols


def obtener_valor_campo(plantilla, db_col, widget):
    """
    Retorna el valor a guardar para db_col.
    Si el campo está deshabilitado, retorna "-".
    Si no, retorna el texto del widget.
    """
    habilitados = getattr(plantilla, 'campos_habilitados', None)
    if habilitados is not None and db_col not in habilitados:
        return "-"
    if widget is None:
        return "-"
    try:
        texto = widget.text().strip()
        # Si está deshabilitado y vacío, también "-"
        if not texto and habilitados is not None and db_col not in habilitados:
            return "-"
        return texto if texto else "-"
    except Exception:
        return "-"


def es_campo_habilitado(plantilla, db_col):
    """True si el campo está habilitado o si no hay filtro."""
    habilitados = getattr(plantilla, 'campos_habilitados', None)
    if habilitados is None:
        return True
    return db_col in habilitados


# ======================================================================
# Checks "mantener valor" por input (limpieza selectiva tras guardar)
# ======================================================================
# Semántica pedida:
#   - Check ACTIVADO (defecto)  -> NO se limpia el campo tras guardar.
#   - Check DESACTIVADO (sin check) -> SÍ se limpia el campo tras guardar.
# El usuario puede activar/desactivar cada check en cualquier momento
# de la carga; el próximo guardado respeta el estado actual.

def instalar_checks_mantener(plantilla, pares):
    """
    Crea un QCheckBox junto a cada input de carga, en una columna propia
    ENTRE el label y el input.

    Layout resultante (grillas label col 0 / input col 1 / tree col 2):
        col 0 = label | col 1 = check (angosta, centrada) |
        col 2 = input | col 3 = treeview de la sesión.

    Args:
        plantilla: instancia de la plantilla (con atributo .ui cargado).
        pares: iterable de (db_col, widget QLineEdit).

    - Cada check nace ACTIVADO (conservar valor tras guardar).
    - Los checks de campos deshabilitados quedan deshabilitados.
    - Todos los checks comparten la misma columna -> quedan alineados,
      sin escalonado; la columna es angosta y no quita espacio al resto.
    - Guarda el dict {db_col: QCheckBox} en plantilla._checks_mantener.

    Returns:
        dict {db_col: QCheckBox} instalado.
    """
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QCheckBox, QGridLayout

    checks = dict(getattr(plantilla, '_checks_mantener', None) or {})
    root = getattr(plantilla, 'ui', plantilla)

    # Quitar checks de una instalación anterior (quedan fuera de la grilla).
    for anterior in checks.values():
        try:
            grid_vieja = _grid_que_contiene(root, anterior)
            if grid_vieja is not None:
                grid_vieja.removeWidget(anterior)
            anterior.deleteLater()
        except Exception:
            pass
    checks = {}

    # Filas de cada input dentro de su grilla.
    ubicaciones = []  # (db_col, widget, grid, fila)
    for db_col, widget in pares:
        if widget is None:
            continue
        grid = _grid_que_contiene(root, widget)
        if grid is None:
            continue
        try:
            idx = grid.indexOf(widget)
            if idx < 0:
                continue
            fila, _col, _rs, _cs = grid.getItemPosition(idx)
            ubicaciones.append((db_col, widget, grid, fila))
        except Exception:
            continue
    if not ubicaciones:
        plantilla._checks_mantener = checks
        return checks

    # Reestructurar cada grilla una sola vez: abrir la columna del check
    # (desplaza inputs y treeview a la derecha) y fijar stretches.
    grillas_vistas = set()
    for _db, _w, grid, _fila in ubicaciones:
        if id(grid) in grillas_vistas:
            continue
        grillas_vistas.add(id(grid))
        try:
            _abrir_columna_check(grid, _columna_inputs(grid, ubicaciones, grid))
        except Exception:
            continue

    for db_col, widget, grid, fila in ubicaciones:
        try:
            cb = QCheckBox()
            # Sin texto para no ensanchar la grilla; la semántica va en el tooltip.
            cb.setText("")
            cb.setChecked(True)
            cb.setCursor(Qt.CursorShape.PointingHandCursor)
            try:
                cb.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
            except Exception:
                pass
            # Ancho fijo: columna angosta, uniforme y alineada.
            try:
                cb.setFixedWidth(22)
            except Exception:
                pass
            cb.setToolTip(
                "Mantener valor tras guardar — activado: conserva el valor; "
                "desactivado: limpia el campo al guardar."
            )
            try:
                cb.setAccessibleName(f"Mantener {db_col}")
                cb.setAccessibleDescription(cb.toolTip())
            except Exception:
                pass

            try:
                grid.addWidget(
                    cb, fila, _COL_CHECK,
                    Qt.AlignmentFlag.AlignCenter,
                )
            except Exception:
                continue

            if not es_campo_habilitado(plantilla, db_col):
                try:
                    cb.setEnabled(False)
                except Exception:
                    pass

            checks[db_col] = cb
        except Exception:
            continue

    plantilla._checks_mantener = checks
    return checks


# Columna destinada a los checks (entre labels col 0 e inputs desplazados a col 2).
_COL_CHECK = 1


def _columna_inputs(grid, ubicaciones, grid_objetivo):
    """Columna más común de los inputs dentro de la grilla (normalmente 1)."""
    cols = []
    for _db, widget, grid, _fila in ubicaciones:
        if grid is not grid_objetivo:
            continue
        try:
            idx = grid.indexOf(widget)
            if idx >= 0:
                cols.append(grid.getItemPosition(idx)[1])
        except Exception:
            continue
    if not cols:
        return 1
    return max(set(cols), key=cols.count)


def _abrir_columna_check(grid, col_check=_COL_CHECK):
    """
    Inserta la columna de checks en `col_check` desplazando +1 todo item
    con columna >= col_check (inputs, treeview, botón) y ensanchando +1
    el colspan de los items que la atraviesan (ej. botón Guardar).
    Luego fija stretches y ancho mínimo para que la columna del check
    sea angosta y no reste espacio a inputs ni al treeview.
    """
    from PySide6.QtWidgets import QGridLayout

    if not isinstance(grid, QGridLayout):
        return
    # Ya abierta (los inputs ya no están en col_check): no tocar.
    if getattr(grid, '_col_check_abierta', False):
        return

    # Foto de todos los items antes de mover.
    infos = []
    try:
        total = grid.count()
    except Exception:
        return
    for i in range(total):
        try:
            item = grid.itemAt(i)
            r, c, rs, cs = grid.getItemPosition(i)
            infos.append((item, item.widget(), r, c, rs, cs))
        except Exception:
            continue

    for item, widget, _r, _c, _rs, _cs in infos:
        try:
            if widget is not None:
                grid.removeWidget(widget)
            else:
                grid.removeItem(item)
        except Exception:
            continue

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
            continue

    # La columna del check no se expande; inputs y treeview sí.
    try:
        grid.setColumnStretch(0, 0)
        grid.setColumnStretch(col_check, 0)
        grid.setColumnStretch(col_check + 1, 1)
        grid.setColumnStretch(col_check + 2, 2)
        grid.setColumnMinimumWidth(col_check, 26)
    except Exception:
        pass

    try:
        grid._col_check_abierta = True
    except Exception:
        pass


def _grid_que_contiene(root, widget):
    """Devuelve el QGridLayout (hijo de root) que contiene a widget, o None."""
    try:
        from PySide6.QtWidgets import QGridLayout
        directo = root.layout() if hasattr(root, 'layout') else None
        candidatos = []
        if directo is not None:
            candidatos.append(directo)
        try:
            for lay in root.findChildren(QGridLayout):
                if lay not in candidatos:
                    candidatos.append(lay)
        except Exception:
            pass
        for grid in candidatos:
            try:
                if isinstance(grid, QGridLayout) and grid.indexOf(widget) >= 0:
                    return grid
            except Exception:
                continue
    except Exception:
        pass
    return None


def debe_limpiar_campo(plantilla, db_col):
    """
    True si el campo debe limpiarse tras guardar.

    - Con check existente y SIN check (desactivado) -> True (limpiar).
    - Con check existente y ACTIVADO -> False (conservar).
    - Sin check instalado -> True (comportamiento clásico: limpiar).
    """
    try:
        checks = getattr(plantilla, '_checks_mantener', None) or {}
        cb = checks.get(db_col)
        if cb is None:
            return True
        return not bool(cb.isChecked())
    except Exception:
        return True


def sincronizar_checks_habilitados(plantilla):
    """Deshabilita los checks de campos no habilitados (y habilita el resto)."""
    try:
        checks = getattr(plantilla, '_checks_mantener', None) or {}
        for db_col, cb in checks.items():
            try:
                cb.setEnabled(bool(es_campo_habilitado(plantilla, db_col)))
            except Exception:
                continue
    except Exception:
        pass
