# controller/visor_ocr.py
"""
Visor de resultados OCR basado en la plantilla ui/ventana_ocr.ui.

- Carga la .ui con QUiLoader (respeta la plantilla pedida).
- Expone treeView_resultados (datos a consultar) y frame_visor (imagen).
- Al seleccionar un resultado renderiza la página del PDF en frame_visor.
"""
import logging
import os
import sys
from collections import OrderedDict

from PySide6.QtCore import Qt, QFile, QSortFilterProxyModel, QRect, QThread, Signal
from PySide6.QtGui import (
    QColor,
    QPixmap,
    QStandardItem,
    QStandardItemModel,
)
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QScrollArea,
    QStyle,
    QStyledItemDelegate,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

logger = logging.getLogger(__name__)

COLOR_RESALTADO = QColor(255, 225, 77, 160)  # amarillo coincidencia

# Caché de páginas ya renderizadas: (ruta_abs, pagina) -> QPixmap.
# Evita re-renderizar al volver a un resultado ya visto.
_CACHE_PIXMAP = OrderedDict()
_CACHE_PIXMAP_MAX = 12


class _RenderPaginaWorker(QThread):
    """Renderiza la página fuera del hilo de la UI.

    Emite QImage (no QPixmap: solo el hilo GUI puede crear QPixmap).
    El resaltado corre en un 2º worker para no retrasar la imagen.
    """

    listo = Signal(int, str, int, object)

    def __init__(self, gen, ruta, pagina, parent=None):
        super().__init__(parent)
        self._gen = gen
        self._ruta = ruta
        self._pagina = pagina

    def run(self):
        img = None
        try:
            from controller.buscador_ocr import render_pagina_a_qimage
            img = render_pagina_a_qimage(self._ruta, self._pagina)
        except Exception as e:
            logger.warning(f"[OCR] worker render: {e}")
        try:
            self.listo.emit(self._gen, self._ruta, self._pagina, img)
        except Exception:
            pass


class _RectsWorker(QThread):
    """Ubica las coincidencias (puede implicar OCR) fuera del hilo UI."""

    listo = Signal(int, str, int, list)

    def __init__(self, gen, ruta, pagina, criterio, parent=None):
        super().__init__(parent)
        self._gen = gen
        self._ruta = ruta
        self._pagina = pagina
        self._criterio = criterio

    def run(self):
        rects = []
        try:
            from controller.buscador_ocr import obtener_rects_coincidencia
            rects, _ocr = obtener_rects_coincidencia(
                self._ruta, self._pagina, self._criterio)
        except Exception as e:
            logger.warning(f"[OCR] worker rects: {e}")
        try:
            self.listo.emit(self._gen, self._ruta, self._pagina, rects)
        except Exception:
            pass


class ResaltadoOCRDelegate(QStyledItemDelegate):
    """Resalta con color el criterio exacto encontrado en el tree."""

    def __init__(self, criterio="", parent=None):
        super().__init__(parent)
        self.criterio = (criterio or "").lower()

    def set_criterio(self, texto):
        self.criterio = (texto or "").lower()

    def paint(self, painter, option, index):
        painter.save()
        try:
            texto = index.data()
            texto_str = "" if texto is None else str(texto)
            texto_low = texto_str.lower()

            if option.state & QStyle.State_Selected:
                painter.fillRect(option.rect, option.palette.highlight())
                painter.setPen(option.palette.highlightedText().color())
            else:
                painter.fillRect(option.rect, option.palette.base())
                painter.setPen(option.palette.text().color())

            rect_txt = option.rect.adjusted(4, 0, -4, 0)
            painter.drawText(rect_txt, Qt.AlignVCenter | Qt.AlignLeft,
                             texto_str)

            if self.criterio:
                fm = option.fontMetrics
                for token in dict.fromkeys(self.criterio.split()):
                    if not token:
                        continue
                    inicio = 0
                    while True:
                        pos = texto_low.find(token, inicio)
                        if pos == -1:
                            break
                        x = rect_txt.x() + fm.horizontalAdvance(texto_str[:pos])
                        ancho = fm.horizontalAdvance(texto_str[pos:pos + len(token)])
                        painter.fillRect(
                            QRect(x, option.rect.y() + 2, ancho,
                                  option.rect.height() - 4),
                            COLOR_RESALTADO)
                        # Re-dibujar el tramo en color legible
                        painter.save()
                        painter.setPen(QColor(120, 20, 20))
                        painter.drawText(
                            QRect(x, rect_txt.y(), ancho, rect_txt.height()),
                            Qt.AlignVCenter | Qt.AlignLeft,
                            texto_str[pos:pos + len(token)])
                        painter.restore()
                        inicio = pos + len(token)
        finally:
            painter.restore()


