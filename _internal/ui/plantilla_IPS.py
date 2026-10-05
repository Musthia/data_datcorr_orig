# ui/plantilla_ips.py

# =========================
# Librerías estándar
# =========================
import os
import sqlite3
from database.conexion import get_conn

# =========================
# PySide6 - Widgets
# =========================
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QMessageBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
)

# =========================
# PySide6 - Core
# =========================
from PySide6.QtCore import (
    Qt,
    QFile,
    QTimer,
    QEvent,
    QPoint,
)

# =========================
# PySide6 - Gui
# =========================
from PySide6.QtGui import (
    QStandardItemModel,
    QStandardItem,
)

# =========================
# Qt Designer Loader
# =========================
from PySide6.QtUiTools import QUiLoader

# =========================
# Proyecto / Modelo
# =========================
from model.datcorr_dao_ips import DatcorrDAO
from utils import obtener_ruta_bases

# =========================
# Estilos
# =========================
from ui.styles import (
    style_messagebox_dark,
    style_lineedit_error,
    style_lineedit_validation,
)

from controller.helpers_campos import aplicar_campos_habilitados, obtener_valor_campo, es_campo_habilitado, instalar_checks_mantener, debe_limpiar_campo
from controller.delegates_carga import EditorAlturaCompletaDelegate
from ui.fondo_manager import aplicar_fondo_efecto_actual

# =========================
# Recursos Qt (icons / png)
# =========================
try:
    import ui.labels_png_rc
except ImportError:
    pass


