# controller/eliminador_sesion.py
"""
Instala la funcionalidad de eliminación de registros en el tree de la
sesión activa de carga de datos.

Ofrece dos formas de eliminar:
  - Menú contextual (click derecho) sobre el tree.
  - Botón "Eliminar seleccionados" debajo del tree.

Ambas piden confirmación y, si el usuario acepta, eliminan el/los registro(s)
de la base de datos correspondiente y de la lista (modelo_sesion).
"""

from PySide6.QtWidgets import (
    QTreeView,
    QMenu,
    QMessageBox,
    QPushButton,
    QGridLayout,
    QHBoxLayout,
)
from PySide6.QtCore import Qt


def instalar_eliminacion_sesion(plantilla):
    """
    Configura el menú contextual y el botón de eliminar en el tree de la
    plantilla de carga de datos.

    Args:
        plantilla: instancia de la clase Plantilla (wrapper .py).
    """
    tree = _encontrar_tree(plantilla)
    if tree is None:
        return

    modelo = getattr(plantilla, "modelo_sesion", None)
    dao = getattr(plantilla, "dao", None)
    if modelo is None or dao is None:
        return

    # Regla de sesión: nunca mostrar registros históricos al abrir la pestaña.
    # Sólo se conservan las filas insertadas durante esta instancia.
    try:
        if modelo.rowCount():
            modelo.removeRows(0, modelo.rowCount())
    except Exception:
        pass

    # ---- Menú contextual ----
    tree.setContextMenuPolicy(Qt.CustomContextMenu)
    tree.customContextMenuRequested.connect(
        lambda pos: _mostrar_menu(tree, pos, modelo, dao, plantilla)
    )

    # ---- Botón debajo del tree ----
    _agregar_boton(tree, modelo, dao, plantilla)


def _encontrar_tree(plantilla):
    """Busca el QTreeView de carga dentro de la plantilla."""
    ui = getattr(plantilla, "ui", plantilla)
    for w in ui.findChildren(QTreeView):
        if w.objectName().startswith("treeView_carga_"):
            return w
    return None


def _agregar_boton(tree, modelo, dao, plantilla):
    """Agrega un botón 'Eliminar seleccionados' debajo del tree."""
    from PySide6.QtWidgets import QGridLayout

    layout = None
    parent = tree.parentWidget()
    if parent is not None:
        layout = parent.findChild(QGridLayout)

    if layout is None:
        return

    btn = QPushButton("Eliminar seleccionados", tree.parentWidget())
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setStyleSheet(
        "QPushButton {"
        " background-color: #c0392b;"
        " color: #ffffff;"
        " border: none;"
        " border-radius: 4px;"
        " padding: 6px 12px;"
        " font-weight: bold;"
        "}"
        "QPushButton:hover { background-color: #e74c3c; }"
        "QPushButton:pressed { background-color: #a93226; }"
    )
    btn.clicked.connect(lambda: _eliminar_seleccionados(tree, modelo, dao, plantilla))

    fila = layout.rowCount()
    layout.addWidget(btn, fila, 2, 1, 1)


def _mostrar_menu(tree, pos, modelo, dao, plantilla):
    """Muestra el menú contextual en la posición del click derecho."""
    index = tree.indexAt(pos)
    if not index.isValid():
        return

    menu = QMenu(tree)
    accion = menu.addAction("Eliminar seleccionados")
    accion.triggered.connect(
        lambda: _eliminar_seleccionados(tree, modelo, dao, plantilla)
    )
    menu.exec(tree.viewport().mapToGlobal(pos))


def _filas_seleccionadas(tree, modelo):
    """Devuelve la lista de (fila, id_registro) de las filas seleccionadas."""
    seleccion = tree.selectionModel().selectedRows()
    resultado = []
    for index in seleccion:
        fila = index.row()
        item_id = modelo.item(fila, 0)
        if item_id is None:
            continue
        id_registro = item_id.data(Qt.UserRole)
        if not id_registro:
            continue
        resultado.append((fila, id_registro))
    return resultado


def _eliminar_seleccionados(tree, modelo, dao, plantilla):
    """Elimina los registros seleccionados de la BD y de la lista, con confirmación."""
    filas = _filas_seleccionadas(tree, modelo)
    if not filas:
        QMessageBox.information(
            plantilla,
            "Eliminar",
            "No hay registros seleccionados para eliminar.",
        )
        return

    n = len(filas)
    texto = "registro" if n == 1 else "registros"
    resp = QMessageBox.question(
        plantilla,
        "Confirmar eliminación",
        f"¿Eliminar {n} {texto} de la lista y de la base de datos?\n\n"
        "Esta acción no se puede deshacer.",
        QMessageBox.Yes | QMessageBox.No,
        QMessageBox.No,
    )

    if resp != QMessageBox.Yes:
        return

    try:
        # Ordenar de mayor a menor fila para no invalidar índices al remover
        filas.sort(key=lambda x: x[0], reverse=True)
        for fila, id_registro in filas:
            dao.eliminar(id_registro)
            modelo.removeRow(fila)

        _toast(plantilla, f"{n} {texto} eliminado(s) correctamente")
    except Exception as e:
        QMessageBox.critical(
            plantilla,
            "Error al eliminar",
            str(e),
        )


def _toast(plantilla, mensaje):
    """Muestra un aviso temporal tipo toast, reutilizando el patrón existente."""
    try:
        if hasattr(plantilla, "_toast"):
            plantilla._toast(mensaje)
            return
    except Exception:
        pass

    from PySide6.QtWidgets import QLabel
    from PySide6.QtCore import QTimer

    toast = QLabel(mensaje, plantilla)
    toast.setStyleSheet(
        "background-color: #c0392b; color: white; padding: 8px 16px;"
        " border-radius: 4px; font-weight: bold;"
    )
    toast.setAlignment(Qt.AlignmentFlag.AlignCenter)
    toast.adjustSize()
    toast.move(
        plantilla.width() // 2 - toast.width() // 2,
        plantilla.height() - 60
    )
    toast.show()
    QTimer.singleShot(2000, toast.deleteLater)