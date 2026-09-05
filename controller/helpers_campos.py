# controller/helpers_campos.py
"""
Helpers para aplicar campos habilitados/deshabilitados en plantillas.
Los campos deshabilitados se guardan automáticamente como "-".
"""

from PySide6.QtWidgets import QLineEdit
import unicodedata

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
            import os, sqlite3
            from utils import obtener_ruta_bases
            # Intentar obtener columnas de la DB
            ruta = plantilla.dao.ruta_db
            if os.path.exists(ruta):
                conn = sqlite3.connect(ruta)
                cur = conn.cursor()
                cur.execute("PRAGMA table_info(Datcorr_database)")
                for row in cur.fetchall():
                    col = row[1]
                    if col not in ("id_Datcorr_database", "id_datcorr_database", "id"):
                        cols.add(col)
                conn.close()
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
