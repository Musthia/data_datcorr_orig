# controller/helpers_campos.py
"""
Helpers para aplicar campos habilitados/deshabilitados en plantillas.
Los campos deshabilitados se guardan automáticamente como "-".
"""

from PySide6.QtWidgets import QLineEdit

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
    for db_col in _todos_columnas_posibles(plantilla):
        widget = None
        # Intentar line_{db_col}
        nombre1 = f"line_{db_col}"
        # Algunos usan line_ult_mov para ultimo_movimiento, etc.
        # Mapeo manual de excepciones
        alias = {
            "ultimo_movimiento": "line_ult_mov",
            "hh_cc": "line_hh_cc",
            "n_lote": "line_n_lote",
            "timbrado_fiscal": "line_timbrado_fiscal",
            "nombre_apellido": "line_nombre_apellido",
        }
        nombre_widget = alias.get(db_col, nombre1)
        # Buscar en plantilla.ui
        if hasattr(plantilla, 'ui') and hasattr(plantilla.ui, nombre_widget):
            widget = getattr(plantilla.ui, nombre_widget)
        else:
            # Buscar por findChild
            for le in line_edits:
                if le.objectName() == nombre_widget:
                    widget = le
                    break
        if widget and isinstance(widget, QLineEdit):
            if db_col not in habilitados:
                widget.setText("-")
                widget.setEnabled(False)
                widget.setReadOnly(True)
                # Estilo visual para deshabilitado
                widget.setStyleSheet("QLineEdit:disabled { background-color: #2a2a2a; color: #888888; border: 1px solid #333333; }")
            else:
                widget.setEnabled(True)
                widget.setReadOnly(False)
                # Si estaba en "-", limpiar para permitir ingreso
                if widget.text() == "-":
                    widget.clear()
                widget.setStyleSheet("")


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