class Plantilla(QWidget):
    CAMPOS_CARGA_POR_ORIGEN = {
        "denominacion": [
            "denominacion", "expediente",
            "documento", "caratula",
            "n_lote", 
        ],
        "expediente": [
            "denominacion", "expediente",
            "caratula",
            "n_lote", "documento"
        ],
        "documento": [
            "denominacion", "expediente",
            "caratula", 
            "n_lote", "documento"
        ],
        "n_lote": [
            "denominacion", "expediente",
            "caratula",
            "n_lote", "documento"
        ]
    }

    MAPEO_COLUMNAS_DB = {
            "Denominación": "denominacion",
            "Expediente": "expediente",
            "Documento": "documento",
            "Carátula": "caratula",
            "Estado": "estado",
            "Caja": "caja",
            "Lote": "n_lote",           
            "Ingreso": "ingreso",
            "Egreso": "egreso",
            "Últ. Mov.": "ultimo_movimiento",
        }
     
    def __init__(self, base_actual, parent=None, campos_habilitados=None):
        super().__init__(parent)

        self.base_actual = base_actual  # ✅ CLAVE
        self.campos_habilitados = campos_habilitados

        ruta_ui = os.path.join(
            os.path.dirname(__file__),
            "plantilla_ips.ui"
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
            self.ui.line_denominacion.setFocus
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
                ("denominacion", getattr(self.ui, "line_denominacion", None)),
                ("expediente", getattr(self.ui, "line_expediente", None)),
                ("documento", getattr(self.ui, "line_documento", None)),
                ("caratula", getattr(self.ui, "line_caratula", None)),
                ("estado", getattr(self.ui, "line_estado", None)),
                ("caja", getattr(self.ui, "line_caja", None)),
                ("n_lote", getattr(self.ui, "line_n_lote", None)),
                ("ingreso", getattr(self.ui, "line_ingreso", None)),
                ("egreso", getattr(self.ui, "line_egreso", None)),
                ("ultimo_movimiento", getattr(self.ui, "line_ult_mov", None)),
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
        self.ui.pushButton_guardar_carga_ips.clicked.connect(
            self.guardar_registro
        )
        
        # ---------- MODELO TREEVIEW (SESION ACTUAL) ----------
        self.modelo_sesion = QStandardItemModel(self)
        self.modelo_sesion.itemChanged.connect(self._item_editado)
        self.modelo_sesion.setHorizontalHeaderLabels([
            "Denominación",
            "Expediente",
            "Documento",
            "Carátula",
            "Estado",
            "Caja",
            "Lote",            
            "Ingreso",
            "Egreso",
            "Últ. Mov."            
        ])

        self.ui.treeView_carga_ips.setModel(self.modelo_sesion)
        self.ui.treeView_carga_ips.setRootIsDecorated(False)
        self.ui.treeView_carga_ips.setAlternatingRowColors(True)

        self.ui.treeView_carga_ips.setFocusPolicy(Qt.StrongFocus)
        # Delegate para edición con altura completa (evita texto recortado en doble-click)
        self._delegate_carga = EditorAlturaCompletaDelegate(self.ui.treeView_carga_ips)
        self.ui.treeView_carga_ips.setItemDelegate(self._delegate_carga)
        self.ui.treeView_carga_ips.setUniformRowHeights(False)

        # ---------- AUTOCOMPLETADO ----------
        self._init_autocompletado()

    def _init_autocompletado(self):
        self.autocomplete_campos = {
            self.ui.line_denominacion: "denominacion",
            self.ui.line_expediente: "expediente",
            self.ui.line_documento: "documento",
            self.ui.line_n_lote: "n_lote",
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

        self.lista_autocomplete.itemClicked.connect(
            lambda _: self._aceptar_autocomplete()
        )

        self._campo_autocomplete_actual = None

        for lineedit in self.autocomplete_campos:
            lineedit.textEdited.connect(
                lambda texto, le=lineedit: self._buscar_autocomplete(le, texto)
            )

        for line in (
            self.ui.line_denominacion,
            self.ui.line_expediente,
            self.ui.line_documento,
            self.ui.line_n_lote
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
        if not getattr(self, "base_actual", None):
            self.lista_autocomplete.hide()
            return

        lineedit = self._lineedit_pendiente
        texto = self._texto_pendiente

        if not lineedit or len(texto) < 1:
            return

        columna = self.autocomplete_campos[lineedit]

        try:
            with get_conn(os.path.join(obtener_ruta_bases(), f"{self.base_actual}.db")) as conn:
                cursor = conn.cursor()
                print("BASE:", self.base_actual)
                print("COLUMNA:", columna)
                print("TEXTO:", texto)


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
                    SELECT denominacion,
                                expediente, 
                               documento,
                               caratula,
                               estado, 
                               caja,
                               n_lote,                      
                               ingreso, 
                               egreso,
                               ultimo_movimiento                       
                           
                    FROM Datcorr_database
                    WHERE id_Datcorr_database = ?
                """, (id_registro,))

                fila = cursor.fetchone()

            if not fila:
                return

            self._actualizando = True

            datos = {
                "denominacion": fila[0],
                "expediente": fila[1],
                "documento": fila[2],
                "caratula": fila[3],
                "estado": fila[4],
                "caja": fila[5],
                "n_lote": fila[6],                
                "ingreso": fila[7],
                "egreso": fila[8],
                "ultimo_movimiento": fila[9],                
            }

            # 🔹 Asignación SELECTIVA
            if "denominacion" in campos_a_cargar:
                self.ui.line_denominacion.setText(datos["denominacion"] or "")

            if "expediente" in campos_a_cargar:
                self.ui.line_expediente.setText(datos["expediente"] or "")

            if "documento" in campos_a_cargar:
                self.ui.line_documento.setText(datos["documento"] or "")

            if "caratula" in campos_a_cargar:
                self.ui.line_caratula.setText(datos["caratula"] or "")

            if "estado" in campos_a_cargar:
                self.ui.line_estado.setText(datos["estado"] or "") 

            if "caja" in campos_a_cargar:
                self.ui.line_caja.setText(datos["caja"] or "")

            if "n_lote" in campos_a_cargar:
                self.ui.line_n_lote.setText(datos["n_lote"] or "")           

            if "ingreso" in campos_a_cargar:
                self.ui.line_ingreso.setText(datos["ingreso"] or "")

            if "egreso" in campos_a_cargar:
                self.ui.line_egreso.setText(datos["egreso"] or "")

            if "ultimo_movimiento" in campos_a_cargar:
                self.ui.line_ult_mov.setText(datos["ultimo_movimiento"] or "")            

        finally:
            self._actualizando = False
            self.lista_autocomplete.hide()

        self.ui.line_ult_mov.setFocus()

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
            self.ui.line_denominacion,
            self.ui.line_expediente,
            self.ui.line_documento,            
            self.ui.line_caratula,
            self.ui.line_estado,
            self.ui.line_caja,
            self.ui.line_n_lote,            
            self.ui.line_ingreso,
            self.ui.line_egreso,
            self.ui.line_ult_mov,            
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
            ("Denominación", self.ui.line_denominacion),
            ("Expediente", self.ui.line_expediente),
            ("Documento", self.ui.line_documento),
            ("Carátula", self.ui.line_caratula),
            ("Estado", self.ui.line_estado),
            ("Caja", self.ui.line_caja),
            ("N° Lote", self.ui.line_n_lote),            
            ("Ingreso", self.ui.line_ingreso),
            ("Egreso", self.ui.line_egreso),
            ("Últ. Movimiento", self.ui.line_ult_mov),            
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
                obtener_valor_campo(self, "denominacion", self.ui.line_denominacion),
                obtener_valor_campo(self, "expediente", self.ui.line_expediente),
                obtener_valor_campo(self, "documento", self.ui.line_documento),
                obtener_valor_campo(self, "caratula", self.ui.line_caratula),
                obtener_valor_campo(self, "estado", self.ui.line_estado),
                obtener_valor_campo(self, "caja", self.ui.line_caja),
                obtener_valor_campo(self, "n_lote", self.ui.line_n_lote),
                obtener_valor_campo(self, "ingreso", self.ui.line_ingreso),
                obtener_valor_campo(self, "egreso", self.ui.line_egreso),
                obtener_valor_campo(self, "ultimo_movimiento", self.ui.line_ult_mov),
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
            ("denominacion", self.ui.line_denominacion),
            ("expediente", self.ui.line_expediente),
            ("documento", self.ui.line_documento),
            ("caratula", self.ui.line_caratula),
            ("estado", self.ui.line_estado),
            ("caja", self.ui.line_caja),
            ("n_lote", self.ui.line_n_lote),
            ("ingreso", self.ui.line_ingreso),
            ("egreso", self.ui.line_egreso),
            ("ultimo_movimiento", self.ui.line_ult_mov),
        ]:
            if es_campo_habilitado(self, db_col) and debe_limpiar_campo(self, db_col):
                try:
                    widget.clear()
                except Exception:
                    pass

        self.ui.line_n_lote.setFocus()

    def eliminar_registro(self):
        index = self.ui.treeView_carga_ips.currentIndex()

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