# controller/cargador_plantillas.py

import importlib
import importlib.util
import os
import sys

from PySide6.QtWidgets import QMessageBox, QDialog

from ui.theme import aplicar_tema_dark, aplicar_tema_light, _obtener_tema


def _cargar_modulo_desde_disco(nombre_base):
    """
    Carga un módulo plantilla desde un .py en disco (no empaquetado).
    En producción el .py está junto al exe; en desarrollo en la carpeta ui/.
    """
    if getattr(sys, 'frozen', False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.abspath(".")

    # Asegurar que el exe dir esté en sys.path para que el wrapper
    # pueda importar model.datcorr_dao_xxx y otros módulos
    if base not in sys.path:
        sys.path.insert(0, base)

    py_path = os.path.join(base, "ui", f"plantilla_{nombre_base}.py")
    if not os.path.isfile(py_path):
        return None

    modulo_nombre = f"ui.plantilla_{nombre_base}"
    spec = importlib.util.spec_from_file_location(modulo_nombre, py_path)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[modulo_nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


def cargar_plantilla(nombre_base, tabwidget, parent=None):
    modulo_nombre = f"ui.plantilla_{nombre_base}"

    modulo = None

    # 1. Intentar import normal (empaquetado con PyInstaller)
    try:
        modulo = importlib.import_module(modulo_nombre)
    except ModuleNotFoundError:
        pass

    # 2. Si no se encontró, buscar en disco (plantilla creada en runtime)
    if modulo is None:
        modulo = _cargar_modulo_desde_disco(nombre_base)

    if modulo is None:
        QMessageBox.warning(
            parent,
            "Plantilla no encontrada",
            f"No se encontró {modulo_nombre}.py\n"
            f"en la carpeta ui/ ni empaquetada."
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