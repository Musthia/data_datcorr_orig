# controller/eliminador_plantillas.py
"""
Eliminador de plantillas: borra .ui, .py y DAO, mueve .db a archivados_bd
con doble confirmación (password + nombre exacto).
"""

import os
import sys
import shutil
import sqlite3
from database.conexion import get_conn, get_conn_raw
import glob
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QComboBox, QPushButton, QMessageBox, QInputDialog, QLineEdit
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor

from ui.styles import (
    style_dialog_dark, style_dialog_light,
    style_pushbutton_dark, style_pushbutton_light,
    style_combobox_dark, style_combobox_light,
)
from ui.fondo_manager import aplicar_fondo_efecto_actual
from utils import obtener_ruta_bases


def _es_claro():
    try:
        from ui.theme import _obtener_tema
        return _obtener_tema() == "light"
    except Exception:
        return False

def _dialog_style(): return style_dialog_light() if _es_claro() else style_dialog_dark()
def _push_style(): return style_pushbutton_light() if _es_claro() else style_pushbutton_dark()
def _combo_style(): return style_combobox_light() if _es_claro() else style_combobox_dark()


def _ruta_base_archivos():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.abspath(".")


def _verificar_password(parent, password_ingresado):
    """Verifica contra hash de maestro en config y contra hashes en User_data.db"""
    import bcrypt
    from config.settings import MASTER_PASSWORD_HASH
    
    if not password_ingresado:
        return False
    
    # Verificar contra hash de maestro desde config
    try:
        if MASTER_PASSWORD_HASH and bcrypt.checkpw(
            password_ingresado.encode("utf-8"),
            MASTER_PASSWORD_HASH.encode("utf-8")
        ):
            return True
    except Exception:
        pass
    
    # Verificar contra hashes de usuarios en la DB
    try:
        db_path = os.path.join("database", "User_data.db")
        if not os.path.exists(db_path) and getattr(sys, 'frozen', False):
            exe_dir = os.path.dirname(sys.executable)
            alt = os.path.join(exe_dir, "database", "User_data.db")
            if os.path.exists(alt):
                db_path = alt
        if os.path.exists(db_path):
            conn = get_conn_raw(db_path)
            cur = conn.cursor()
            cur.execute("SELECT contrasena FROM Usuarios_database")
            for row in cur.fetchall():
                stored_hash = row[0]
                if stored_hash and bcrypt.checkpw(
                    password_ingresado.encode("utf-8"),
                    stored_hash.encode("utf-8")
                ):
                    conn.close()
                    return True
            conn.close()
    except Exception:
        pass
    return False


def _listar_plantillas_disponibles():
    """Lista plantillas detectadas por archivos .py/.ui y .db"""
    base_dir = _ruta_base_archivos()
    ui_dir = os.path.join(base_dir, "ui")
    plantillas = set()
    # Por archivos plantilla_*.py
    for p in glob.glob(os.path.join(ui_dir, "plantilla_*.py")):
        name = os.path.splitext(os.path.basename(p))[0].replace("plantilla_", "")
        if name and not name.startswith("__"):
            plantillas.add(name.upper())
    # Por archivos .db (por si hay DB sin plantilla)
    try:
        bases_g = obtener_ruta_bases()
        if os.path.exists(bases_g):
            for f in os.listdir(bases_g):
                if f.lower().endswith(".db"):
                    plantillas.add(os.path.splitext(f)[0].upper())
    except Exception:
        pass
    # Filtrar vacíos y ordenar, excluir plantillas protegidas si se desea (por ahora todas)
    # Opcional: proteger las 6 originales
    protegidas = {"ESCRIBANIA", "IGPJ", "IGPJ_LISTADO_NUEVO", "IPS", "MATERNIDAD", "PEDIATRICO"}
    # Permitir borrar todas, pero marcar protegidas
    return sorted(plantillas), protegidas


