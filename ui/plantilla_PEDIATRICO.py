# ui/plantilla_pediatrico.py

import os
from PySide6.QtWidgets import QWidget, QVBoxLayout
from PySide6.QtUiTools import QUiLoader
from PySide6.QtCore import QFile

import os

from PySide6.QtWidgets import QWidget, QVBoxLayout, QMessageBox
from PySide6.QtUiTools import QUiLoader
from PySide6.QtCore import QFile

from model.datcorr_dao_pediatrico import DatcorrDAO

from ui.styles import style_messagebox_dark
from ui.styles import style_lineedit_error

from PySide6.QtGui import QStandardItemModel, QStandardItem

from PySide6.QtCore import QTimer

from ui.styles import style_lineedit_validation
from controller.helpers_campos import aplicar_campos_habilitados, obtener_valor_campo, es_campo_habilitado, instalar_checks_mantener, debe_limpiar_campo
from controller.delegates_carga import EditorAlturaCompletaDelegate
from ui.fondo_manager import aplicar_fondo_efecto_actual

from PySide6.QtCore import Qt
from PySide6.QtGui import QStandardItem

from PySide6.QtCore import QTimer, Qt, QEvent
from PySide6.QtWidgets import QLabel

from utils import obtener_ruta_bases

import os
import sqlite3
from database.conexion import get_conn

from PySide6.QtCore import (
    Qt,
    QPoint,
    QTimer
)

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMessageBox
)

from PySide6.QtGui import (
    QStandardItemModel
)

try:
    import ui.labels_png_rc
except ImportError:
    pass

