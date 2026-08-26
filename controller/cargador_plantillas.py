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
    En producción el .py está junto al exe (exe_dir/ui); en desarrollo en la carpeta ui/.
    Soporta variaciones de mayúsculas y fallback a _MEIPASS para compatibilidad.
    """
    candidatos_base = []
    if getattr(sys, 'frozen', False):
        exe_dir = os.path.dirname(sys.executable)
        candidatos_base.append(exe_dir)
        meipass = getattr(sys, '_MEIPASS', None)
        if meipass and meipass not in candidatos_base:
            candidatos_base.append(meipass)
    else:
        candidatos_base.append(os.path.abspath("."))
        # también probar padre de ui si se ejecuta desde subcarpeta
        try:
            candidatos_base.append(os.path.dirname(os.path.abspath(__file__)) + "/..")
        except Exception:
            pass

    # Asegurar que los directorios base estén en sys.path y extender __path__ de paquetes
    for base in candidatos_base:
        base = os.path.abspath(base)
        if base not in sys.path:
            sys.path.insert(0, base)
        # Extender ui y model para que imports dinámicos funcionen aunque el paquete ya esté cargado desde _MEIPASS
        try:
            import ui as _ui_pkg
            ui_path = os.path.join(base, "ui")
            if os.path.isdir(ui_path) and ui_path not in getattr(_ui_pkg, '__path__', []):
                _ui_pkg.__path__.append(ui_path)
        except Exception:
            pass
        try:
            import model as _model_pkg
            model_path = os.path.join(base, "model")
            if os.path.isdir(model_path) and model_path not in getattr(_model_pkg, '__path__', []):
                _model_pkg.__path__.append(model_path)
        except Exception:
            # model puede no estar aún importado; se importará después
            pass

    # Candidatos de archivo (case-insensitive en Windows, pero probamos variaciones)
    variantes_nombre = [nombre_base, nombre_base.lower(), nombre_base.upper()]
    # quitar duplicados preservando orden
    variantes_nombre = list(dict.fromkeys(variantes_nombre))

    py_path = None
    modulo_nombre_final = None
    for base in candidatos_base:
        for var in variantes_nombre:
            for sub in [os.path.join("ui", f"plantilla_{var}.py"), f"plantilla_{var}.py"]:
                cand = os.path.join(base, sub)
                if os.path.isfile(cand):
                    py_path = cand
                    modulo_nombre_final = f"ui.plantilla_{var}"
                    # Usar el nombre original para sys.modules key para consistencia con caller
                    modulo_nombre_final = f"ui.plantilla_{nombre_base}"
                    break
            if py_path:
                break
        if py_path:
            break

    if not py_path or not os.path.isfile(py_path):
        return None

    # Cargar módulo desde archivo
    try:
        spec = importlib.util.spec_from_file_location(modulo_nombre_final, py_path)
        if spec is None or spec.loader is None:
            return None
        modulo = importlib.util.module_from_spec(spec)
        sys.modules[modulo_nombre_final] = modulo
        # También registrar con variante para que importlib.import_module lo encuentre
        for var in variantes_nombre:
            alt = f"ui.plantilla_{var}"
            if alt not in sys.modules:
                sys.modules[alt] = modulo
        spec.loader.exec_module(modulo)
        return modulo
    except Exception as e:
        # Limpiar registro parcial en caso de error
        try:
            if modulo_nombre_final in sys.modules:
                del sys.modules[modulo_nombre_final]
        except Exception:
            pass
        # Propagar para que caller pueda mostrar error, pero también loguear
        try:
            import traceback
            traceback.print_exc()
        except Exception:
            pass
        # No retornar None silencioso si hay error de import (ej: DAO no encontrado), propagar como None con mensaje
        return None


def cargar_plantilla(nombre_base, tabwidget, parent=None):
    modulo_nombre = f"ui.plantilla_{nombre_base}"

    modulo = None

    # 1. Intentar import normal (empaquetado con PyInstaller)
    try:
        modulo = importlib.import_module(modulo_nombre)
    except (ModuleNotFoundError, ImportError, Exception):
        # Si falla por dependencias (ej: labels_png_rc), intentar disco igual
        modulo = None
        try:
            import traceback
            traceback.print_exc()
        except Exception:
            pass

    # 2. Si no se encontró, buscar en disco (plantilla creada en runtime)
    if modulo is None:
        try:
            modulo = _cargar_modulo_desde_disco(nombre_base)
        except Exception as e:
            try:
                import traceback
                traceback.print_exc()
            except Exception:
                pass
            QMessageBox.critical(
                parent,
                "Error al cargar plantilla",
                f"No se pudo cargar {modulo_nombre}.py desde disco:\n{e}"
            )
            return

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
    widget = None
    try:
        # Intentar pasar campos_habilitados (plantillas actualizadas)
        widget = modulo.Plantilla(
            base_actual=nombre_base,
            parent=parent,
            campos_habilitados=campos_habilitados
        )
    except TypeError:
        # Compatibilidad con plantillas antiguas sin el parámetro
        try:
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
        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(parent, "Error al crear widget", f"No se pudo crear la plantilla {nombre_base}:\n{e}\n\n{traceback.format_exc()}")
            return
    except Exception as e:
        import traceback
        traceback.print_exc()
        QMessageBox.critical(parent, "Error al crear widget", f"No se pudo crear la plantilla {nombre_base}:\n{e}\n\n{traceback.format_exc()}")
        return

    if widget is None:
        QMessageBox.critical(parent, "Error", f"No se pudo instanciar la plantilla {nombre_base}")
        return

    # Aplicar tema actual (sobrescribe estilos inline claros del .ui)
    if _obtener_tema() == "light":
        aplicar_tema_light(widget)
    else:
        aplicar_tema_dark(widget)

    widget.setProperty("base_nombre", nombre_base)

    titulo = f"CARGA BASE {nombre_base}"
    tabwidget.addTab(widget, titulo)
    tabwidget.setCurrentWidget(widget)