# controller/cargador_plantillas.py

import importlib
from PySide6.QtWidgets import QMessageBox, QDialog

from ui.theme import aplicar_tema_dark, aplicar_tema_light, _obtener_tema


def cargar_plantilla(nombre_base, tabwidget, parent=None):
    modulo_nombre = f"ui.plantilla_{nombre_base}"
    #modulo_nombre = f"ui.plantilla_MATERNIDAD"

    try:
        modulo = importlib.import_module(modulo_nombre)
    except ModuleNotFoundError:
        QMessageBox.warning(
            parent,
            "Plantilla no encontrada",
            f"No existe {modulo_nombre}.py"
        )
        return

    if not hasattr(modulo, "Plantilla"):
        QMessageBox.warning(
            parent,
            "Error",
            "La plantilla no contiene la clase 'Plantilla'"
        )
        return

    # 🔎 BUSCAR SI YA EXISTE
    for i in range(tabwidget.count()):
        widget_existente = tabwidget.widget(i)
        if widget_existente.property("base_nombre") == nombre_base:
            tabwidget.setCurrentIndex(i)
            return

    # 🆕 NUEVO: Selector de campos habilitados
    from controller.dialogo_campos_habilitados import DialogoCamposHabilitados
    dialogo_campos = DialogoCamposHabilitados(nombre_base, parent=parent)
    if dialogo_campos.exec() != QDialog.Accepted:
        return  # Usuario canceló
    campos_habilitados = dialogo_campos.get_campos_habilitados()
    if campos_habilitados is None:
        return

    # 🆕 CREAR NUEVA con campos habilitados
    try:
        # Intentar pasar campos_habilitados (plantillas actualizadas)
        widget = modulo.Plantilla(
            base_actual=nombre_base,
            parent=parent,
            campos_habilitados=campos_habilitados
        )
    except TypeError:
        # Compatibilidad con plantillas antiguas sin el parámetro
        widget = modulo.Plantilla(
            base_actual=nombre_base,
            parent=parent
        )
        # Fallback: setear atributo manualmente si existe
        if hasattr(widget, 'campos_habilitados'):
            widget.campos_habilitados = campos_habilitados
        if hasattr(widget, '_aplicar_campos_habilitados'):
            try:
                widget._aplicar_campos_habilitados()
            except Exception:
                pass

    # Aplicar tema actual (sobrescribe estilos inline claros del .ui)
    if _obtener_tema() == "light":
        aplicar_tema_light(widget)
    else:
        aplicar_tema_dark(widget)

    widget.setProperty("base_nombre", nombre_base)

    titulo = f"CARGA BASE {nombre_base}"
    tabwidget.addTab(widget, titulo)
    tabwidget.setCurrentWidget(widget)