class Plantilla(QWidget):
    CAMPOS_CARGA_POR_ORIGEN = {
        "denominacion": [
            "denominacion",
            "documento", "caratula",
            "hh_cc", 
        ],
        "documento": [
            "denominacion",
            "documento", "caratula",
            "hh_cc", 
        ],
        "hh_cc": [
            "denominacion",
            "documento", "caratula",
            "hh_cc", 
        ]
    }

    MAPEO_COLUMNAS_DB = {
            "Caja": "caja",
            "Estado": "estado",
            "Carátula": "caratula",
            "Egreso": "egreso",
            "Ingreso": "ingreso",
            "Observaciones": "observaciones",
            "Fecha": "fecha",
            "Denominación": "denominacion",           
            "HH.CC.": "hh_cc",
            "Documento": "documento",
        }
    
    def __init__(self, base_actual, parent=None, campos_habilitados=None):
        super().__init__(parent)

        self.base_actual = base_actual  # ✅ CLAVE
        self.campos_habilitados = campos_habilitados

        ruta_ui = os.path.join(
            os.path.dirname(__file__),
            "plantilla_pediatrico.ui"
        )

        loader = QUiLoader()
        archivo_ui = QFile(ruta_ui)
        archivo_ui.open(QFile.ReadOnly)

        self.ui = loader.load(archivo_ui, self)
        archivo_ui.close()

        self._actualizando = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.ui)

        # ---------- ESTILOS ----------
        self.setStyleSheet(style_lineedit_validation())


        # ---------- NAVEGACIÓN ENTER ----------
        self._configurar_navegacion_enter()

        # ---------- FOCO INICIAL ----------
        QTimer.singleShot(
            0,
            self.ui.line_caja.setFocus
        )        

         # ---------- CONEXIÓN DB ----------
        ruta_db = os.path.join(
            obtener_ruta_bases(),
            f"{self.base_actual}.db"
        )

        self.dao = DatcorrDAO(ruta_db)

        # Aplicar campos habilitados (los deshabilitados quedan en "-")
        try:
            aplicar_campos_habilitados(self, campos_habilitados)
        except Exception:
            pass

        # Checks "mantener valor" por input (activado = conserva, sin check = limpia).
        # Dinámicos: pueden activarse/desactivarse en cualquier momento de la carga.
        try:
            instalar_checks_mantener(self, [
                ("caja", getattr(self.ui, "line_caja", None)),
                ("estado", getattr(self.ui, "line_estado", None)),
                ("caratula", getattr(self.ui, "line_caratula", None)),
                ("egreso", getattr(self.ui, "line_egreso", None)),
                ("ingreso", getattr(self.ui, "line_ingreso", None)),
                ("observaciones", getattr(self.ui, "line_observaciones", None)),
                ("fecha", getattr(self.ui, "line_fecha", None)),
                ("denominacion", getattr(self.ui, "line_denominacion", None)),
                ("hh_cc", getattr(self.ui, "line_hh_cc", None)),
                ("documento", getattr(self.ui, "line_documento", None)),
            ])
        except Exception:
            pass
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

        # ---------- CONEXIÓN BOTÓN ----------
        self.ui.pushButton_guardar_carga_pediatrico.clicked.connect(
            self.guardar_registro
        )
        
        # ---------- MODELO TREEVIEW (SESION ACTUAL) ----------
        self.modelo_sesion = QStandardItemModel(self)
        self.modelo_sesion.itemChanged.connect(self._item_editado)
        self.modelo_sesion.setHorizontalHeaderLabels([
            "Caja",
            "Estado",
            "Carátula",
            "Egreso",
            "Ingreso",
            "Observaciones",
            "Fecha",
            "Denominación",           
            "HH.CC.",
            "Documento"           
        ])

        self.ui.treeView_carga_pediatrico.setModel(self.modelo_sesion)
        self.ui.treeView_carga_pediatrico.setRootIsDecorated(False)
        self.ui.treeView_carga_pediatrico.setAlternatingRowColors(True)  

        self.ui.treeView_carga_pediatrico.setFocusPolicy(Qt.StrongFocus)
        # Delegate para edición con altura completa (evita texto recortado en doble-click)
        self._delegate_carga = EditorAlturaCompletaDelegate(self.ui.treeView_carga_pediatrico)
        self.ui.treeView_carga_pediatrico.setItemDelegate(self._delegate_carga)
        self.ui.treeView_carga_pediatrico.setUniformRowHeights(False) 

        # ---------- AUTOCOMPLETADO ----------
        self._init_autocompletado() 

    def _init_autocompletado(self):
        self.autocomplete_campos = {
            #self.ui.line_denominacion: "denominacion",
            #self.ui.line_hh_cc: "hh_cc",
            #self.ui.line_documento: "documento",
        }

        self._timer_autocomplete = QTimer(self)
        self._timer_autocomplete.setSingleShot(True)
        self._timer_autocomplete.timeout.connect(
            self._ejecutar_busqueda_autocomplete
        )

        self._texto_pendiente = ""
        self._lineedit_pendiente = None

        self.lista_autocomplete = QListWidget(self)
        self.lista_autocomplete.setWindowFlags(
            Qt.FramelessWindowHint | Qt.Tool
        )
        self.lista_autocomplete.setFocusPolicy(Qt.NoFocus)
        self.lista_autocomplete.setMouseTracking(True)

        self.lista_autocomplete.itemClicked.connect(
            self._autocomplete_item_seleccionado
        )

        self._campo_autocomplete_actual = None

        for lineedit in self.autocomplete_campos:
            lineedit.textEdited.connect(
                lambda texto, le=lineedit: self._buscar_autocomplete(le, texto)
            )

        for line in (
            self.ui.line_denominacion,
            self.ui.line_hh_cc,
            self.ui.line_documento
        ):
            line.installEventFilter(self)

    def _buscar_autocomplete(self, lineedit, texto):
        if self._actualizando:
            return

        if len(texto) < 1:
            self.lista_autocomplete.hide()
            return

        # Guardamos intención
        self._lineedit_pendiente = lineedit
        self._texto_pendiente = texto

        # Reinicia el debounce
        self._timer_autocomplete.start(250)

    def _ejecutar_busqueda_autocomplete(self):
        lineedit = self._lineedit_pendiente
        texto = self._texto_pendiente

        if not lineedit or len(texto) < 1:
            return

        columna = self.autocomplete_campos[lineedit]

        try:
            with get_conn(os.path.join(obtener_ruta_bases(), f"{self.base_actual}.db")) as conn:
                cursor = conn.cursor()

                cursor.execute(f"""
                    SELECT id_Datcorr_database, {columna}
                    FROM Datcorr_database
                    WHERE {columna} LIKE ?
                    LIMIT 30
                """, (f"%{texto}%",))

                resultados = cursor.fetchall()

        except Exception:
            self.lista_autocomplete.hide()
            return

        if not resultados:
            self.lista_autocomplete.hide()
            return

        self.lista_autocomplete.clear()

        for id_registro, valor in resultados:
            item = QListWidgetItem(str(valor))
            item.setData(Qt.UserRole, id_registro)
            self.lista_autocomplete.addItem(item)

        self._campo_autocomplete_actual = lineedit
        self._mostrar_lista_autocomplete(lineedit)

        
    def _mostrar_lista_autocomplete(self, lineedit):
        pos = lineedit.mapToGlobal(QPoint(0, lineedit.height()))
        self.lista_autocomplete.move(pos)
        self.lista_autocomplete.setFixedWidth(lineedit.width())
        self.lista_autocomplete.show()

    def _autocomplete_item_seleccionado(self, item):
        id_registro = item.data(Qt.UserRole)
        self.lista_autocomplete.hide()
    
        self._cargar_fila_completa(id_registro)

    def _cargar_fila_completa(self, id_registro):
        if not self._campo_autocomplete_actual:
            return

        columna_origen = self.autocomplete_campos.get(
            self._campo_autocomplete_actual
        )

        if columna_origen not in self.CAMPOS_CARGA_POR_ORIGEN:
            return

        campos_a_cargar = self.CAMPOS_CARGA_POR_ORIGEN[columna_origen]

        try:
            with get_conn(os.path.join(obtener_ruta_bases(), f"{self.base_actual}.db")) as conn:
                cursor = conn.cursor()

                cursor.execute("""
                        SELECT caja,
                               estado,
                               caratula, 
                               egreso,
                               ingreso,                           
                               observaciones,
                               fecha,
                               denominacion,  
                               hh_cc,                           
                               documento                                                                 
                           
                    FROM Datcorr_database
                    WHERE id_Datcorr_database = ?
                """, (id_registro,))

                fila = cursor.fetchone()

            if not fila:
                return

            self._actualizando = True

            datos = {
                "caja": fila[0],
                "estado": fila[1], 
                "caratula": fila[2],
                "egreso": fila[3],
                "ingreso": fila[4],
                "observaciones": fila[5],
                "fecha": fila[6],                  
                "denominacion": fila[7],                
                "hh_cc": fila[8],                
                "documento": fila[9],                                          
            }

            # 🔹 Asignación SELECTIVA
            if "caja" in campos_a_cargar:
                self.ui.line_caja.setText(datos["caja"] or "")  

            if "estado" in campos_a_cargar:
                self.ui.line_estado.setText(datos["estado"] or "") 

            if "caratula" in campos_a_cargar:
                self.ui.line_caratula.setText(datos["caratula"] or "")

            if "egreso" in campos_a_cargar:
                self.ui.line_egreso.setText(datos["egreso"] or "") 

            if "ingreso" in campos_a_cargar:
                self.ui.line_ingreso.setText(datos["ingreso"] or "")            

            if "observaciones" in campos_a_cargar:
                self.ui.line_observaciones.setText(datos["observaciones"] or "") 

            if "fecha" in campos_a_cargar:
                self.ui.line_fecha.setText(datos["fecha"] or "")            

            if "denominacion" in campos_a_cargar:
                self.ui.line_denominacion.setText(datos["denominacion"] or "") 

            if "hh_cc" in campos_a_cargar:
                self.ui.line_hh_cc.setText(datos["hh_cc"] or "")              

            if "documento" in campos_a_cargar:
                self.ui.line_documento.setText(datos["documento"] or "")                                           

        finally:
            self._actualizando = False
            self.lista_autocomplete.hide()

        self.ui.line_denominacion.setFocus()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress:

            if not self.lista_autocomplete.isVisible():
                return super().eventFilter(obj, event)

            key = event.key()

            # ESC → cerrar lista
            if key == Qt.Key_Escape:
                self.lista_autocomplete.hide()
                return True

            # ENTER → aceptar selección
            if key in (Qt.Key_Return, Qt.Key_Enter):
                self._aceptar_autocomplete()
                return True

            # ↓ navegar lista
            if key == Qt.Key_Down:
                fila = self.lista_autocomplete.currentRow()
                if fila < self.lista_autocomplete.count() - 1:
                    self.lista_autocomplete.setCurrentRow(fila + 1)
                return True

            # ↑ navegar lista
            if key == Qt.Key_Up:
                fila = self.lista_autocomplete.currentRow()
                if fila > 0:
                    self.lista_autocomplete.setCurrentRow(fila - 1)
                return True

        return super().eventFilter(obj, event)
    
    def _aceptar_autocomplete(self):
        item = self.lista_autocomplete.currentItem()

        # Si no hay selección, tomar el primero
        if not item and self.lista_autocomplete.count() > 0:
            item = self.lista_autocomplete.item(0)

        if not item:
            return

        texto = item.text()
        id_registro = item.data(Qt.UserRole)

        lineedit = self._campo_autocomplete_actual
        if not lineedit:
            return

        # Evita loop de señales
        self._actualizando = True
        lineedit.setText(texto)
        self._actualizando = False

        self.lista_autocomplete.hide()

        # Cargar datos completos del registro
        self._cargar_fila_completa(id_registro)

    def _item_editado(self, item):

        if self._actualizando:
            return

        id_registro = item.data(Qt.UserRole)
        if id_registro is None:
            return

        columna = item.column()
        nuevo_valor = item.text()

        nombre_visible = self.modelo_sesion.horizontalHeaderItem(columna).text()

        if nombre_visible not in self.MAPEO_COLUMNAS_DB:
            return

        columna_db = self.MAPEO_COLUMNAS_DB[nombre_visible]

        try:
            self._actualizando = True

            self.dao.actualizar(
                id_registro=id_registro,
                columna=columna_db,
                valor=nuevo_valor
            )

            print(
                f"UPDATE OK -> ID:{id_registro} | "
                f"{columna_db} = {nuevo_valor}"
            )

            # ✅ AVISO VISUAL
            self._mostrar_aviso("✔ Cambios guardados", tiempo_ms=2500)

        except Exception as e:
            QMessageBox.critical(
                self,
                "Error al actualizar",
                str(e)
            )

        finally:
            self._actualizando = False


    def _configurar_navegacion_enter(self):
        campos = [
            self.ui.line_caja,
            self.ui.line_estado,
            self.ui.line_caratula,
            self.ui.line_egreso,
            self.ui.line_ingreso,
            self.ui.line_observaciones,
            self.ui.line_fecha,
            self.ui.line_documento, 
            self.ui.line_denominacion,           
            self.ui.line_hh_cc,
                      
        ]

        for actual, siguiente in zip(campos, campos[1:]):
            actual.returnPressed.connect(
                lambda s=siguiente: self._pasar_foco(s)
            )

    def _pasar_foco(self, widget):
        widget.setFocus()
        widget.selectAll()

    def _validar_campos_obligatorios(self):

        campos = [
            ("Caja", self.ui.line_caja),
            ("Estado", self.ui.line_estado),
            ("Carátula", self.ui.line_caratula),
            ("Egreso", self.ui.line_egreso),
            ("Ingreso", self.ui.line_ingreso),
            ("Observaciones", self.ui.line_observaciones),
            ("Fecha", self.ui.line_fecha),
            ("Denominación", self.ui.line_denominacion),            
            ("HH.CC.", self.ui.line_hh_cc),
            ("Documento", self.ui.line_documento),            
        ]

        for nombre, widget in campos:
            # Saltar validación si el campo está deshabilitado (se guarda como "-")
            db_col = None
            # Mapear nombre visible a db_col usando MAPEO_COLUMNAS_DB
            for disp, db in self.MAPEO_COLUMNAS_DB.items():
                if disp == nombre:
                    db_col = db
                    break
            if db_col and not es_campo_habilitado(self, db_col):
                continue
            widget.setProperty("error", False)
            widget.style().unpolish(widget)
            widget.style().polish(widget)

            if not widget.text().strip():
                widget.setProperty("error", True)
                widget.style().unpolish(widget)
                widget.style().polish(widget)

                QMessageBox.warning(
                    self,
                    "Campo obligatorio",
                    f"El campo «{nombre}» no puede estar vacío."
                )
                widget.setFocus()
                widget.selectAll()
                return False

        return True
    
    def guardar_registro(self):
        if not self._validar_campos_obligatorios():
            return   # ❌ corta el guardado
        
        try:
            datos = [
                obtener_valor_campo(self, "caja", self.ui.line_caja),
                obtener_valor_campo(self, "estado", self.ui.line_estado),
                obtener_valor_campo(self, "caratula", self.ui.line_caratula),
                obtener_valor_campo(self, "egreso", self.ui.line_egreso),
                obtener_valor_campo(self, "ingreso", self.ui.line_ingreso),
                obtener_valor_campo(self, "observaciones", self.ui.line_observaciones),
                obtener_valor_campo(self, "fecha", self.ui.line_fecha),
                obtener_valor_campo(self, "denominacion", self.ui.line_denominacion),
                obtener_valor_campo(self, "hh_cc", self.ui.line_hh_cc),
                obtener_valor_campo(self, "documento", self.ui.line_documento),
            ]
    
            # ---- INSERTAR EN DB Y OBTENER ID ----
            id_registro = self.dao.insertar(*datos)

            # ---- CREAR FILA ----
            fila = []

            for valor in datos:
                item = QStandardItem(valor)
                item.setEditable(True)

                # 🔑 Guardamos el ID en cada celda
                item.setData(id_registro, Qt.UserRole)

                fila.append(item)

            self.modelo_sesion.appendRow(fila)

    
            self.limpiar_campos()
    
        except Exception as e:
            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Critical)
            msg.setWindowTitle("Error al guardar")
            msg.setText(str(e))
            msg.setStyleSheet(style_messagebox_dark())
            msg.exec()

    def _mostrar_aviso(self, texto, tiempo_ms=2000):
        """
        Aviso visual temporal tipo 'toast'
        """

        # 🔒 Si existe un aviso previo, eliminarlo de forma segura
        if hasattr(self, "_label_aviso") and self._label_aviso is not None:
            try:
                self._label_aviso.deleteLater()
            except RuntimeError:
                pass
            self._label_aviso = None

        label = QLabel(texto, self)
        label.setAlignment(Qt.AlignCenter)

        label.setStyleSheet("""
            QLabel {
                background-color: #2e7d32;
                color: white;
                padding: 8px 16px;
                border-radius: 6px;
                font-weight: bold;
            }
        """)

        label.adjustSize()

        # 📍 Posición
        x = self.width() - label.width() - 20
        y = self.height() - label.height() - 20
        label.move(x, y)

        label.show()

        self._label_aviso = label  # ✅ nueva referencia válida

        QTimer.singleShot(
            tiempo_ms,
            lambda: self._cerrar_aviso()
        )

    def _cerrar_aviso(self):
        if hasattr(self, "_label_aviso") and self._label_aviso is not None:
            try:
                self._label_aviso.deleteLater()
            except RuntimeError:
                pass
            self._label_aviso = None

    def limpiar_campos(self):
        # Limpieza selectiva: solo se limpia el campo cuyo check está SIN check.
        # Check activado (defecto) = conserva el valor tras guardar.
        for db_col, widget in [
            ("caja", self.ui.line_caja),
            ("estado", self.ui.line_estado),
            ("caratula", self.ui.line_caratula),
            ("egreso", self.ui.line_egreso),
            ("ingreso", self.ui.line_ingreso),
            ("observaciones", self.ui.line_observaciones),
            ("fecha", self.ui.line_fecha),
            ("denominacion", self.ui.line_denominacion),
            ("hh_cc", self.ui.line_hh_cc),
            ("documento", self.ui.line_documento),
        ]:
            if es_campo_habilitado(self, db_col) and debe_limpiar_campo(self, db_col):
                try:
                    widget.clear()
                except Exception:
                    pass

        self.ui.line_denominacion.setFocus()

    def eliminar_registro(self):
        index = self.ui.treeView_carga_pediatrico.currentIndex()

        if not index.isValid():
            return  # nada seleccionado, no molestamos

        fila = index.row()

        item = self.modelo_sesion.item(fila, 0)
        id_registro = item.data(Qt.UserRole)

        if id_registro is None:
            return  # fila inválida o corrupta

        confirmar = QMessageBox.question(
            self,
            "Eliminar registro",
            "¿Eliminar definitivamente este registro?\nEsta acción no se puede deshacer.",
            QMessageBox.Yes | QMessageBox.No
        )

        if confirmar != QMessageBox.Yes:
            return

        try:
            # DB
            self.dao.eliminar(id_registro)

            # TreeView (solo esta sesión)
            self.modelo_sesion.removeRow(fila)

        except Exception as e:
            QMessageBox.critical(
                self,
                "Error al eliminar",
                str(e)
            )

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Delete:
            self.eliminar_registro()
            return

        super().keyPressEvent(event)