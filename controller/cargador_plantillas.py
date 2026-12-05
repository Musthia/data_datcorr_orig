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
        # El paquete empaquetado va primero. La carpeta de producción puede
        # contener .py históricos (por ejemplo un DAO que no guarda el nombre
        # en "registro") y no deben reemplazar al código verificado del exe.
        meipass = getattr(sys, '_MEIPASS', None)
        if meipass:
            candidatos_base.append(meipass)
        exe_dir = os.path.dirname(sys.executable)
        if exe_dir not in candidatos_base:
            candidatos_base.append(exe_dir)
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
            #APPEND: no anteponer .py externos a los módulos empaquetados.
            sys.path.append(base)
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
    # Las plantillas editadas por el gestor usan el esquema real de SQLite y
    # un widget genérico; así los campos nuevos/remapeados también se cargan,
    # editan y guardan aunque el wrapper histórico tenga columnas fijas.
    try:
        from controller.gestor_plantillas import manifest_path
        if manifest_path(nombre_base).is_file():
            from controller.dialogo_campos_habilitados import DialogoCamposHabilitados
            from controller.plantilla_dinamica import DynamicTemplateWidget
            for i in range(tabwidget.count()):
                existente = tabwidget.widget(i)
                if existente and existente.property("base_nombre") == str(nombre_base).upper():
                    tabwidget.setCurrentIndex(i)
                    return

            # Las plantillas editadas también conservan el selector de campos
            # habilitados y los valores por defecto de estado/caratula.
            dialogo_campos = DialogoCamposHabilitados(nombre_base, parent=parent)
            if dialogo_campos.exec() != QDialog.Accepted:
                return
            campos_habilitados = dialogo_campos.get_campos_habilitados()
            if campos_habilitados is None:
                return
            widget = DynamicTemplateWidget(
                nombre_base,
                parent=parent,
                campos_habilitados=campos_habilitados,
                valor_estado=dialogo_campos.get_valor_estado(),
                valor_caratula=dialogo_campos.get_valor_caratula(),
            )
            try:
                if _obtener_tema() == "light":
                    aplicar_tema_light(widget)
                else:
                    aplicar_tema_dark(widget)
            except Exception:
                pass
            widget.setProperty("base_nombre", str(nombre_base).upper())
            tabwidget.addTab(widget, f"CARGA BASE {str(nombre_base).upper()}")
            tabwidget.setCurrentWidget(widget)
            return
    except Exception as exc:
        import logging
        logging.exception("No se pudo abrir la plantilla editada %s: %s", nombre_base, exc)
        QMessageBox.critical(parent, "Error al cargar plantilla editada", str(exc))
        return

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

    # La pestaña siempre inicia con una sesión vacía. Nunca se cargan aquí
    # los registros históricos de la base; sólo se agregan filas al guardar.
    # Las plantillas simples reciben eliminación de filas de sesión mediante
    # el instalador común. Las plantillas con eliminación propia la conservan.
    try:
        if not hasattr(widget, "eliminar_registro"):
            from controller.eliminador_sesion import instalar_eliminacion_sesion
            instalar_eliminacion_sesion(widget)
    except Exception:
        import logging
        logging.exception("No se pudo instalar la eliminación de sesión para %s", nombre_base)

    # Estado: aplicar valor por defecto del combobox (DATCORR/VERIFICADO) siempre habilitado y editable
    try:
        valor_estado = None
        if hasattr(dialogo_campos, 'get_valor_estado'):
            valor_estado = dialogo_campos.get_valor_estado()
        elif hasattr(dialogo_campos, 'combo_estado') and dialogo_campos.combo_estado is not None:
            try:
                valor_estado = dialogo_campos.combo_estado.currentText()
            except Exception:
                valor_estado = None
        if valor_estado:
            # buscar line_estado (con o sin sufijo _listado_nuevo) y fijar texto sin deshabilitar
            from PySide6.QtWidgets import QLineEdit
            encontrado = False
            for le in widget.findChildren(QLineEdit):
                if 'estado' in le.objectName().lower():
                    le.setEnabled(True)
                    le.setReadOnly(False)
                    le.setText(valor_estado)
                    # limpiar estilo deshabilitado si lo tuviera
                    try:
                        le.setStyleSheet("")
                    except Exception:
                        pass
                    encontrado = True
                    break
            if not encontrado and hasattr(widget, 'ui'):
                for cand in ["line_estado", "line_estado_listado_nuevo", "line_estado_ips"]:
                    if hasattr(widget.ui, cand):
                        try:
                            w = getattr(widget.ui, cand)
                            if w is not None:
                                w.setEnabled(True)
                                w.setReadOnly(False)
                                w.setText(valor_estado)
                                w.setStyleSheet("")
                                break
                        except Exception:
                            pass
            # asegurar que campos_habilitados incluya estado (ya lo hace el diálogo)
            try:
                if hasattr(widget, 'campos_habilitados') and widget.campos_habilitados is not None:
                    widget.campos_habilitados.add("estado")
            except Exception:
                pass
    except Exception:
        pass

    # Carátula: aplicar texto predefinido BASE.upper() siempre habilitada y editable
    try:
        valor_caratula = None
        if hasattr(dialogo_campos, 'get_valor_caratula'):
            valor_caratula = dialogo_campos.get_valor_caratula()
        elif hasattr(dialogo_campos, 'edit_caratula') and dialogo_campos.edit_caratula is not None:
            try:
                valor_caratula = dialogo_campos.edit_caratula.text()
            except Exception:
                valor_caratula = None
        if not valor_caratula and getattr(dialogo_campos, 'caratula_existe', False):
            valor_caratula = dialogo_campos.nombre_base.upper() if hasattr(dialogo_campos, 'nombre_base') else nombre_base.upper()
        if valor_caratula:
            from PySide6.QtWidgets import QLineEdit
            encontrado = False
            for le in widget.findChildren(QLineEdit):
                if 'caratula' in le.objectName().lower():
                    le.setEnabled(True)
                    le.setReadOnly(False)
                    le.setText(valor_caratula)
                    try:
                        le.setStyleSheet("")
                    except Exception:
                        pass
                    encontrado = True
                    break
            if not encontrado and hasattr(widget, 'ui'):
                for cand in ["line_caratula", "line_caratula_listado_nuevo"]:
                    if hasattr(widget.ui, cand):
                        try:
                            w = getattr(widget.ui, cand)
                            if w is not None:
                                w.setEnabled(True)
                                w.setReadOnly(False)
                                w.setText(valor_caratula)
                                w.setStyleSheet("")
                                break
                        except Exception:
                            pass
            try:
                if hasattr(widget, 'campos_habilitados') and widget.campos_habilitados is not None:
                    widget.campos_habilitados.add("caratula")
            except Exception:
                pass
    except Exception:
        pass

    # Aplicar tema actual (sobrescribe estilos inline claros del .ui)
    if _obtener_tema() == "light":
        aplicar_tema_light(widget)
    else:
        aplicar_tema_dark(widget)

    # Re-aplicar alto contraste para deshabilitados DESPUÉS del tema
    # (aplicar_tema_* hace for hijo in findChildren: hijo.setStyleSheet(TEMA) y borra el estilo ID #objectName:disabled)
    try:
        from controller.helpers_campos import aplicar_campos_habilitados as _reaplicar_disabled
        _reaplicar_disabled(widget, campos_habilitados)
    except Exception:
        pass
    # Re-inyectar estado/caratula con valores por defecto (el tema pudo limpiar texto/estilo)
    try:
        # estado
        valor_estado = None
        if hasattr(dialogo_campos, 'get_valor_estado'):
            valor_estado = dialogo_campos.get_valor_estado()
        if valor_estado:
            from PySide6.QtWidgets import QLineEdit as _QLE2
            for le in widget.findChildren(_QLE2):
                if 'estado' in le.objectName().lower():
                    le.setEnabled(True)
                    le.setReadOnly(False)
                    le.setText(valor_estado)
                    try:
                        # limpiar posible estilo deshabilitado heredado y forzar repolish
                        # no tocar stylesheet del tema, solo asegurar enabled
                        le.style().unpolish(le)
                        le.style().polish(le)
                    except Exception:
                        pass
                    break
        # caratula
        valor_caratula = None
        if hasattr(dialogo_campos, 'get_valor_caratula'):
            valor_caratula = dialogo_campos.get_valor_caratula()
        if not valor_caratula and getattr(dialogo_campos, 'caratula_existe', False):
            valor_caratula = dialogo_campos.nombre_base.upper() if hasattr(dialogo_campos, 'nombre_base') else nombre_base.upper()
        if valor_caratula:
            from PySide6.QtWidgets import QLineEdit as _QLE3
            for le in widget.findChildren(_QLE3):
                if 'caratula' in le.objectName().lower():
                    le.setEnabled(True)
                    le.setReadOnly(False)
                    le.setText(valor_caratula)
                    try:
                        le.style().unpolish(le)
                        le.style().polish(le)
                    except Exception:
                        pass
                    break
    except Exception:
        pass

    widget.setProperty("base_nombre", nombre_base)
    try:
        from controller.auditoria_actividad import instrumentar_dao
        instrumentar_dao(getattr(widget, "dao", None), nombre_base)
        from controller.auditoria_actividad import registrar_evento
        registrar_evento("CARGA_PLANTILLA", origen="cargador_plantillas",
                         base=nombre_base)
    except Exception:
        import logging
        logging.exception("No se pudo instrumentar/auditar la plantilla %s", nombre_base)

    # Regla común para plantillas actuales y futuras: navegación Enter.
    try:
        from controller.helpers_campos import (
            instalar_navegacion_enter,
            instalar_retorno_foco_sesion,
        )
        instalar_navegacion_enter(widget)
        instalar_retorno_foco_sesion(widget)
    except Exception:
        pass

    titulo = f"CARGA BASE {nombre_base}"
    tabwidget.addTab(widget, titulo)
    tabwidget.setCurrentWidget(widget)