def eliminar_recursos_plantilla(nombre_base, parent=None):
    """
    Elimina recursos de la plantilla excepto la DB que se mueve a archivados_bd.
    Retorna (ok:bool, mensaje:str)
    """
    nombre_lower = nombre_base.lower()
    nombre_upper = nombre_base.upper()
    base_dir = _ruta_base_archivos()
    ui_dir = os.path.join(base_dir, "ui")
    model_dir = os.path.join(base_dir, "model")

    # Cerrar pestaña si está abierta
    try:
        if parent and hasattr(parent, "ui") and hasattr(parent.ui, "tabwidget_resultados_consulta"):
            tab = parent.ui.tabwidget_resultados_consulta
            for i in range(tab.count() - 1, -1, -1):
                w = tab.widget(i)
                if w and w.property("base_nombre") == nombre_upper:
                    tab.removeTab(i)
                    w.deleteLater()
                elif w and w.property("base_nombre") == nombre_base:
                    tab.removeTab(i)
                    w.deleteLater()
    except Exception:
        pass

    # Archivos a eliminar
    archivos_a_borrar = [
        os.path.join(ui_dir, f"plantilla_{nombre_lower}.ui"),
        os.path.join(ui_dir, f"plantilla_{nombre_upper}.py"),
        os.path.join(ui_dir, f"plantilla_{nombre_lower}.py"),  # por si existe en minúscula
        os.path.join(model_dir, f"datcorr_dao_{nombre_lower}.py"),
    ]
    # También .pyc en __pycache__
    for base in [nombre_lower, nombre_upper]:
        pycache_ui = os.path.join(ui_dir, "__pycache__", f"plantilla_{base}.cpython-*.pyc")
        archivos_a_borrar.extend(glob.glob(pycache_ui))
        pycache_model = os.path.join(model_dir, "__pycache__", f"datcorr_dao_{base}.cpython-*.pyc")
        archivos_a_borrar.extend(glob.glob(pycache_model))

    eliminados = []
    errores = []
    for ruta in archivos_a_borrar:
        # Expandir glob si contiene *
        if "*" in ruta:
            for f in glob.glob(ruta):
                try:
                    if os.path.isfile(f):
                        os.remove(f)
                        eliminados.append(os.path.basename(f))
                except Exception as e:
                    errores.append(f"{f}: {e}")
        else:
            if os.path.exists(ruta):
                try:
                    os.remove(ruta)
                    eliminados.append(os.path.basename(ruta))
                except Exception as e:
                    errores.append(f"{ruta}: {e}")

    # Mover DB a archivados_bd
    origen_db = None
    # Buscar DB con mayúsculas o minúsculas
    for cand in [os.path.join(obtener_ruta_bases(), f"{nombre_upper}.db"),
                 os.path.join(obtener_ruta_bases(), f"{nombre_lower}.db"),
                 os.path.join(obtener_ruta_bases(), f"{nombre_base}.db")]:
        if os.path.exists(cand):
            origen_db = cand
            break

    db_movida = False
    if origen_db and os.path.exists(origen_db):
        try:
            archivados_dir = os.path.join(os.path.dirname(obtener_ruta_bases()), "archivados_bd")
            # En producción, archivados_bd al lado del exe
            if getattr(sys, 'frozen', False):
                archivados_dir = os.path.join(os.path.dirname(sys.executable), "archivados_bd")
            else:
                # En desarrollo, en la raíz del proyecto
                archivados_dir = os.path.join(base_dir, "archivados_bd")
            os.makedirs(archivados_dir, exist_ok=True)
            destino = os.path.join(archivados_dir, os.path.basename(origen_db))
            # Si ya existe en destino, sobrescribir con sufijo
            if os.path.exists(destino):
                base_name, ext = os.path.splitext(os.path.basename(origen_db))
                import time
                destino = os.path.join(archivados_dir, f"{base_name}_{int(time.time())}{ext}")
            shutil.move(origen_db, destino)
            db_movida = True
            eliminados.append(f"DB movida a archivados_bd/{os.path.basename(destino)}")
        except Exception as e:
            errores.append(f"DB {origen_db}: {e}")
    else:
        errores.append(f"DB no encontrada para {nombre_base}")

    if errores and not eliminados and not db_movida:
        return False, "No se pudo eliminar: " + "; ".join(errores)
    if errores:
        return True, "Eliminado parcialmente. " + "; ".join(errores) + " | " + ", ".join(eliminados)
    return True, "Plantilla eliminada. Archivos borrados: " + ", ".join(eliminados) if eliminados else "DB archivada correctamente"