def _ruta_ui_ocr() -> str:
    if getattr(sys, 'frozen', False):
        exe_dir = os.path.dirname(sys.executable)
        cand = os.path.join(exe_dir, "ui", "ventana_ocr.ui")
        if os.path.exists(cand):
            return cand
        meipass = getattr(sys, '_MEIPASS', None)
        if meipass:
            cand2 = os.path.join(meipass, "ui", "ventana_ocr.ui")
            if os.path.exists(cand2):
                return cand2
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "ui", "ventana_ocr.ui")


class VisorOCR(QWidget):
    """Widget pestaña que muestra resultados OCR con la plantilla ventana_ocr.ui."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.resultados = []   # lista de dicts {archivo, ruta, pagina, fragmento, uso_ocr}
        self.criterio = ""
        self._ui_window = None

        # Widgets de la plantilla (se resuelven en _cargar_plantilla)
        self.treeView_resultados = None
        self.frame_visor = None
        self.lineEdit = None          # "Buscar dentro del documento"
        self.lineEdit_2 = None        # "Buscar documento"
        self.pushButton_ocr = None
        self.pushButton_documento = None
        self.pushButton_limpiar = None
        self.label_informac_relac = None
        self.comboBox_tabla = None
        self.comboBox_campo = None
        self.comboBox_ano = None
        self.comboBox_area = None

        self.model = QStandardItemModel(self)
        self.proxy = QSortFilterProxyModel(self)
        self.delegate_ocr = ResaltadoOCRDelegate("", self)
        self._label_imagen = None
        # Render asíncrono: generación para descartar selecciones viejas
        # si el usuario hace clic rápido en varios resultados.
        self._visor_gen = 0
        self._visor_pendiente = None  # (ruta, pagina)
        self._workers_ocr = []
        # Estado del visor de imagen
        self._pixmap_base = None   # página renderizada sin resaltar
        self._rects_actuales = []  # rects normalizados del criterio
        self._zoom = 1.0
        self._ruta_actual = None
        self._pagina_actual = 1
        self._scroll_visor = None

        self._cargar_plantilla()
        self._preparar_visor()
        self._conectar_senales()

    # ------------------------------------------------------------------
    def _cargar_plantilla(self):
        ruta_ui = _ruta_ui_ocr()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        if not os.path.exists(ruta_ui):
            logger.error(f"[OCR] no existe plantilla: {ruta_ui}")
            self._construir_fallback(layout)
            return

        try:
            f = QFile(ruta_ui)
            f.open(QFile.ReadOnly)
            loader = QUiLoader()
            self._ui_window = loader.load(f, self)
            f.close()
            if self._ui_window is None:
                raise RuntimeError("QUiLoader devolvió None")
            central = None
            try:
                central = self._ui_window.centralWidget()
            except Exception:
                central = None
            if central is not None:
                layout.addWidget(central)
                # Reparentar para que viva dentro de este widget
                central.setParent(self)
            else:
                layout.addWidget(self._ui_window)
            contenedor = self
            # Resolver widgets por objectName
            self.treeView_resultados = contenedor.findChild(QTreeView, "treeView_resultados")
            self.frame_visor = contenedor.findChild(QFrame, "frame_visor")
            from PySide6.QtWidgets import QLineEdit, QPushButton, QLabel, QComboBox
            self.lineEdit = contenedor.findChild(QLineEdit, "lineEdit")
            self.lineEdit_2 = contenedor.findChild(QLineEdit, "lineEdit_2")
            self.pushButton_ocr = contenedor.findChild(QPushButton, "pushButton_ocr")
            self.pushButton_documento = contenedor.findChild(QPushButton, "pushButton_documento")
            self.pushButton_limpiar = contenedor.findChild(QPushButton, "pushButton_limpiar")
            self.label_informac_relac = contenedor.findChild(QLabel, "label_informac_relac")
            self.comboBox_tabla = contenedor.findChild(QComboBox, "comboBox_tabla")
            self.comboBox_campo = contenedor.findChild(QComboBox, "comboBox_campo")
            self.comboBox_ano = contenedor.findChild(QComboBox, "comboBox_ano")
            self.comboBox_area = contenedor.findChild(QComboBox, "comboBox_area")
        except Exception as e:
            logger.exception(f"[OCR] error cargando ventana_ocr.ui: {e}")
            # Limpiar layout parcial y fallback
            while layout.count():
                item = layout.takeAt(0)
                w = item.widget()
                if w:
                    w.setParent(None)
            self._construir_fallback(layout)

        if self.treeView_resultados is None or self.frame_visor is None:
            logger.warning("[OCR] plantilla sin treeView_resultados/frame_visor, usando fallback")
            while layout.count():
                item = layout.takeAt(0)
                w = item.widget()
                if w:
                    w.setParent(None)
            self._construir_fallback(layout)

    def _construir_fallback(self, layout):
        """Construye UI mínima con los mismos objectName si falla la .ui."""
        from PySide6.QtWidgets import QSplitter
        splitter = QSplitter(Qt.Horizontal)
        self.treeView_resultados = QTreeView()
        self.treeView_resultados.setObjectName("treeView_resultados")
        self.frame_visor = QFrame()
        self.frame_visor.setObjectName("frame_visor")
        self.frame_visor.setFrameShape(QFrame.StyledPanel)
        splitter.addWidget(self.treeView_resultados)
        splitter.addWidget(self.frame_visor)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter)
        self.label_informac_relac = QLabel("")
        layout.addWidget(self.label_informac_relac)

    # ------------------------------------------------------------------
    def _preparar_visor(self):
        # Modelo del tree
        self.model.setHorizontalHeaderLabels(["Archivo", "Pág.", "Fragmento"])
        self.proxy.setSourceModel(self.model)
        self.proxy.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self.proxy.setFilterKeyColumn(-1)
        if self.treeView_resultados is not None:
            self.treeView_resultados.setModel(self.proxy)
            self.treeView_resultados.setItemDelegate(self.delegate_ocr)
            self.treeView_resultados.setAlternatingRowColors(True)
            self.treeView_resultados.setSortingEnabled(True)
            self.treeView_resultados.setSelectionBehavior(QTreeView.SelectRows)
            self.treeView_resultados.setEditTriggers(QTreeView.NoEditTriggers)
            try:
                self.treeView_resultados.setRootIsDecorated(False)
            except Exception:
                pass

        # Visor de imagen dentro de frame_visor
        if self.frame_visor is not None:
            lay = self.frame_visor.layout()
            if lay is None:
                lay = QVBoxLayout(self.frame_visor)
                lay.setContentsMargins(2, 2, 2, 2)
            # Limpiar contenido previo de la plantilla (vacío normalmente)
            while lay.count():
                item = lay.takeAt(0)
                w = item.widget()
                if w:
                    w.setParent(None)
            scroll = QScrollArea()
            scroll.setWidgetResizable(False)
            scroll.setObjectName("scroll_visor_ocr")
            scroll.setAlignment(Qt.AlignCenter)
            self._label_imagen = QLabel("Seleccione un resultado para ver la página.")
            self._label_imagen.setAlignment(Qt.AlignCenter)
            self._label_imagen.setWordWrap(True)
            self._label_imagen.setToolTip(
                "Rueda del mouse: zoom | Doble clic: abrir PDF con la app del sistema")
            scroll.setWidget(self._label_imagen)
            lay.addWidget(scroll)
            self._scroll_visor = scroll
            # Zoom con rueda + doble clic para abrir fuera
            try:
                scroll.viewport().installEventFilter(self)
                self._label_imagen.installEventFilter(self)
            except Exception as e:
                logger.warning(f"[OCR] eventFilter visor: {e}")

    def _conectar_senales(self):
        try:
            if self.treeView_resultados is not None:
                sel = self.treeView_resultados.selectionModel()
                if sel is not None:
                    sel.currentChanged.connect(self._on_seleccion)
                # Reconectar si se resetea el modelo
                self.treeView_resultados.clicked.connect(self._on_click)
        except Exception as e:
            logger.warning(f"[OCR] conectar selección: {e}")
        try:
            if self.pushButton_limpiar is not None:
                self.pushButton_limpiar.clicked.connect(self.limpiar)
            if self.pushButton_ocr is not None:
                self.pushButton_ocr.clicked.connect(self._filtrar_por_texto_interno)
            if self.pushButton_documento is not None:
                self.pushButton_documento.clicked.connect(self._filtrar_por_documento)
            if self.lineEdit is not None:
                self.lineEdit.returnPressed.connect(self._filtrar_por_texto_interno)
            if self.lineEdit_2 is not None:
                self.lineEdit_2.returnPressed.connect(self._filtrar_por_documento)
        except Exception as e:
            logger.warning(f"[OCR] conectar botones: {e}")

    # ------------------------------------------------------------------
    def cargar_resultados(self, resultados, criterio=""):
        """Carga resultados en treeView_resultados como datos a consultar."""
        self.resultados = list(resultados or [])
        self.criterio = criterio or ""
        self.delegate_ocr.set_criterio(self.criterio)
        self.model.clear()
        self.model.setHorizontalHeaderLabels(["Archivo", "Pág.", "Fragmento"])
        for r in self.resultados:
            it_arch = QStandardItem(str(r.get("archivo", "")))
            it_arch.setEditable(False)
            it_pag = QStandardItem(str(r.get("pagina", "")))
            it_pag.setEditable(False)
            try:
                it_pag.setData(int(r.get("pagina", 0)), Qt.UserRole)
                it_pag.setTextAlignment(Qt.AlignCenter | Qt.AlignVCenter)
            except Exception:
                pass
            it_frag = QStandardItem(str(r.get("fragmento", "")))
            it_frag.setEditable(False)
            it_frag.setToolTip(str(r.get("fragmento", "")))
            # Guardar ruta+pagina en cada item para recuperar selección
            for it in (it_arch, it_pag, it_frag):
                it.setData(str(r.get("ruta", "")), Qt.UserRole + 1)
                it.setData(int(r.get("pagina", 1)), Qt.UserRole + 2)
            self.model.appendRow([it_arch, it_pag, it_frag])

        if self.treeView_resultados is not None:
            try:
                self.treeView_resultados.resizeColumnToContents(0)
                self.treeView_resultados.resizeColumnToContents(1)
            except Exception:
                pass
            # Reconectar selectionModel nuevo tras setModel (por si acaso)
            try:
                self.treeView_resultados.selectionModel().currentChanged.connect(
                    self._on_seleccion)
            except Exception:
                pass
            try:
                self.treeView_resultados.viewport().update()
            except Exception:
                pass

        # Info genérica primero: mostrar_pagina la detalla con el nº
        # de marcas resaltadas al auto-seleccionar el primer resultado.
        if not self.model.rowCount():
            self._info(f"Sin coincidencias para '{self.criterio}'.")

        if self.treeView_resultados is not None:
            # Auto-seleccionar primer resultado y mostrar imagen
            if self.model.rowCount() > 0:
                idx = self.proxy.index(0, 0)
                self.treeView_resultados.setCurrentIndex(idx)
                self._mostrar_desde_indice(idx)

    def _info(self, texto):
        try:
            if self.label_informac_relac is not None:
                self.label_informac_relac.setText(texto)
        except Exception:
            pass

    # ------------------------------------------------------------------
    def _indice_a_datos(self, proxy_index):
        if not proxy_index.isValid():
            return None
        try:
            src = self.proxy.mapToSource(proxy_index)
            fila = src.row()
            if fila < 0 or fila >= self.model.rowCount():
                return None
            it0 = self.model.item(fila, 0)
            if it0 is None:
                return None
            it2 = self.model.item(fila, 2)
            return {
                "ruta": it0.data(Qt.UserRole + 1),
                "pagina": it0.data(Qt.UserRole + 2),
                "archivo": it0.text(),
                "fragmento": it2.text() if it2 is not None else "",
            }
        except Exception as e:
            logger.warning(f"[OCR] índice: {e}")
            return None

    def _on_click(self, proxy_index):
        self._mostrar_desde_indice(proxy_index)

    def _on_seleccion(self, current, _previous):
        self._mostrar_desde_indice(current)

    def _mostrar_desde_indice(self, proxy_index):
        datos = self._indice_a_datos(proxy_index)
        if not datos:
            return
        ruta = datos.get("ruta")
        try:
            pagina = int(datos.get("pagina", 1))
        except Exception:
            pagina = 1
        if ruta and os.path.exists(ruta):
            self.mostrar_pagina(ruta, pagina)
        else:
            self._info(f"Archivo no encontrado: {ruta}")

    # ------------------------------------------------------------------
    def mostrar_pagina(self, ruta_pdf, pagina_1index):
        """Muestra la página en frame_visor sin congelar la UI.

        Dos fases para que el resaltado nunca retrase la imagen:
        - Fase 1: la imagen se muestra en cuanto termina el render
          (worker + caché de pixmaps).
        - Fase 2: las coincidencias se calculan en otro worker y al
          llegar se superponen y se centra la vista en la primera.
        """
        nombre = os.path.basename(ruta_pdf)
        if self._label_imagen is None:
            return
        self._visor_gen += 1
        gen = self._visor_gen
        ruta_pdf = str(ruta_pdf)
        pagina_1index = int(pagina_1index)
        self._visor_pendiente = (ruta_pdf, pagina_1index)
        self._ruta_actual = ruta_pdf
        self._pagina_actual = pagina_1index
        self._rects_actuales = []
        self._zoom = 1.0

        # 1. Caché de pixmap: imagen inmediata, resaltado después.
        try:
            clave = (os.path.abspath(ruta_pdf), pagina_1index)
            pm_cache = _CACHE_PIXMAP.get(clave)
        except Exception:
            clave, pm_cache = None, None
        if pm_cache is not None and not pm_cache.isNull():
            self._mostrar_base(gen, ruta_pdf, pagina_1index, pm_cache)
            self._lanzar_rects(gen, ruta_pdf, pagina_1index)
            return

        # 2. Render en 2º plano.
        self._pixmap_base = None
        self._label_imagen.setText("Renderizando página…")
        self._info(f"{nombre} — página {pagina_1index} — '{self.criterio}'")
        QApplication.processEvents()
        worker = _RenderPaginaWorker(gen, ruta_pdf, pagina_1index, self)
        worker.listo.connect(self._on_render_listo)
        worker.finished.connect(lambda: self._olvidar_worker(worker))
        self._workers_ocr.append(worker)
        worker.start()

    def _olvidar_worker(self, worker):
        try:
            if worker in self._workers_ocr:
                self._workers_ocr.remove(worker)
            worker.deleteLater()
        except Exception:
            pass

    def _on_render_listo(self, gen, ruta, pagina, qimage):
        """Slot (hilo GUI): imagen lista -> mostrar ya, resaltar después."""
        if gen != self._visor_gen:
            return  # selección más nueva en curso: descartar
        if self._visor_pendiente != (ruta, pagina):
            return
        nombre = os.path.basename(ruta)
        if qimage is None:
            if self._label_imagen is not None:
                self._label_imagen.setText(
                    f"No se pudo renderizar {nombre} pág {pagina}.\n"
                    f"Ruta: {ruta}")
            return
        try:
            pm = QPixmap.fromImage(qimage)
            if pm.width() > 900:
                pm = pm.scaledToWidth(900)
            try:
                _CACHE_PIXMAP[(os.path.abspath(ruta), int(pagina))] = pm
                while len(_CACHE_PIXMAP) > _CACHE_PIXMAP_MAX:
                    _CACHE_PIXMAP.popitem(last=False)
            except Exception:
                pass
            if gen != self._visor_gen:
                return
            self._mostrar_base(gen, ruta, pagina, pm)
            self._lanzar_rects(gen, ruta, pagina)
        except Exception as e:
            logger.warning(f"[OCR] mostrar render: {e}")

    def _mostrar_base(self, gen, ruta, pagina, base_pm):
        """Pone la imagen en pantalla (sin esperar al resaltado)."""
        if gen != self._visor_gen:
            return
        try:
            self._pixmap_base = base_pm
            self._zoom = 1.0
            self._refrescar_display()
            nombre = os.path.basename(ruta)
            self._info(f"{nombre} — página {pagina} — '{self.criterio}'")
        except Exception as e:
            logger.warning(f"[OCR] mostrar base: {e}")

    def _lanzar_rects(self, gen, ruta, pagina):
        """Calcula coincidencias en 2º plano (puede implicar OCR)."""
        if not self.criterio:
            return
        worker = _RectsWorker(gen, ruta, pagina, self.criterio, self)
        worker.listo.connect(self._on_rects_listo)
        worker.finished.connect(lambda: self._olvidar_worker(worker))
        self._workers_ocr.append(worker)
        worker.start()

    def _on_rects_listo(self, gen, ruta, pagina, rects):
        """Slot (hilo GUI): superpone marcas y centra en la primera."""
        if gen != self._visor_gen:
            return
        if self._visor_pendiente != (ruta, pagina):
            return
        if self._pixmap_base is None:
            return
        try:
            self._rects_actuales = list(rects or [])
            self._refrescar_display()
            n = len(self._rects_actuales)
            nombre = os.path.basename(ruta)
            self._info(f"{nombre} — página {pagina} — '{self.criterio}'"
                       + (f" ({n} coincidencia(s) resaltadas)" if n else ""))
            if self._rects_actuales:
                self._centrar_en_rect(self._rects_actuales[0])
        except Exception as e:
            logger.warning(f"[OCR] mostrar rects: {e}")

    # ------------------------------------------------------------------
    # Imagen: zoom + centrado + apertura externa
    # ------------------------------------------------------------------
    def _refrescar_display(self):
        """Compone base + zoom + marcas y la pone en el label."""
        if self._label_imagen is None or self._pixmap_base is None:
            return
        pm = self._pixmap_base
        if abs(self._zoom - 1.0) > 0.01:
            w = max(1, int(pm.width() * self._zoom))
            pm = pm.scaledToWidth(w)
        if self._rects_actuales:
            from controller.buscador_ocr import aplicar_resaltado_a_pixmap
            pm = pm.copy()
            aplicar_resaltado_a_pixmap(pm, self._rects_actuales)
        self._label_imagen.setPixmap(pm)
        try:
            self._label_imagen.resize(pm.size())
        except Exception:
            pass

    def _centrar_en_rect(self, rect_norm):
        """Desplaza el scroll para centrar la primera coincidencia."""
        try:
            if self._scroll_visor is None or self._label_imagen is None:
                return
            pm = self._label_imagen.pixmap()
            if pm is None or pm.isNull():
                return
            cx = int((rect_norm[0] + rect_norm[2]) / 2 * pm.width())
            cy = int((rect_norm[1] + rect_norm[3]) / 2 * pm.height())
            vp = self._scroll_visor.viewport()
            self._scroll_visor.ensureVisible(cx, cy, vp.width() // 2,
                                             vp.height() // 2)
        except Exception as e:
            logger.warning(f"[OCR] centrar: {e}")

    def _aplicar_zoom(self, factor, cursor_pos=None):
        """Zoom multiplicativo anclado al cursor (o al centro)."""
        if self._pixmap_base is None:
            return
        nuevo = max(0.2, min(5.0, self._zoom * factor))
        if abs(nuevo - self._zoom) < 0.01:
            return
        try:
            scroll = self._scroll_visor
            if cursor_pos is not None and scroll is not None:
                pm_viejo = self._label_imagen.pixmap()
                if pm_viejo is not None and not pm_viejo.isNull():
                    h, v = scroll.horizontalScrollBar(), scroll.verticalScrollBar()
                    fx = (h.value() + cursor_pos.x()) / max(1, pm_viejo.width())
                    fy = (v.value() + cursor_pos.y()) / max(1, pm_viejo.height())
                else:
                    fx = fy = None
            else:
                fx = fy = None
            self._zoom = nuevo
            self._refrescar_display()
            if fx is not None:
                pm_nuevo = self._label_imagen.pixmap()
                h.setValue(int(fx * pm_nuevo.width() - cursor_pos.x()))
                v.setValue(int(fy * pm_nuevo.height() - cursor_pos.y()))
        except Exception as e:
            logger.warning(f"[OCR] zoom: {e}")

    def _abrir_pdf_externo(self):
        """Abre el PDF actual con la app predeterminada del sistema."""
        try:
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            if self._ruta_actual and os.path.exists(self._ruta_actual):
                QDesktopServices.openUrl(QUrl.fromLocalFile(self._ruta_actual))
            else:
                QMessageBox.information(self, "Abrir PDF",
                                        "No hay documento para abrir.")
        except Exception as e:
            QMessageBox.warning(self, "Abrir PDF", f"No se pudo abrir:\n{e}")

    def eventFilter(self, watched, event):
        try:
            from PySide6.QtCore import QEvent
            if self._scroll_visor is not None and watched is self._scroll_visor.viewport():
                if event.type() == QEvent.Type.Wheel and self._pixmap_base is not None:
                    delta = event.angleDelta().y()
                    if delta:
                        self._aplicar_zoom(1.15 if delta > 0 else 1 / 1.15,
                                           event.position().toPoint())
                        return True
            if self._label_imagen is not None and watched is self._label_imagen:
                if event.type() == QEvent.Type.Wheel and self._pixmap_base is not None:
                    delta = event.angleDelta().y()
                    if delta:
                        try:
                            pos = self._scroll_visor.viewport().mapFromGlobal(
                                event.globalPosition().toPoint())
                        except Exception:
                            pos = None
                        self._aplicar_zoom(1.15 if delta > 0 else 1 / 1.15, pos)
                        return True
                if event.type() == QEvent.Type.MouseButtonDblClick:
                    self._abrir_pdf_externo()
                    return True
        except Exception:
            pass
        return super().eventFilter(watched, event)

    # ------------------------------------------------------------------
    def _filtrar_por_texto_interno(self):
        """Filtra treeView por el texto de lineEdit (buscar dentro del doc)."""
        if self.lineEdit is None:
            return
        txt = self.lineEdit.text().strip()
        # Filtrar columna fragmento (2) o todas
        self.proxy.setFilterKeyColumn(-1)
        self.proxy.setFilterFixedString(txt)
        n = self.proxy.rowCount()
        self._info(f"Filtro '{txt}': {n} fila(s) visible(s).")

    def _filtrar_por_documento(self):
        """Filtra/busca por nombre de documento (lineEdit_2)."""
        if self.lineEdit_2 is None:
            return
        txt = self.lineEdit_2.text().strip()
        self.proxy.setFilterKeyColumn(0)
        self.proxy.setFilterFixedString(txt)
        n = self.proxy.rowCount()
        if n == 0 and txt:
            # Sin coincidencias en cargados: sugerir nueva búsqueda global
            self.proxy.setFilterKeyColumn(-1)
            self.proxy.setFilterFixedString("")
            QMessageBox.information(
                self, "Buscar documento",
                f"No hay coincidencias para '{txt}' entre los resultados cargados.\n"
                f"Use el campo OCR de la ventana principal para una nueva búsqueda global.")
            return
        self._info(f"Documento '{txt}': {n} fila(s).")

    def limpiar(self):
        try:
            if self.lineEdit is not None:
                self.lineEdit.clear()
            if self.lineEdit_2 is not None:
                self.lineEdit_2.clear()
        except Exception:
            pass
        self.proxy.setFilterFixedString("")
        self._pixmap_base = None
        self._rects_actuales = []
        self._zoom = 1.0
        self._ruta_actual = None
        self._visor_pendiente = None
        if self._label_imagen is not None:
            self._label_imagen.setPixmap(None)
            self._label_imagen.setText("Búsqueda limpiada.")
        self._info("")