class DialogoEliminarPlantilla(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Eliminar Plantilla")
        self.setMinimumSize(420, 280)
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

        self._plantilla_seleccionada = None

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(12, 12, 12, 12)

        titulo = QLabel("<b>Eliminar plantilla y recursos</b>")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        titulo.setStyleSheet("color: #e53935; font-size: 14px; background: transparent;")
        layout.addWidget(titulo)

        info = QLabel("La base de datos se moverá a <b>archivados_bd</b>.<br>Los archivos .ui, .py y DAO serán eliminados.")
        info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        info.setWordWrap(True)
        info.setStyleSheet("color: #999999; font-size: 11px; background: transparent;" if not _es_claro() else "color: #6a6a6a; font-size: 11px; background: transparent;")
        layout.addWidget(info)

        plantillas, protegidas = _listar_plantillas_disponibles()
        self._protegidas = protegidas

        lbl = QLabel("Seleccione plantilla a eliminar:")
        lbl.setStyleSheet("color: #2d2d2d; font-weight: bold; background: transparent;" if _es_claro() else "color: #cccccc; font-weight: bold; background: transparent;")
        layout.addWidget(lbl)

        self.combo = QComboBox()
        self.combo.setStyleSheet(_combo_style())
        self.combo.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        if plantillas:
            for p in plantillas:
                # Marcar protegidas
                suffix = " (protegida)" if p in protegidas else ""
                self.combo.addItem(f"{p}{suffix}", userData=p)
        else:
            self.combo.addItem("No hay plantillas", userData=None)
            self.combo.setEnabled(False)
        layout.addWidget(self.combo)

        # Botones
        fila = QHBoxLayout()
        fila.addStretch(1)
        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_cancelar.setStyleSheet(_push_style())
        self.btn_cancelar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_cancelar.clicked.connect(self.reject)
        fila.addWidget(self.btn_cancelar)

        self.btn_eliminar = QPushButton("Eliminar")
        self.btn_eliminar.setStyleSheet(_push_style())
        # Hacerlo rojo para peligro
        if _es_claro():
            self.btn_eliminar.setStyleSheet("QPushButton { background-color: #e53935; color: #ffffff; border: 1px solid #c62828; border-radius: 4px; padding: 6px 12px; font-weight: bold; } QPushButton:hover { background-color: #c62828; }")
        else:
            self.btn_eliminar.setStyleSheet("QPushButton { background-color: #c62828; color: #ffffff; border: 1px solid #8b0000; border-radius: 4px; padding: 6px 12px; font-weight: bold; } QPushButton:hover { background-color: #e53935; }")
        self.btn_eliminar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_eliminar.clicked.connect(self._intentar_eliminar)
        fila.addWidget(self.btn_eliminar)

        layout.addLayout(fila)

    def _intentar_eliminar(self):
        idx = self.combo.currentIndex()
        nombre = self.combo.currentData()
        if not nombre:
            # Si tiene sufijo (protegida), extraer
            txt = self.combo.currentText()
            nombre = txt.split(" ")[0].strip().upper()

        if not nombre or nombre == "No hay plantillas":
            QMessageBox.warning(self, "Sin selección", "Seleccione una plantilla.")
            return

        # Advertencia si es protegida
        if nombre in self._protegidas:
            ret = QMessageBox.warning(
                self, "Plantilla protegida",
                f"La plantilla <b>{nombre}</b> es una de las originales del sistema.<br>¿Está seguro que desea eliminarla?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            if ret != QMessageBox.Yes:
                return

        # Doble confirmación 1: password
        pwd, ok = QInputDialog.getText(
            self, "Confirmación 1/2 — Contraseña",
            f"Para eliminar '{nombre}' ingrese la contraseña de la aplicación:",
            QLineEdit.EchoMode.Password
        )
        if not ok:
            return
        if not _verificar_password(self, pwd):
            QMessageBox.critical(self, "Contraseña incorrecta", "La contraseña no es válida.")
            return

        # Doble confirmación 2: nombre exacto
        nombre2, ok2 = QInputDialog.getText(
            self, "Confirmación 2/2 — Nombre exacto",
            f"Escriba exactamente el nombre de la plantilla para confirmar:\n{nombre}",
            QLineEdit.EchoMode.Normal
        )
        if not ok2:
            return
        if nombre2.strip() != nombre:
            QMessageBox.critical(
                self, "Nombre incorrecto",
                f"Debe escribir exactamente:\n{nombre}\n\nIngresó:\n{nombre2.strip()}"
            )
            return

        # Proceder a eliminar
        ok, msg = eliminar_recursos_plantilla(nombre, parent=self.parent() if self.parent() else self)

        if ok:
            QMessageBox.information(self, "Eliminado", msg)
            self._plantilla_seleccionada = nombre
            self.accept()
        else:
            QMessageBox.critical(self, "Error", msg)

    def plantilla_eliminada(self):
        return getattr(self, "_plantilla_seleccionada", None)
