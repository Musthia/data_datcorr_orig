# controller/visor_email.py
"""
Visor de correo basado en la plantilla ui/lectura_email.ui.

Lee recursos/email_datcorr.galpon.mbox con la estrategia de
lector_mbox.LectorMbox (indexado por offsets + lectura perezosa),
apta para archivos de varios GB sin cargarlos en RAM.

- treeView_origen: etiquetas (X-Gmail-Labels) para filtrar.
- treeView_listado_email: lista de correos (fecha/de/asunto).
- treeView_lectura: cabeceras + cuerpo + adjuntos del seleccionado.
- lineEdit_3 + pushButton: búsqueda; pushButton_2: guardar adjunto.
"""
import html as _html
import logging
import os
import re
import sys
import unicodedata

from PySide6.QtCore import Qt, QFile, QSortFilterProxyModel, QThread, Signal
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QScrollArea,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from lector_mbox import LectorMbox

logger = logging.getLogger(__name__)

NOMBRE_MBOX = "email_datcorr.galpon.mbox"
LOTE_RESUMENES = 200
MAX_LINEAS_CUERPO = 400
TAM_MINIATURA = 96


class _DialogoImagen(QDialog):
    """Vista ampliada de una imagen del correo (zoom + guardar)."""

    def __init__(self, imagen: dict, parent=None):
        super().__init__(parent)
        self.imagen = imagen
        self._zoom = 1.0
        self._movie = None
        nombre = imagen.get("nombre", "imagen")
        self.setWindowTitle(f"Imagen — {nombre}")
        self.resize(800, 600)

        lay = QVBoxLayout(self)
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(False)
        self.scroll.setAlignment(Qt.AlignCenter)
        self.lbl = QLabel(self)
        self.lbl.setAlignment(Qt.AlignCenter)
        self.scroll.setWidget(self.lbl)
        lay.addWidget(self.scroll, 1)

        fila = QHBoxLayout()
        self.lbl_zoom = QLabel("100%")
        btn_menos = QPushButton("−", self)
        btn_mas = QPushButton("+", self)
        btn_guardar = QPushButton("Guardar imagen…", self)
        btn_cerrar = QPushButton("Cerrar", self)
        btn_menos.clicked.connect(lambda: self._zoom_por(1 / 1.25))
        btn_mas.clicked.connect(lambda: self._zoom_por(1.25))
        btn_guardar.clicked.connect(self._guardar)
        btn_cerrar.clicked.connect(self.accept)
        for b in (btn_menos, btn_mas):
            b.setMaximumWidth(40)
        fila.addWidget(self.lbl_zoom)
        fila.addWidget(btn_menos)
        fila.addWidget(btn_mas)
        fila.addStretch(1)
        fila.addWidget(btn_guardar)
        fila.addWidget(btn_cerrar)
        lay.addLayout(fila)

        datos = imagen.get("datos", b"")
        if (imagen.get("tipo") or "").lower() == "image/gif":
            from PySide6.QtGui import QMovie
            from PySide6.QtCore import QBuffer, QByteArray
            self._buf = QBuffer()
            self._buf.setData(QByteArray(datos))
            self._buf.open(QBuffer.ReadOnly)
            self._movie = QMovie(self._buf, b"gif", self)
            self.lbl.setMovie(self._movie)
            self._movie.start()
            self._pixmap_base = None
        else:
            from PySide6.QtGui import QPixmap
            pm = QPixmap()
            pm.loadFromData(datos)
            self._pixmap_base = pm if not pm.isNull() else None
            self._refrescar()
        try:
            self.scroll.viewport().installEventFilter(self)
        except Exception:
            pass
        self.lbl.setToolTip(
            "Rueda: zoom | Doble clic: cerrar | Guardar imagen… la descarga")

    def _refrescar(self):
        if not getattr(self, "_pixmap_base", None):
            return
        pm = self._pixmap_base
        if abs(self._zoom - 1.0) > 0.01:
            pm = pm.scaledToWidth(max(1, int(pm.width() * self._zoom)))
        self.lbl.setPixmap(pm)
        try:
            self.lbl.resize(pm.size())
        except Exception:
            pass
        self.lbl_zoom.setText(f"{int(self._zoom * 100)}%")

    def _zoom_por(self, factor):
        self._zoom = max(0.2, min(8.0, self._zoom * factor))
        self._refrescar()

    def _guardar(self):
        ruta, _f = QFileDialog.getSaveFileName(
            self, "Guardar imagen",
            str(self.imagen.get("nombre") or "imagen"))
        if not ruta:
            return
        try:
            with open(ruta, "wb") as fh:
                fh.write(self.imagen.get("datos", b""))
            QMessageBox.information(self, "Guardar imagen",
                                    f"Guardada:\n{ruta}")
        except Exception as e:
            QMessageBox.warning(self, "Guardar imagen",
                                f"No se pudo guardar:\n{e}")

    def eventFilter(self, watched, event):
        try:
            from PySide6.QtCore import QEvent
            if watched is self.scroll.viewport():
                if event.type() == QEvent.Type.Wheel:
                    delta = event.angleDelta().y()
                    if delta:
                        self._zoom_por(1.25 if delta > 0 else 1 / 1.25)
                        return True
                if event.type() == QEvent.Type.MouseButtonDblClick:
                    self.accept()
                    return True
        except Exception:
            pass
        return super().eventFilter(watched, event)


def _norm(texto: str) -> str:
    """Minúsculas sin tildes para comparar (búsqueda insensible)."""
    try:
        t = unicodedata.normalize("NFKD", str(texto or ""))
        return "".join(c for c in t if not unicodedata.combining(c)).lower()
    except Exception:
        return str(texto or "").lower()


def ruta_mbox_galpon() -> str:
    """Ruta de recursos/email_datcorr.galpon.mbox (dev o junto al exe).

    El .mbox pesa varios GB: NO se empaqueta en el exe, se lee desde
    disco en el lugar indicado.
    """
    if getattr(sys, 'frozen', False):
        exe_dir = os.path.dirname(sys.executable)
        cand = os.path.join(exe_dir, "recursos", NOMBRE_MBOX)
        if os.path.exists(cand):
            return cand
        meipass = getattr(sys, '_MEIPASS', None)
        if meipass:
            cand2 = os.path.join(meipass, "recursos", NOMBRE_MBOX)
            if os.path.exists(cand2):
                return cand2
        return cand
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "recursos", NOMBRE_MBOX)


def _ruta_ui_lectura() -> str:
    if getattr(sys, 'frozen', False):
        exe_dir = os.path.dirname(sys.executable)
        cand = os.path.join(exe_dir, "ui", "lectura_email.ui")
        if os.path.exists(cand):
            return cand
        meipass = getattr(sys, '_MEIPASS', None)
        if meipass:
            cand2 = os.path.join(meipass, "ui", "lectura_email.ui")
            if os.path.exists(cand2):
                return cand2
        return cand
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "ui", "lectura_email.ui")


class _FiltroEmailProxy(QSortFilterProxyModel):
    """Filtra por texto libre, etiqueta/carpeta y set de IDs."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.texto = ""
        self.etiqueta = ""
        self.carpeta = ""  # modo particionado: prefijo 'YYYY/MM' o 'sin_fecha'
        self.solo_ids = None  # set[int] | None (resultado búsqueda)

    def filterAcceptsRow(self, source_row, source_parent):
        try:
            m = self.sourceModel()
            item0 = m.item(source_row, 0)
            if self.solo_ids is not None:
                if item0 is None or item0.data(Qt.UserRole) not in self.solo_ids:
                    return False
            if self.etiqueta:
                item = m.item(source_row, 4)
                eti = item.text() if item is not None else ""
                etiquetas = [e.strip() for e in eti.split(",") if e.strip()]
                if self.etiqueta not in etiquetas:
                    return False
            if self.carpeta:
                item = m.item(source_row, 5)
                carp = item.text() if item is not None else ""
                if not carp.startswith(self.carpeta):
                    return False
            if self.texto:
                t = self.texto.lower()
                for c in range(m.columnCount()):
                    it = m.item(source_row, c)
                    if it is not None and t in it.text().lower():
                        break
                else:
                    return False
            return True
        except Exception:
            return True


class _CargaEmailWorker(QThread):
    """Indexa el mbox y emite resúmenes por lotes (no congela la UI)."""

    progreso = Signal(str, int, int)  # fase, actual, total
    lote = Signal(list)               # list[ResumenCorreo]
    terminado = Signal(bool, str)     # ok, mensaje

    def __init__(self, lector: LectorMbox, parent=None):
        super().__init__(parent)
        self.lector = lector
        self._cancel = False

    def cancelar(self):
        self._cancel = True

    def run(self):
        try:
            # NOTA: el progreso va en MB, no en bytes: el mbox supera
            # los 2 GB y el int de 32 bits de Qt desborda (OverflowError).
            _MB = 1024 * 1024
            self.lector.indexar(
                callback_progreso=lambda l, t: self.progreso.emit(
                    "Indexando mbox (MB)", int(l // _MB),
                    max(1, int(t // _MB))),
                cancelar=lambda: self._cancel)
            if self._cancel:
                self.terminado.emit(False, "Carga cancelada.")
                return
            n = len(self.lector)
            buf = []
            for i in range(n):
                if self._cancel:
                    break
                try:
                    buf.append(self.lector.resumen(i))
                except Exception as e:
                    logger.warning(f"[EMAIL] resumen {i}: {e}")
                    continue
                if len(buf) >= LOTE_RESUMENES or i == n - 1:
                    try:
                        self.lote.emit(list(buf))
                    except Exception:
                        pass
                    buf = []
                    try:
                        self.progreso.emit("Leyendo cabeceras", i + 1, n)
                    except Exception:
                        pass
            if self._cancel:
                self.terminado.emit(False, "Carga cancelada.")
            else:
                self.terminado.emit(True, f"{n} correos indexados.")
        except Exception as e:
            logger.exception("[EMAIL] worker")
            try:
                self.terminado.emit(False, str(e))
            except Exception:
                pass


class _BusquedaProfundaWorker(QThread):
    """Busca el texto también DENTRO del cuerpo de cada correo.

    Revisa cabeceras (cacheadas, rápido) y solo parsea el mensaje
    completo si la cabecera no coincidió. Emite coincidencias por
    lotes para mostrar progreso; cancelable.
    """

    progreso = Signal(int, int)  # actual, total
    lote = Signal(list)          # list[int] índices coincidentes
    terminado = Signal(bool, str)

    def __init__(self, lector: LectorMbox, resumenes, query: str,
                 parent=None, omitir=None):
        super().__init__(parent)
        self.lector = lector
        self.resumenes = list(resumenes)
        self.query = _norm(query)
        self.omitir = set(omitir or [])
        self._cancel = False

    def cancelar(self):
        self._cancel = True

    def run(self):
        total = 0
        try:
            n = len(self.resumenes)
            buf = []
            for k, r in enumerate(self.resumenes):
                if self._cancel:
                    break
                if r.index in self.omitir:
                    # Ya hallado en cabeceras: solo faltaría el cuerpo,
                    # que no aporta nada nuevo al resultado.
                    if k % 10 == 0 or k == n - 1:
                        try:
                            self.progreso.emit(k + 1, n)
                        except Exception:
                            pass
                    continue
                hit = self.query in _norm(r.asunto) \
                    or self.query in _norm(r.de) \
                    or self.query in _norm(r.para)
                if not hit:
                    try:
                        msg = self.lector.mensaje(r.index)
                        plano, html_texto, _av = LectorMbox.cuerpo(msg)
                        texto = plano or ""
                        if not texto and html_texto:
                            texto = re.sub(r"<[^>]+>", " ", html_texto)
                        if self.query in _norm(texto):
                            hit = True
                        else:
                            for adj in LectorMbox.adjuntos(msg):
                                if self.query in _norm(adj.get("nombre", "")):
                                    hit = True
                                    break
                    except Exception as e:
                        logger.warning(f"[EMAIL] profunda {r.index}: {e}")
                if hit:
                    buf.append(r.index)
                    total += 1
                    if len(buf) >= 100:
                        try:
                            self.lote.emit(list(buf))
                        except Exception:
                            pass
                        buf = []
                if k % 10 == 0 or k == n - 1:
                    try:
                        self.progreso.emit(k + 1, n)
                    except Exception:
                        pass
            if buf and not self._cancel:
                try:
                    self.lote.emit(list(buf))
                except Exception:
                    pass
            if self._cancel:
                self.terminado.emit(False, "Búsqueda cancelada.")
            else:
                self.terminado.emit(True, f"{total} coincidencia(s).")
        except Exception as e:
            logger.exception("[EMAIL] profunda worker")
            try:
                self.terminado.emit(False, str(e))
            except Exception:
                pass


class _CompactWorker(QThread):
    """Reescribe el mbox sin los mensajes excluidos (con backup)."""

    progreso = Signal(int, int)  # bytes, total
    terminado = Signal(bool, str, dict)

    def __init__(self, ruta: str, excluir, parent=None):
        super().__init__(parent)
        self.ruta = ruta
        self.excluir = set(excluir)
        self._cancel = False

    def cancelar(self):
        self._cancel = True

    def run(self):
        try:
            from lector_mbox import CanceladoError, compactar_mbox
            # Progreso en MB (bytes desbordan el int de 32 bits de Qt).
            _MB = 1024 * 1024
            info = compactar_mbox(
                self.ruta, self.excluir,
                callback_progreso=lambda a, t: self.progreso.emit(
                    int(a // _MB), max(1, int(t // _MB))),
                cancelar=lambda: self._cancel)
            self.terminado.emit(True, f"{info['eliminados']} eliminado(s).",
                                info)
        except CanceladoError:
            try:
                self.terminado.emit(False, "Eliminación cancelada.", {})
            except Exception:
                pass
        except Exception as e:
            logger.exception("[EMAIL] compact worker")
            try:
                self.terminado.emit(False, str(e), {})
            except Exception:
                pass


class _IndiceWorker(QThread):
    """Construye indice.db desde manifest.jsonl sin congelar la UI."""

    progreso = Signal(int, int)
    terminado = Signal(bool, str, dict)

    def __init__(self, manifest: str, db: str, parent=None):
        super().__init__(parent)
        self.manifest = manifest
        self.db = db
        self._cancel = False

    def cancelar(self):
        self._cancel = True

    def run(self):
        try:
            from indice_email import construir_indice, CanceladoError
            info = construir_indice(
                self.manifest, self.db,
                callback_progreso=lambda a, t: self.progreso.emit(a, t),
                cancelar=lambda: self._cancel)
            self.terminado.emit(True, f"{info['mensajes']:,} indexados.",
                                info)
        except CanceladoError:
            try:
                self.terminado.emit(False, "Índice cancelado.", {})
            except Exception:
                pass
        except Exception as e:
            logger.exception("[EMAIL] indice worker")
            try:
                self.terminado.emit(False, str(e), {})
            except Exception:
                pass


class _ParticionWorker(QThread):
    """Particiona un mbox en 2º plano (progreso en MB: bytes desbordan)."""

    progreso = Signal(int, int, str)  # mb_leidos, mb_total, detalle
    terminado = Signal(bool, str, dict)

    def __init__(self, mbox: str, salida: str, max_mb: int = 500,
                 parent=None):
        super().__init__(parent)
        self.mbox = mbox
        self.salida = salida
        self.max_mb = max_mb
        self._cancel = False

    def cancelar(self):
        self._cancel = True

    def run(self):
        try:
            from particionador_mbox import CanceladoError, particionar_mbox
            _MB = 1024 * 1024

            def _prog(n_msg, n_tot, b_leidos, b_tot, _parte):
                try:
                    self.progreso.emit(int(b_leidos // _MB),
                                       max(1, int(b_tot // _MB)),
                                       f"{n_msg:,}/{n_tot:,} msgs")
                except Exception:
                    pass

            info = particionar_mbox(
                self.mbox, self.salida, max_mb=self.max_mb,
                callback_progreso=_prog,
                cancelar=lambda: self._cancel)
            self.terminado.emit(True, f"{info['mensajes_escritos']:,} "
                                      f"particionados.", info)
        except CanceladoError:
            try:
                self.terminado.emit(False, "Particionado cancelado.", {})
            except Exception:
                pass
        except Exception as e:
            logger.exception("[EMAIL] particion worker")
            try:
                self.terminado.emit(False, str(e), {})
            except Exception:
                pass


class VisorEmail(QWidget):
    """Pestaña de lectura del mbox con la plantilla lectura_email.ui."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lector = None
        self._ruta = None
        self._resumenes = []
        self._etiquetas = {}  # etiqueta -> cantidad
        self._adjuntos_actuales = []  # parts del mensaje seleccionado
        self._worker = None
        self._dlg_progreso = None
        self._ui_window = None
        self._worker_busqueda = None
        self._worker_compact = None
        self._worker_indice = None
        self._coincidencias_profunda = None  # set[int] | None
        self._query_profunda = ""
        # Modo particionado (paso 3): lectura desde indice.db + partes.
        self._modo = "mbox"
        self._base_part = None
        self._db_part = None
        self._lectores_part = {}
        self._id_a_fila = {}  # modo part: manifest id -> fila del modelo

        self.treeView_origen = None
        self.treeView_listado_email = None
        self.treeView_lectura = None
        self.lineEdit_3 = None
        self.pushButton = None
        self.pushButton_2 = None
        self.label = None
        self.label_2 = None

        self.model_origen = QStandardItemModel(self)
        self.model_lista = QStandardItemModel(self)
        self.proxy = _FiltroEmailProxy(self)
        self.model_lectura = QStandardItemModel(self)

        self._cargar_plantilla()
        self._preparar()
        self._conectar()

    # ------------------------------------------------------------------
    def _cargar_plantilla(self):
        from PySide6.QtWidgets import QLineEdit, QPushButton, QLabel
        from PySide6.QtGui import QAction

        ruta_ui = _ruta_ui_lectura()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._layout_raiz = layout
        if not os.path.exists(ruta_ui):
            raise RuntimeError(f"No existe la plantilla:\n{ruta_ui}")

        f = QFile(ruta_ui)
        f.open(QFile.ReadOnly)
        loader = QUiLoader()
        self._ui_window = loader.load(f, self)
        f.close()
        if self._ui_window is None:
            raise RuntimeError("QUiLoader devolvió None (lectura_email.ui)")
        central = None
        try:
            central = self._ui_window.centralWidget()
        except Exception:
            central = None
        if central is not None:
            layout.addWidget(central)
            central.setParent(self)
        else:
            layout.addWidget(self._ui_window)

        self.treeView_origen = self.findChild(QTreeView, "treeView_origen")
        self.treeView_listado_email = self.findChild(
            QTreeView, "treeView_listado_email")
        self.treeView_lectura = self.findChild(QTreeView, "treeView_lectura")
        self.lineEdit_3 = self.findChild(QLineEdit, "lineEdit_3")
        self.pushButton = self.findChild(QPushButton, "pushButton")
        self.pushButton_2 = self.findChild(QPushButton, "pushButton_2")
        self.btn_eliminar = None
        self.btn_spam = None
        self.btn_particionado = None
        self.chk_cuerpo = None
        self.barra_sets = None
        self.combo_sets = None
        self.btn_agregar_mbox = None
        self.btn_borrar_original = None
        self._worker_particion = None
        self._pendiente_registro = None
        # Tira de imágenes del correo seleccionado
        self._imagenes_actuales = []
        self.contenedor_imagenes = None
        self.lbl_imagenes = None
        self.lista_imagenes = None
        self.label = self.findChild(QLabel, "label")
        self.label_2 = self.findChild(QLabel, "label_2")
        # Barra superior de sets (fuera de la plantilla): no releer el
        # mbox si ya hay particionado+índice; alta de nuevos; borrado.
        try:
            from PySide6.QtWidgets import QComboBox
            self.barra_sets = QWidget(self)
            hb = QHBoxLayout(self.barra_sets)
            hb.setContentsMargins(0, 0, 0, 4)
            self.combo_sets = QComboBox(self.barra_sets)
            self.combo_sets.setToolTip(
                "Origen de lectura: particionado+índice (rápido, sin "
                "releer el mbox) o mbox único")
            self.combo_sets.currentIndexChanged.connect(self._on_set_actual)
            hb.addWidget(self.combo_sets, 1)
            self.btn_agregar_mbox = QPushButton("＋ mbox…", self.barra_sets)
            self.btn_agregar_mbox.setToolTip(
                "Agregar un nuevo .mbox (leerlo o particionarlo+indexarlo)")
            self.btn_agregar_mbox.clicked.connect(self._agregar_mbox)
            hb.addWidget(self.btn_agregar_mbox)
            self.btn_borrar_original = QPushButton("Eliminar original…",
                                                   self.barra_sets)
            self.btn_borrar_original.setToolTip(
                "Elimina el .mbox original SOLO si su particionado+índice "
                "está verificado completo (libera espacio).")
            self.btn_borrar_original.clicked.connect(self._eliminar_original)
            hb.addWidget(self.btn_borrar_original)
            layout.insertWidget(0, self.barra_sets)
        except Exception as e:
            logger.warning(f"[EMAIL] barra sets: {e}")
            self.barra_sets = None
            self.combo_sets = None
            self.btn_agregar_mbox = None
            self.btn_borrar_original = None
        if self.treeView_origen is None or self.treeView_listado_email is None \
                or self.treeView_lectura is None:
            raise RuntimeError("La plantilla no trae los treeView esperados.")

        # Textos de la plantilla
        try:
            if self.pushButton is not None:
                self.pushButton.setText("Buscar")
                self.pushButton.setToolTip(
                    "Busca en remitente/asunto al instante y después "
                    "dentro del cuerpo (progresivo, cancelable)")
            if self.pushButton_2 is not None:
                self.pushButton_2.setText("Guardar adjunto")
                self.pushButton_2.setToolTip(
                    "Guarda el adjunto seleccionado del mensaje")
            if self.label_2 is not None:
                self.label_2.setText("Buscar:")
            if self.lineEdit_3 is not None:
                self.lineEdit_3.setPlaceholderText(
                    "Remitente, asunto o texto del mensaje… (Enter)")
                self.lineEdit_3.setToolTip(
                    "Un solo sistema: Enter o Buscar rastrea cabeceras "
                    "al instante y luego el cuerpo. Se limita a la "
                    "carpeta seleccionada en el árbol (Todos = todo).")
        except Exception:
            pass

        # Menú Archivo de la plantilla
        try:
            act_abrir = self._ui_window.findChild(QAction, "actionAbrir")
            act_salir = self._ui_window.findChild(QAction, "actionSalir")
            if act_abrir is not None:
                act_abrir.setText("Recargar")
                act_abrir.triggered.connect(
                    lambda: self.cargar_mbox(forzar=True))
            if act_salir is not None:
                act_salir.triggered.connect(self.limpiar_lectura)
        except Exception as e:
            logger.warning(f"[EMAIL] menú plantilla: {e}")

        # Tira de imágenes (debajo del frame; la .ui no la trae)
        try:
            from PySide6.QtWidgets import QGridLayout, QListView
            grid3 = self.findChild(QGridLayout, "gridLayout_3")
            if grid3 is not None:
                self.contenedor_imagenes = QWidget(self)
                fila_img = QHBoxLayout(self.contenedor_imagenes)
                fila_img.setContentsMargins(0, 2, 0, 2)
                self.lbl_imagenes = QLabel("Imágenes:", self.contenedor_imagenes)
                fila_img.addWidget(self.lbl_imagenes)
                self.lista_imagenes = QListWidget(self.contenedor_imagenes)
                self.lista_imagenes.setViewMode(QListWidget.IconMode)
                self.lista_imagenes.setFlow(QListWidget.LeftToRight)
                self.lista_imagenes.setWrapping(False)
                self.lista_imagenes.setMovement(QListWidget.Static)
                self.lista_imagenes.setResizeMode(QListWidget.Adjust)
                from PySide6.QtCore import QSize
                self.lista_imagenes.setIconSize(
                    QSize(TAM_MINIATURA, TAM_MINIATURA))
                try:
                    self.lista_imagenes.setMaximumHeight(TAM_MINIATURA + 48)
                except Exception:
                    pass
                self.lista_imagenes.setToolTip(
                    "Clic: ver grande (zoom con rueda, doble clic cierra)")
                self.lista_imagenes.itemClicked.connect(self._on_miniatura)
                fila_img.addWidget(self.lista_imagenes, 1)
                grid3.addWidget(self.contenedor_imagenes, 3, 0)
                self.contenedor_imagenes.setVisible(False)
        except Exception as e:
            logger.warning(f"[EMAIL] tira imágenes: {e}")
        try:
            from PySide6.QtWidgets import QGridLayout
            grid = self.findChild(QGridLayout, "gridLayout")
            if grid is not None:
                self.btn_eliminar = QPushButton("🗑 Eliminar sel.", self)
                self.btn_eliminar.setToolTip(
                    "Elimina físicamente los correos seleccionados del mbox "
                    "(con backup .bak). También puede seleccionar resultados "
                    "de búsqueda y eliminarlos.")
                self.btn_spam = QPushButton("Vaciar Spam/Papelera", self)
                self.btn_spam.setToolTip(
                    "Elimina los correos con etiqueta Spam/Papelera "
                    "(con backup .bak).")
                grid.addWidget(self.btn_eliminar, 4, 0)
                grid.addWidget(self.btn_spam, 4, 1)
                self.btn_particionado = QPushButton(
                    "📂 Particionado…", self)
                self.btn_particionado.setToolTip(
                    "Abrir set particionado (manifest.jsonl o indice.db): "
                    "lista y busca en SQLite y abre solo la parte necesaria.")
                grid.addWidget(self.btn_particionado, 4, 2)
        except Exception as e:
            logger.warning(f"[EMAIL] fila inferior: {e}")

    def _preparar(self):
        # Origen / etiquetas
        self.model_origen.setHorizontalHeaderLabels(["Origen / Etiqueta"])
        self.treeView_origen.setModel(self.model_origen)
        self.treeView_origen.setEditTriggers(QTreeView.NoEditTriggers)
        try:
            self.treeView_origen.setRootIsDecorated(False)
        except Exception:
            pass

        # Listado
        self.model_lista.setHorizontalHeaderLabels(
            ["Nº", "Fecha", "De", "Asunto", "Etiquetas", "Carpeta"])
        self.proxy.setSourceModel(self.model_lista)
        self.treeView_listado_email.setModel(self.proxy)
        self.treeView_listado_email.setAlternatingRowColors(True)
        self.treeView_listado_email.setSortingEnabled(True)
        self.treeView_listado_email.setSelectionBehavior(
            QTreeView.SelectRows)
        self.treeView_listado_email.setSelectionMode(
            QTreeView.ExtendedSelection)
        self.treeView_listado_email.setEditTriggers(QTreeView.NoEditTriggers)
        self.treeView_listado_email.setColumnHidden(4, True)
        self.treeView_listado_email.setColumnHidden(5, True)
        try:
            self.treeView_listado_email.setRootIsDecorated(False)
        except Exception:
            pass

        # Lectura
        self.model_lectura.setHorizontalHeaderLabels(["Campo", "Detalle"])
        self.treeView_lectura.setModel(self.model_lectura)
        self.treeView_lectura.setEditTriggers(QTreeView.NoEditTriggers)

    def _conectar(self):
        try:
            sel = self.treeView_listado_email.selectionModel()
            if sel is not None:
                sel.currentChanged.connect(self._on_seleccion)
            self.treeView_listado_email.clicked.connect(self._on_click)
            sel_o = self.treeView_origen.selectionModel()
            if sel_o is not None:
                sel_o.currentChanged.connect(self._on_origen)
        except Exception as e:
            logger.warning(f"[EMAIL] selección: {e}")
        try:
            if self.pushButton is not None:
                self.pushButton.clicked.connect(self._aplicar_busqueda)
            if self.pushButton_2 is not None:
                self.pushButton_2.clicked.connect(self._guardar_adjunto)
            if self.lineEdit_3 is not None:
                self.lineEdit_3.returnPressed.connect(self._aplicar_busqueda)
            if self.btn_eliminar is not None:
                self.btn_eliminar.clicked.connect(
                    self._eliminar_seleccionados)
            if self.btn_spam is not None:
                self.btn_spam.clicked.connect(self._vaciar_spam)
            if self.btn_particionado is not None:
                self.btn_particionado.clicked.connect(
                    self._abrir_particionado)
            self.treeView_lectura.doubleClicked.connect(
                self._on_doble_click_lectura)
        except Exception as e:
            logger.warning(f"[EMAIL] botones: {e}")

    # ------------------------------------------------------------------
    def cargar_mbox(self, forzar=False, ruta=None):
        """Indexa y lista el mbox en 2º plano con progreso cancelable."""
        ruta = ruta or ruta_mbox_galpon()
        nombre = os.path.basename(ruta)
        if not os.path.exists(ruta):
            QMessageBox.warning(
                self, "Mbox no encontrado",
                f"No existe el archivo:\n{ruta}\n\n"
                f"Coloque {NOMBRE_MBOX} en la carpeta recursos/ "
                f"junto a la aplicación.")
            return
        if self._worker is not None and self._worker.isRunning():
            QMessageBox.information(
                self, "Cargando", "Ya hay una carga en curso.")
            return
        if not forzar and self._ruta == ruta and self._resumenes:
            return  # ya cargado

        try:
            if self._worker_busqueda is not None \
                    and self._worker_busqueda.isRunning():
                self._worker_busqueda.cancelar()
                self._worker_busqueda = None
        except Exception:
            pass
        self._limpiar_modelos()
        self._fijar_modo("mbox")
        self._base_part = None
        self._db_part = None
        self._lectores_part = {}
        self._lector = LectorMbox(ruta)
        self._ruta = ruta
        tam_gb = os.path.getsize(ruta) / (1024 ** 3)
        if self.label is not None:
            self.label.setText(f"{nombre} ({tam_gb:.1f} GB) — indexando…")

        self._dlg_progreso = QProgressDialog(
            f"Indexando {nombre} ({tam_gb:.1f} GB)…",
            "Cancelar", 0, 100, self)
        self._dlg_progreso.setWindowTitle("Lectura Email")
        self._dlg_progreso.setMinimumDuration(0)
        self._dlg_progreso.setModal(True)
        self._dlg_progreso.canceled.connect(self._cancelar_carga)
        self._dlg_progreso.setValue(0)

        self._worker = _CargaEmailWorker(self._lector, self)
        self._worker.progreso.connect(self._on_progreso)
        self._worker.lote.connect(self._on_lote)
        self._worker.terminado.connect(self._on_terminado)
        self._worker.finished.connect(self._olvidar_worker)
        self._worker.start()

    def _cancelar_carga(self):
        try:
            if self._worker is not None:
                self._worker.cancelar()
        except Exception:
            pass

    def _olvidar_worker(self):
        try:
            if self._worker is not None:
                self._worker.deleteLater()
        except Exception:
            pass
        self._worker = None

    def _on_progreso(self, fase, actual, total):
        try:
            if self._dlg_progreso is None:
                return
            if total and total > 0:
                self._dlg_progreso.setMaximum(total)
                self._dlg_progreso.setValue(actual)
            self._dlg_progreso.setLabelText(
                f"{fase}: {actual}/{total}\n"
                f"({len(self._resumenes)} correos listados)")
            QApplication.processEvents()
        except Exception:
            pass

    def _on_lote(self, lote):
        try:
            for r in lote:
                self._resumenes.append(r)
                for e in (r.etiquetas or []):
                    self._etiquetas[e] = self._etiquetas.get(e, 0) + 1
                it_n = QStandardItem(str(r.index + 1))
                it_n.setEditable(False)
                it_n.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                fecha = r.fecha.strftime("%d/%m/%Y %H:%M") \
                    if r.fecha is not None else (r.fecha_str or "")
                it_f = QStandardItem(fecha)
                it_f.setEditable(False)
                it_d = QStandardItem(r.de)
                it_d.setEditable(False)
                it_d.setToolTip(r.de)
                it_a = QStandardItem(r.asunto)
                it_a.setEditable(False)
                it_a.setToolTip(r.asunto)
                it_e = QStandardItem(", ".join(r.etiquetas or []))
                it_e.setEditable(False)
                it_c = QStandardItem("")
                it_c.setEditable(False)
                for it in (it_n, it_f, it_d, it_a, it_e, it_c):
                    it.setData(r.index, Qt.UserRole)
                self.model_lista.appendRow(
                    [it_n, it_f, it_d, it_a, it_e, it_c])
        except Exception as e:
            logger.warning(f"[EMAIL] lote: {e}")

    def _on_terminado(self, ok, mensaje):
        try:
            if self._dlg_progreso is not None:
                self._dlg_progreso.close()
                self._dlg_progreso = None
        except Exception:
            pass
        try:
            self.treeView_listado_email.resizeColumnToContents(0)
            self.treeView_listado_email.resizeColumnToContents(1)
        except Exception:
            pass
        self._reconstruir_origen()
        if self.label is not None:
            try:
                tam_gb = os.path.getsize(self._ruta) / (1024 ** 3)
            except Exception:
                tam_gb = 0
            self.label.setText(
                f"{nombre} ({tam_gb:.1f} GB) — "
                f"{len(self._resumenes)} correos"
                + ("" if ok else f" ({mensaje})"))
        if not ok and not self._resumenes:
            QMessageBox.warning(self, "Lectura Email", mensaje)
        elif self.model_lista.rowCount() > 0:
            try:
                idx = self.proxy.index(0, 0)
                self.treeView_listado_email.setCurrentIndex(idx)
            except Exception:
                pass

    # ------------------------------------------------------------------
    def _reconstruir_origen(self):
        try:
            self.model_origen.clear()
            self.model_origen.setHorizontalHeaderLabels(["Origen / Etiqueta"])
            it = QStandardItem(f"📧 Todos ({len(self._resumenes)})")
            it.setEditable(False)
            it.setData(("todas", ""), Qt.UserRole)
            self.model_origen.appendRow(it)
            for eti in sorted(self._etiquetas,
                              key=lambda e: -self._etiquetas[e])[:100]:
                jt = QStandardItem(f"🏷️ {eti} ({self._etiquetas[eti]})")
                jt.setEditable(False)
                jt.setData(("etiqueta", eti), Qt.UserRole)
                self.model_origen.appendRow(jt)
        except Exception as e:
            logger.warning(f"[EMAIL] origen: {e}")

    def _limpiar_modelos(self):
        self._resumenes = []
        self._etiquetas = {}
        self._adjuntos_actuales = []
        self._limpiar_imagenes()
        self.proxy.texto = ""
        self.proxy.etiqueta = ""
        self.proxy.carpeta = ""
        self.proxy.solo_ids = None
        self._coincidencias_profunda = None
        self._query_profunda = ""
        try:
            if self.lineEdit_3 is not None:
                self.lineEdit_3.clear()
        except Exception:
            pass
        self.model_lista.clear()
        self.model_lista.setHorizontalHeaderLabels(
            ["Nº", "Fecha", "De", "Asunto", "Etiquetas", "Carpeta"])
        self.model_lectura.clear()
        self.model_lectura.setHorizontalHeaderLabels(["Campo", "Detalle"])
        self.model_origen.clear()
        self.model_origen.setHorizontalHeaderLabels(["Origen / Etiqueta"])

    def _ambito_busqueda(self):
        """(etiqueta, candidatos): la carpeta seleccionada limita el rastreo."""
        ambito = ""
        try:
            ambito = self.proxy.etiqueta or ""
        except Exception:
            pass
        if ambito:
            cands = [r for r in self._resumenes
                     if ambito in (r.etiquetas or [])]
        else:
            cands = list(self._resumenes)
        return ambito, cands

    def _aplicar_busqueda(self):
        """Un solo sistema: Enter o Buscar rastrea todo.

        Fase 1 (instantánea): coincidencias en cabeceras.
        Fase 2 (fondo, cancelable): suma las que solo están en el cuerpo.
        El rastreo se limita a la carpeta seleccionada en el árbol
        de origen (o todo si está en "Todos"). Vacío = mostrar todo.
        """
        txt = ""
        try:
            if self.lineEdit_3 is not None:
                txt = self.lineEdit_3.text().strip()
        except Exception:
            pass
        # Cancelar rastreo de cuerpo anterior si lo hubiera
        try:
            if self._worker_busqueda is not None \
                    and self._worker_busqueda.isRunning():
                self._worker_busqueda.cancelar()
        except Exception:
            pass
        if not txt:
            self.proxy.texto = ""
            self.proxy.solo_ids = None
            self._coincidencias_profunda = None
            try:
                self.proxy.invalidate()
            except Exception:
                pass
            return
        if self._modo == "part":
            if not self._db_part:
                QMessageBox.information(self, "Buscar",
                                        "Primero abra un particionado.")
                return
            self._buscar_en_indice(txt)
            return
        if self._lector is None or not self._resumenes:
            QMessageBox.information(self, "Buscar",
                                    "Primero cargue el mbox.")
            return
        ambito, candidatos = self._ambito_busqueda()
        if not candidatos:
            QMessageBox.information(
                self, "Buscar",
                f"La carpeta '{ambito}' no tiene correos cargados.")
            return
        alcance = f" en '{ambito}' ({len(candidatos)})" if ambito \
            else f" en todo ({len(candidatos)})"
        # Fase 1: cabeceras al instante (insensible a tildes)
        q = _norm(txt)
        cabeceras = {r.index for r in candidatos
                     if q in _norm(r.asunto) or q in _norm(r.de)
                     or q in _norm(r.para)
                     or any(q in _norm(e) for e in (r.etiquetas or []))}
        self._query_profunda = txt
        self._coincidencias_profunda = set(cabeceras)
        self.proxy.texto = ""
        self.proxy.solo_ids = set(cabeceras)
        try:
            self.proxy.invalidate()
        except Exception:
            pass
        # Fase 2: cuerpo en fondo (omite los ya hallados)
        dlg = QProgressDialog(
            f"'{txt}': {len(cabeceras)} en cabeceras{alcance}, "
            f"rastreando cuerpo…",
            "Cancelar", 0, len(candidatos), self)
        dlg.setWindowTitle("Buscar en correos")
        dlg.setMinimumDuration(0)
        dlg.setModal(True)
        dlg.setValue(0)
        self._dlg_progreso = dlg

        worker = _BusquedaProfundaWorker(
            self._lector, candidatos, txt, self,
            omitir=set(cabeceras))
        worker.progreso.connect(self._on_busqueda_progreso)
        worker.lote.connect(self._on_busqueda_lote)
        worker.terminado.connect(self._on_busqueda_terminado)
        worker.finished.connect(
            lambda: self._olvidar_worker_extra("_worker_busqueda", worker))
        dlg.canceled.connect(worker.cancelar)
        self._worker_busqueda = worker
        worker.start()

    # ------------------------------------------------------------------
    # Rastreo en cuerpo (fase 2 de la búsqueda única)
    # ------------------------------------------------------------------
    def _on_busqueda_progreso(self, actual, total):
        try:
            if self._dlg_progreso is not None:
                ambito = self.proxy.etiqueta or "todo"
                self._dlg_progreso.setMaximum(total)
                self._dlg_progreso.setValue(actual)
                self._dlg_progreso.setLabelText(
                    f"'{self._query_profunda}' en cuerpo [{ambito}] "
                    f"{actual}/{total} "
                    f"({len(self._coincidencias_profunda or [])} en total)")
        except Exception:
            pass

    def _on_busqueda_lote(self, lote):
        try:
            if self.sender() is not self._worker_busqueda:
                return  # búsqueda vieja (ej. recarga mediante)
            self._coincidencias_profunda.update(lote)
            self.proxy.solo_ids = set(self._coincidencias_profunda)
            self.proxy.invalidate()
        except Exception:
            pass

    def _on_busqueda_terminado(self, ok, mensaje):
        try:
            if self.sender() is not self._worker_busqueda:
                return
            if self._dlg_progreso is not None:
                self._dlg_progreso.close()
                self._dlg_progreso = None
        except Exception:
            pass
        hallados = set(self._coincidencias_profunda or [])
        self.proxy.texto = ""
        self.proxy.solo_ids = hallados
        try:
            self.proxy.invalidate()
        except Exception:
            pass
        if self.label is not None:
            ambito = self.proxy.etiqueta or ""
            alcance = f" en '{ambito}'" if ambito else ""
            base_nom = os.path.basename(
                getattr(self, "_ruta", "") or "") or NOMBRE_MBOX
            self.label.setText(
                f"{base_nom} — '{self._query_profunda}'{alcance}: "
                f"{len(hallados)} coincidencia(s) en cabeceras y cuerpo"
                + ("" if ok else " (cuerpo parcial: cancelado)"))
        if not hallados and ok:
            QMessageBox.information(
                self, "Buscar",
                f"Sin coincidencias para '{self._query_profunda}' "
                f"ni en cabeceras ni en el cuerpo.")

    def _olvidar_worker_extra(self, attr, worker):
        try:
            if getattr(self, attr, None) is worker:
                setattr(self, attr, None)
            worker.deleteLater()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Eliminación de basura (física, con backup .bak)
    # ------------------------------------------------------------------
    def _ids_seleccionados(self) -> list:
        idxs = []
        try:
            for px in self.treeView_listado_email.selectedIndexes():
                if px.column() != 0:
                    continue
                src = self.proxy.mapToSource(px)
                it = self.model_lista.item(src.row(), 0)
                if it is not None:
                    v = it.data(Qt.UserRole)
                    if v not in idxs:
                        idxs.append(v)
        except Exception as e:
            logger.warning(f"[EMAIL] selección ids: {e}")
        return sorted(idxs)

    def _hay_trabajo(self) -> bool:
        for w in (self._worker, self._worker_busqueda, self._worker_compact,
                  self._worker_indice, self._worker_particion):
            try:
                if w is not None and w.isRunning():
                    return True
            except Exception:
                pass
        return False

    def _eliminar_seleccionados(self):
        if self._hay_trabajo():
            QMessageBox.information(self, "Eliminar",
                                    "Espere a que termine la tarea en curso.")
            return
        idxs = self._ids_seleccionados()
        if not idxs:
            QMessageBox.information(
                self, "Eliminar",
                "Seleccione correos del listado (Ctrl+clic / Mayús+clic).\n"
                "Tip: busque, seleccione todo con Ctrl+A y elimine el set.")
            return
        r = QMessageBox.question(
            self, "Eliminar correos",
            f"¿Eliminar físicamente {len(idxs)} correo(s) del mbox?\n\n"
            f"Se crea backup automático (.bak por renombre, instantáneo) "
            f"y se reindexa.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if r != QMessageBox.Yes:
            return
        self._compactar_indices(set(idxs))

    def _vaciar_spam(self):
        if self._hay_trabajo():
            QMessageBox.information(self, "Vaciar Spam/Papelera",
                                    "Espere a que termine la tarea en curso.")
            return
        if not self._resumenes:
            QMessageBox.information(self, "Vaciar Spam/Papelera",
                                    "Primero cargue el mbox.")
            return
        try:
            from lector_mbox import es_basura
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        idxs = [r.index for r in self._resumenes
                if es_basura(r.etiquetas)]
        if not idxs:
            QMessageBox.information(
                self, "Vaciar Spam/Papelera",
                "No hay correos con etiqueta Spam/Papelera entre los "
                "cargados.")
            return
        r = QMessageBox.question(
            self, "Vaciar Spam/Papelera",
            f"Se encontraron {len(idxs)} correo(s) basura.\n\n"
            f"¿Eliminarlos físicamente del mbox?\n"
            f"Se crea backup automático (.bak) y se reindexa.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if r != QMessageBox.Yes:
            return
        self._compactar_indices(set(idxs))

    def _compactar_indices(self, excluir: set):
        dlg = QProgressDialog(
            f"Eliminando {len(excluir)} correo(s)… (con backup .bak)",
            "Cancelar", 0, 100, self)
        dlg.setWindowTitle("Eliminar correos")
        dlg.setMinimumDuration(0)
        dlg.setModal(True)
        dlg.setValue(0)
        self._dlg_progreso = dlg

        worker = _CompactWorker(self._ruta, excluir, self)
        worker.progreso.connect(self._on_compact_progreso)
        worker.terminado.connect(self._on_compact_terminado)
        worker.finished.connect(
            lambda: self._olvidar_worker_extra("_worker_compact", worker))
        dlg.canceled.connect(worker.cancelar)
        self._worker_compact = worker
        worker.start()

    def _on_compact_progreso(self, actual, total):
        try:
            if self._dlg_progreso is not None:
                if total and total > 0:
                    self._dlg_progreso.setMaximum(total)
                    self._dlg_progreso.setValue(actual)
        except Exception:
            pass

    def _on_compact_terminado(self, ok, mensaje, info):
        try:
            if self._dlg_progreso is not None:
                self._dlg_progreso.close()
                self._dlg_progreso = None
        except Exception:
            pass
        if not ok:
            QMessageBox.warning(self, "Eliminar correos", mensaje)
            return
        backup = (info or {}).get("backup")
        QMessageBox.information(
            self, "Eliminar correos",
            f"{mensaje}\nRestantes: {(info or {}).get('restantes', '?')}\n"
            f"Backup: {backup or '(sin backup)'}")
        self.limpiar_lectura()
        self.cargar_mbox(forzar=True)

    def _on_origen(self, current, _previous):
        if not current.isValid():
            return
        try:
            dato = current.data(Qt.UserRole)
            if isinstance(dato, (list, tuple)) and len(dato) == 2:
                kind, valor = dato[0], dato[1] or ""
                if kind == "carpeta":
                    self.proxy.carpeta = valor
                    self.proxy.etiqueta = ""
                else:
                    self.proxy.carpeta = ""
                    self.proxy.etiqueta = valor
            else:
                self.proxy.carpeta = ""
                self.proxy.etiqueta = dato or ""
            self.proxy.invalidate()
            # Reflejar el ámbito en el buscador (un solo sistema)
            if self.lineEdit_3 is not None:
                ambito = self.proxy.etiqueta or self.proxy.carpeta
                if ambito:
                    if self._modo == "part":
                        n = self.proxy.rowCount()
                        self.lineEdit_3.setPlaceholderText(
                            f"Buscar en '{ambito}' ({n})… (Enter)")
                    else:
                        n = sum(1 for r in self._resumenes
                                if ambito in (r.etiquetas or []))
                        self.lineEdit_3.setPlaceholderText(
                            f"Buscar en '{ambito}' ({n})… (Enter)")
                else:
                    self.lineEdit_3.setPlaceholderText(
                        "Remitente, asunto o texto del mensaje… (Enter)")
        except Exception as e:
            logger.warning(f"[EMAIL] origen sel: {e}")

    def _indice_correo(self, proxy_index):
        if not proxy_index.isValid():
            return None
        if self._modo != "part" and self._lector is None:
            return None
        try:
            src = self.proxy.mapToSource(proxy_index)
            it = self.model_lista.item(src.row(), 0)
            return it.data(Qt.UserRole) if it is not None else None
        except Exception:
            return None

    def _on_click(self, proxy_index):
        self._mostrar_correo(proxy_index)

    def _on_seleccion(self, current, _previous):
        self._mostrar_correo(current)

    def _mostrar_correo(self, proxy_index):
        idx = self._indice_correo(proxy_index)
        if idx is None:
            return
        if self._modo == "part":
            self._mostrar_correo_part(idx)
            return
        if self._lector is None:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            msg = self._lector.mensaje(idx)
            plano, html, aviso = LectorMbox.cuerpo(msg)
            adjuntos = LectorMbox.adjuntos(msg)
            self._adjuntos_actuales = adjuntos
            self._volcar_lectura(msg, plano, html, aviso, adjuntos)
            self._cargar_miniaturas(LectorMbox.imagenes(msg))
        except Exception as e:
            logger.exception(f"[EMAIL] mostrar {idx}")
            QMessageBox.warning(self, "Lectura Email",
                                f"No se pudo leer el correo:\n{e}")
        finally:
            try:
                QApplication.restoreOverrideCursor()
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Modo particionado (paso 3): SQLite + partes
    # ------------------------------------------------------------------
    def _fijar_modo(self, modo):
        self._modo = modo
        es_part = (modo == "part")
        for btn in (self.btn_eliminar, self.btn_spam):
            try:
                if btn is not None:
                    btn.setEnabled(not es_part)
                    if es_part:
                        btn.setToolTip(
                            "No disponible en modo particionado "
                            "(requiere etiquetas del mbox único).")
            except Exception:
                pass

    def _abrir_particionado(self):
        """Elige manifest.jsonl o indice.db y lee desde el índice."""
        if self._hay_trabajo():
            QMessageBox.information(self, "Particionado",
                                    "Espere a que termine la tarea en curso.")
            return
        ruta, _f = QFileDialog.getOpenFileName(
            self, "Abrir particionado (manifest.jsonl o indice.db)",
            "", "Particionado (manifest.jsonl indice.db)")
        if not ruta:
            return
        base = os.path.dirname(os.path.abspath(ruta))
        nombre = os.path.basename(ruta).lower()
        if nombre == "manifest.jsonl":
            manifest = os.path.abspath(ruta)
            db = os.path.join(base, "indice.db")
        elif nombre == "indice.db":
            db = os.path.abspath(ruta)
            manifest = os.path.join(base, "manifest.jsonl")
        else:
            QMessageBox.warning(self, "Particionado",
                                "Elija manifest.jsonl o indice.db.")
            return
        if not os.path.exists(db):
            if not os.path.exists(manifest):
                QMessageBox.warning(self, "Particionado",
                                    f"No hay manifiesto ni índice en:\n{base}")
                return
            r = QMessageBox.question(
                self, "Particionado",
                "No existe indice.db. ¿Construirlo ahora desde el "
                "manifiesto?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if r != QMessageBox.Yes:
                return
            self._construir_indice(manifest, db)
            return
        self._cargar_particionado(base, db)

    def _construir_indice(self, manifest, db):
        dlg = QProgressDialog("Construyendo indice.db…",
                              "Cancelar", 0, 100, self)
        dlg.setWindowTitle("Índice SQLite")
        dlg.setMinimumDuration(0)
        dlg.setModal(True)
        dlg.setValue(0)
        self._dlg_progreso = dlg
        worker = _IndiceWorker(manifest, db, self)
        worker.progreso.connect(self._on_indice_progreso)
        worker.terminado.connect(self._on_indice_terminado)
        worker.finished.connect(
            lambda: self._olvidar_worker_extra("_worker_indice", worker))
        dlg.canceled.connect(worker.cancelar)
        self._worker_indice = worker
        self._pendiente_part = (os.path.dirname(os.path.abspath(manifest)),
                                db)
        worker.start()

    def _on_indice_progreso(self, actual, total):
        try:
            if self._dlg_progreso is not None:
                if total and total > 0:
                    self._dlg_progreso.setMaximum(total)
                    self._dlg_progreso.setValue(actual)
                    self._dlg_progreso.setLabelText(
                        f"Indexando {actual:,}/{total:,}")
        except Exception:
            pass

    def _on_indice_terminado(self, ok, mensaje, info):
        try:
            if self._dlg_progreso is not None:
                self._dlg_progreso.close()
                self._dlg_progreso = None
        except Exception:
            pass
        if not ok:
            QMessageBox.warning(self, "Índice SQLite", mensaje)
            return
        base, db = getattr(self, "_pendiente_part", (None, None))
        if base and db:
            self._cargar_particionado(base, db)
            self._registrar_uso_actual(base)

    # ------------------------------------------------------------------
    # Sets: particionado como opción por defecto (sin releer el mbox)
    # ------------------------------------------------------------------
    def inicializar(self):
        """Entrada del visor: usa el set particionado si existe.

        Si hay un set con índice completo lo abre directo (sin tocar
        el .mbox). Solo si no hay ninguno lee el mbox clásico.
        """
        try:
            from indice_email import cargar_sets, estado_set
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Falta indice_email:\n{e}")
            return
        self._refrescar_sets()
        sets = cargar_sets()
        sets_ord = sorted(sets, key=lambda s: s.get("ultimo_uso", ""),
                          reverse=True)
        for s in sets_ord:
            st = estado_set(s)
            if st["db_existe"] and st["manifest_existe"]:
                self._seleccionar_set_en_combo(s)
                self._cargar_particionado(st["base"], st["db"])
                self._marcar_uso(s)
                return
        # Sin sets completos: legado (mbox único de recursos/)
        ruta = ruta_mbox_galpon()
        if os.path.exists(ruta):
            self.cargar_mbox()
        elif self.label is not None:
            self.label.setText(
                "Sin orígenes: use ＋ mbox… para agregar uno.")

    def _refrescar_sets(self):
        if self.combo_sets is None:
            return
        try:
            from indice_email import cargar_sets, estado_set
        except Exception:
            return
        try:
            self.combo_sets.blockSignals(True)
            self.combo_sets.clear()
            self.combo_sets.addItem("— mbox único —", None)
            for s in cargar_sets():
                st = estado_set(s)
                if st["db_existe"] and st["manifest_existe"]:
                    suf = "✓ índice"
                elif st["mbox_existe"]:
                    suf = "mbox sin particionar"
                else:
                    suf = "incompleto"
                self.combo_sets.addItem(
                    f"{st['nombre'] or '(set)'} [{suf}]", s)
            self.combo_sets.blockSignals(False)
        except Exception as e:
            logger.warning(f"[EMAIL] sets: {e}")
            try:
                self.combo_sets.blockSignals(False)
            except Exception:
                pass

    def _seleccionar_set_en_combo(self, entry):
        try:
            for i in range(self.combo_sets.count()):
                d = self.combo_sets.itemData(i)
                if isinstance(d, dict) and d.get("base") == entry.get("base") \
                        and d.get("mbox") == entry.get("mbox"):
                    self.combo_sets.blockSignals(True)
                    self.combo_sets.setCurrentIndex(i)
                    self.combo_sets.blockSignals(False)
                    return
        except Exception:
            pass

    def _marcar_uso(self, entry):
        try:
            from datetime import datetime as _dt
            from indice_email import cargar_sets, guardar_sets
            sets = cargar_sets()
            for s in sets:
                if s.get("base") == entry.get("base") \
                        and s.get("mbox") == entry.get("mbox"):
                    s["ultimo_uso"] = _dt.now().isoformat(timespec="seconds")
            guardar_sets(sets)
        except Exception:
            pass

    def _set_actual_combo(self):
        try:
            d = self.combo_sets.currentData()
            return d if isinstance(d, dict) else None
        except Exception:
            return None

    def _on_set_actual(self, _index):
        if self._hay_trabajo():
            return
        entry = self._set_actual_combo()
        if not entry:
            return  # mbox único: se abre vía Lectura/cargar clásico
        try:
            from indice_email import estado_set
            st = estado_set(entry)
        except Exception:
            return
        if st["db_existe"] and st["manifest_existe"]:
            self._cargar_particionado(st["base"], st["db"])
            self._marcar_uso(entry)
        elif st["mbox_existe"]:
            r = QMessageBox.question(
                self, "Set sin particionar",
                f"'{st['nombre']}' aún no está particionado.\n\n"
                f"¿Particionarlo e indexarlo ahora?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if r == QMessageBox.Yes:
                self._particionar_e_indexar(entry)

    def _agregar_mbox(self):
        """Da de alta un nuevo .mbox: leerlo o particionarlo+indexarlo."""
        if self._hay_trabajo():
            QMessageBox.information(self, "Agregar mbox",
                                    "Espere a que termine la tarea en curso.")
            return
        ruta, _f = QFileDialog.getOpenFileName(
            self, "Agregar archivo .mbox", "", "Mbox (*.mbox)")
        if not ruta:
            return
        base_def = os.path.join(
            os.path.dirname(os.path.abspath(ruta)),
            os.path.splitext(os.path.basename(ruta))[0] + "_part")
        nombre = os.path.splitext(os.path.basename(ruta))[0]
        try:
            from indice_email import cargar_sets, guardar_sets
            sets = cargar_sets()
            if any(s.get("mbox") == os.path.abspath(ruta) for s in sets):
                QMessageBox.information(self, "Agregar mbox",
                                        "Ese archivo ya está registrado.")
                return
            entry = {"nombre": nombre, "mbox": os.path.abspath(ruta),
                     "base": "", "mensajes": 0, "ultimo_uso": ""}
            sets.append(entry)
            guardar_sets(sets)
        except Exception as e:
            QMessageBox.critical(self, "Agregar mbox", str(e))
            return
        self._refrescar_sets()
        self._seleccionar_set_en_combo(entry)
        r = QMessageBox.question(
            self, "Agregar mbox",
            f"Registrado '{nombre}'.\n\n¿Particionarlo e indexarlo ahora?\n"
            f"(No = solo leer el mbox clásico)\nDestino: {base_def}",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if r == QMessageBox.Yes:
            self._particionar_e_indexar(entry, base_def)
        else:
            self.cargar_mbox(forzar=True, ruta=os.path.abspath(ruta))

    def _particionar_e_indexar(self, entry, base=None):
        if self._hay_trabajo():
            QMessageBox.information(self, "Particionar",
                                    "Espere a que termine la tarea en curso.")
            return
        mbox = entry.get("mbox") or ""
        if not mbox or not os.path.exists(mbox):
            QMessageBox.warning(self, "Particionar",
                                "El .mbox original no existe.")
            return
        if not base:
            base = os.path.join(os.path.dirname(os.path.abspath(mbox)),
                                (entry.get("nombre") or "part") + "_part")
        dlg = QProgressDialog(f"Particionando {os.path.basename(mbox)}…",
                              "Cancelar", 0, 100, self)
        dlg.setWindowTitle("Particionar mbox")
        dlg.setMinimumDuration(0)
        dlg.setModal(True)
        dlg.setValue(0)
        self._dlg_progreso = dlg
        worker = _ParticionWorker(mbox, base, 500, self)
        worker.progreso.connect(self._on_particion_progreso)
        worker.terminado.connect(self._on_particion_terminado)
        worker.finished.connect(
            lambda: self._olvidar_worker_extra("_worker_particion", worker))
        dlg.canceled.connect(worker.cancelar)
        self._worker_particion = worker
        self._pendiente_registro = dict(entry)
        self._pendiente_registro["base"] = os.path.abspath(base)
        worker.start()

    def _on_particion_progreso(self, mb_leidos, mb_total, detalle):
        try:
            if self._dlg_progreso is not None:
                if mb_total and mb_total > 0:
                    self._dlg_progreso.setMaximum(mb_total)
                    self._dlg_progreso.setValue(mb_leidos)
                    self._dlg_progreso.setLabelText(
                        f"Particionando {mb_leidos:,}/{mb_total:,} MB "
                        f"({detalle})")
        except Exception:
            pass

    def _on_particion_terminado(self, ok, mensaje, info):
        try:
            if self._dlg_progreso is not None:
                self._dlg_progreso.close()
                self._dlg_progreso = None
        except Exception:
            pass
        if not ok:
            QMessageBox.warning(self, "Particionar mbox", mensaje)
            self._pendiente_registro = None
            return
        base = (self._pendiente_registro or {}).get("base") or ""
        manifest = os.path.join(base, "manifest.jsonl")
        db = os.path.join(base, "indice.db")
        # Encadenar: construir índice y luego registrar+abrir
        self._construir_indice(manifest, db)

    def _registrar_uso_actual(self, base):
        try:
            from indice_email import cargar_sets, contar, guardar_sets
            sets = cargar_sets()
            for s in sets:
                if s.get("base") and os.path.abspath(s["base"]) == \
                        os.path.abspath(base):
                    try:
                        s["mensajes"] = contar(os.path.join(base, "indice.db"))
                    except Exception:
                        pass
                    from datetime import datetime as _dt
                    s["ultimo_uso"] = _dt.now().isoformat(timespec="seconds")
            guardar_sets(sets)
            self._refrescar_sets()
            for s in sets:
                if s.get("base") and os.path.abspath(s["base"]) == \
                        os.path.abspath(base):
                    self._seleccionar_set_en_combo(s)
                    break
        except Exception as e:
            logger.warning(f"[EMAIL] registrar: {e}")

    def _eliminar_original(self):
        """Borra el .mbox original si su set está verificado (libera GB)."""
        if self._hay_trabajo():
            QMessageBox.information(self, "Eliminar original",
                                    "Espere a que termine la tarea en curso.")
            return
        entry = self._set_actual_combo()
        if not entry or not entry.get("mbox"):
            QMessageBox.information(
                self, "Eliminar original",
                "Seleccione en el combo un set con .mbox original.\n"
                "(El modo particionado ya no usa el original.)")
            return
        try:
            from indice_email import (eliminar_original_verificado,
                                      estado_set, verificar_set_rapida)
            st = estado_set(entry)
            if not (st["db_existe"] and st["manifest_existe"]):
                QMessageBox.warning(
                    self, "Eliminar original",
                    "El set no tiene particionado+índice completo.\n"
                    "Particiónelo primero.")
                return
            ver = verificar_set_rapida(st["base"], st["db"])
            if not ver.get("ok"):
                QMessageBox.warning(
                    self, "Eliminar original",
                    f"Verificación fallida: {ver.get('motivo')}")
                return
            gb = os.path.getsize(st["mbox"]) / (1024 ** 3)
            r = QMessageBox.question(
                self, "Eliminar original",
                f"Set verificado: {ver['mensajes']:,} mensajes en "
                f"{ver['partes']} partes.\n\n"
                f"¿ELIMINAR el original?\n{st['mbox']}\n"
                f"Libera {gb:.2f} GB. IRREVERSIBLE (sin .bak).",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                return
            info = eliminar_original_verificado(entry)
            entry["mbox"] = ""
            from indice_email import cargar_sets, guardar_sets
            sets = cargar_sets()
            for s in sets:
                if s.get("base") == entry.get("base"):
                    s["mbox"] = ""
            guardar_sets(sets)
            self._refrescar_sets()
            QMessageBox.information(
                self, "Eliminar original",
                f"Eliminado. {info['bytes_liberados'] / (1024 ** 3):.2f} GB "
                f"liberados.\nEl particionado+índice sigue disponible.")
        except Exception as e:
            QMessageBox.critical(self, "Eliminar original", str(e))

    def _cargar_particionado(self, base, db):
        """Lista desde SQLite y deja origen por carpetas YYYY/MM."""
        try:
            from indice_email import carpetas, contar, listar
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Falta indice_email:\n{e}")
            return
        try:
            total = contar(db)
        except Exception as e:
            QMessageBox.critical(self, "Índice SQLite",
                                 f"No se pudo leer:\n{e}")
            return
        try:
            if self._worker_busqueda is not None \
                    and self._worker_busqueda.isRunning():
                self._worker_busqueda.cancelar()
                self._worker_busqueda = None
        except Exception:
            pass
        self._limpiar_modelos()
        self._fijar_modo("part")
        self._base_part = base
        self._db_part = db
        self._lectores_part = {}
        self._id_a_fila = {}

        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            filas = listar(db, limite=1000000)
            self._id_a_fila = {}
            for n_fila, f in enumerate(filas):
                self._id_a_fila[f["id"]] = n_fila
                it_n = QStandardItem(str(f["id"]))
                it_n.setEditable(False)
                it_n.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                it_f = QStandardItem((f["fecha"] or "")[:16].replace("T", " "))
                it_f.setEditable(False)
                it_d = QStandardItem(f["remitente"] or "")
                it_d.setEditable(False)
                it_a = QStandardItem(f["asunto"] or "(sin asunto)")
                it_a.setEditable(False)
                it_a.setToolTip(f["asunto"] or "")
                it_e = QStandardItem(f["etiquetas"] or "")
                it_e.setEditable(False)
                carp = os.path.dirname(f["archivo"] or "").replace("\\", "/")
                it_c = QStandardItem(carp)
                it_c.setEditable(False)
                for it in (it_n, it_f, it_d, it_a, it_e, it_c):
                    it.setData(f["id"], Qt.UserRole)
                self.model_lista.appendRow(
                    [it_n, it_f, it_d, it_a, it_e, it_c])

            self.model_origen.clear()
            self.model_origen.setHorizontalHeaderLabels(["Origen / Etiqueta"])
            it = QStandardItem(f"📧 Todos ({total:,})")
            it.setEditable(False)
            it.setData(("todas", ""), Qt.UserRole)
            self.model_origen.appendRow(it)
            for carp, n in carpetas(db):
                jt = QStandardItem(f"📁 {carp} ({n:,})")
                jt.setEditable(False)
                jt.setData(("carpeta", carp), Qt.UserRole)
                self.model_origen.appendRow(jt)
        finally:
            try:
                QApplication.restoreOverrideCursor()
            except Exception:
                pass

        if self.label is not None:
            self.label.setText(
                f"PARTICIONADO {os.path.basename(base)} — "
                f"{total:,} correos (índice SQLite)")
        if self.model_lista.rowCount() > 0:
            try:
                self.treeView_listado_email.setCurrentIndex(
                    self.proxy.index(0, 0))
            except Exception:
                pass

    def _buscar_en_indice(self, txt):
        """Búsqueda en SQLite: FTS5 (cuerpo/asunto) o LIKE si no hay FTS."""
        try:
            from indice_email import (buscar as idx_buscar,
                                      buscar_fts as idx_fts,
                                      tiene_fts as idx_tiene_fts)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Falta indice_email:\n{e}")
            return
        ambito = ""
        try:
            ambito = self.proxy.carpeta or ""
        except Exception:
            pass
        try:
            if idx_tiene_fts(self._db_part):
                res = idx_fts(self._db_part, txt, limite=20000,
                              ambito_archivo=ambito or None)
                motor = "FTS5"
            else:
                res = idx_buscar(self._db_part, txt, limite=20000,
                                 ambito_archivo=ambito or None)
                motor = "LIKE (regenere el índice con FTS)"
        except Exception as e:
            QMessageBox.critical(self, "Índice SQLite", str(e))
            return
        self._query_profunda = txt
        ids = {r["id"] for r in res}
        self._coincidencias_profunda = ids
        self.proxy.texto = ""
        self.proxy.solo_ids = ids
        # Snippets como tooltip del asunto (prefiere el fragmento con marca)
        try:
            for r in res:
                frag = (r.get("fragmento") or "")
                if "«" not in frag:
                    alt = (r.get("fragmento_adj") or "")
                    if "«" in alt:
                        frag = alt
                frag = frag.replace("«", "").replace("»", "")
                fila = self._id_a_fila.get(r["id"])
                if fila is None or not frag:
                    continue
                it = self.model_lista.item(fila, 3)
                if it is not None:
                    it.setToolTip(f"…{frag[:300]}…")
        except Exception:
            pass
        try:
            self.proxy.invalidate()
        except Exception:
            pass
        if self.label is not None:
            alcance = f" en '{ambito}'" if ambito else ""
            self.label.setText(
                f"{os.path.basename(self._base_part or '')} — '{txt}'"
                f"{alcance}: {len(res):,} coincidencia(s) "
                f"({motor}, instantáneo)")
        if not res:
            QMessageBox.information(
                self, "Buscar",
                f"Sin coincidencias para '{txt}'{alcance}.")

    def _lector_parte(self, archivo_rel):
        """LectorMbox cacheado por parte (archivos chicos: rápido)."""
        if archivo_rel in self._lectores_part:
            return self._lectores_part[archivo_rel]
        ruta = os.path.join(self._base_part, archivo_rel)
        lector = LectorMbox(ruta)
        lector.indexar()
        self._lectores_part[archivo_rel] = lector
        return lector

    def _mostrar_correo_part(self, ident):
        """Lee SOLO la parte que contiene el correo (offset del índice)."""
        try:
            from bisect import bisect_right
            from indice_email import obtener
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            fila = obtener(self._db_part, ident)
            if not fila:
                QMessageBox.warning(self, "Lectura Email",
                                    f"ID {ident} no está en el índice.")
                return
            lector = self._lector_parte(fila["archivo"])
            offs = lector.offsets
            j = bisect_right(offs, int(fila["offset_parte"])) - 1
            if j < 0 or j >= len(offs) or offs[j] != int(fila["offset_parte"]):
                QMessageBox.warning(
                    self, "Lectura Email",
                    f"Offset desalineado en {fila['archivo']} "
                    f"(regenere el índice).")
                return
            msg = lector.mensaje(j)
            plano, html_texto, aviso = LectorMbox.cuerpo(msg)
            adjuntos = LectorMbox.adjuntos(msg)
            self._adjuntos_actuales = adjuntos
            self._volcar_lectura(msg, plano, html_texto, aviso, adjuntos)
            self._cargar_miniaturas(LectorMbox.imagenes(msg))
        except Exception as e:
            logger.exception(f"[EMAIL] mostrar part {ident}")
            QMessageBox.warning(self, "Lectura Email",
                                f"No se pudo leer el correo:\n{e}")
        finally:
            try:
                QApplication.restoreOverrideCursor()
            except Exception:
                pass

    @staticmethod
    def _html_a_texto(html_texto: str) -> str:
        try:
            txt = re.sub(r"(?i)<(script|style)[^>]*>.*?</\1>", " ", html_texto,
                         flags=re.DOTALL)
            txt = re.sub(r"(?i)<br\s*/?>", "\n", txt)
            txt = re.sub(r"(?i)</p\s*>", "\n\n", txt)
            txt = re.sub(r"<[^>]+>", "", txt)
            return _html.unescape(txt)
        except Exception:
            return html_texto[:2000]

    def _volcar_lectura(self, msg, plano, html_texto, aviso, adjuntos):
        self.model_lectura.clear()
        self.model_lectura.setHorizontalHeaderLabels(["Campo", "Detalle"])

        def _fila(campo, valor, tooltip=None):
            a = QStandardItem(str(campo))
            a.setEditable(False)
            b = QStandardItem(str(valor))
            b.setEditable(False)
            if tooltip:
                b.setToolTip(tooltip)
            self.model_lectura.appendRow([a, b])
            return b

        try:
            _fila("De", str(msg.get("From") or ""))
            _fila("Para", str(msg.get("To") or ""))
            _fila("Fecha", str(msg.get("Date") or ""))
            _fila("Asunto", str(msg.get("Subject") or "(sin asunto)"))
        except Exception:
            pass

        if aviso:
            _fila("Aviso", aviso)

        # Adjuntos
        if adjuntos:
            padre_a = QStandardItem(f"Adjuntos ({len(adjuntos)})")
            padre_a.setEditable(False)
            padre_v = QStandardItem("doble clic para guardar")
            padre_v.setEditable(False)
            self.model_lectura.appendRow([padre_a, padre_v])
            for i, adj in enumerate(adjuntos):
                na = QStandardItem(f"  📎 {adj['nombre']}")
                na.setEditable(False)
                na.setData(("adjunto", i), Qt.UserRole)
                va = QStandardItem(f"{adj['tipo']} — {adj['tamano']} bytes")
                va.setEditable(False)
                va.setData(("adjunto", i), Qt.UserRole)
                padre_a.appendRow([na, va])
        else:
            _fila("Adjuntos", "(ninguno)")

        # Cuerpo
        texto = plano or (self._html_a_texto(html_texto)
                          if html_texto else "(sin cuerpo de texto)")
        lineas = texto.splitlines() or [texto]
        padre_c = QStandardItem(
            f"Cuerpo ({len(lineas)} líneas)")
        padre_c.setEditable(False)
        padre_v = QStandardItem("")
        padre_v.setEditable(False)
        self.model_lectura.appendRow([padre_c, padre_v])
        for ln in lineas[:MAX_LINEAS_CUERPO]:
            a = QStandardItem("")
            a.setEditable(False)
            b = QStandardItem(ln[:500])
            b.setEditable(False)
            b.setToolTip(ln[:1000])
            padre_c.appendRow([a, b])
        if len(lineas) > MAX_LINEAS_CUERPO:
            a = QStandardItem("")
            a.setEditable(False)
            b = QStandardItem(
                f"… ({len(lineas) - MAX_LINEAS_CUERPO} líneas más, "
                f"ver adjunto/correo original)")
            b.setEditable(False)
            padre_c.appendRow([a, b])

        try:
            self.treeView_lectura.expandAll()
            self.treeView_lectura.resizeColumnToContents(0)
        except Exception:
            pass

    def _on_doble_click_lectura(self, index):
        try:
            dato = index.data(Qt.UserRole)
            if isinstance(dato, (list, tuple)) and dato and dato[0] == "adjunto":
                self._guardar_adjunto(indice=index)
        except Exception:
            pass

    @staticmethod
    def _dato_adjunto(index):
        try:
            dato = index.data(Qt.UserRole)
            if isinstance(dato, (list, tuple)) and dato \
                    and dato[0] == "adjunto":
                return int(dato[1])
        except Exception:
            pass
        return None

    def _guardar_adjunto(self, indice=None):
        sel = []
        if indice is not None and indice.isValid():
            i = self._dato_adjunto(indice)
            if i is not None:
                sel.append(i)
        if not sel:
            try:
                for idx in self.treeView_lectura.selectedIndexes():
                    i = self._dato_adjunto(idx)
                    if i is not None and i not in sel:
                        sel.append(i)
            except Exception:
                pass
        if not sel:
            QMessageBox.information(
                self, "Guardar adjunto",
                "Seleccione un adjunto del mensaje (doble clic también sirve).")
            return
        from PySide6.QtCore import QStandardPaths
        base = QStandardPaths.writableLocation(
            QStandardPaths.DownloadLocation) or os.path.expanduser("~")
        carpeta = QFileDialog.getExistingDirectory(
            self, "Carpeta para guardar adjunto(s)", base)
        if not carpeta:
            return
        guardados = []
        for i in sel:
            try:
                part = self._adjuntos_actuales[i]["part"]
                guardados.append(LectorMbox.guardar_adjunto(part, carpeta))
            except Exception as e:
                logger.warning(f"[EMAIL] guardar adjunto {i}: {e}")
        if guardados:
            QMessageBox.information(
                self, "Guardar adjunto",
                "Guardados:\n" + "\n".join(guardados))
        else:
            QMessageBox.warning(self, "Guardar adjunto",
                                "No se pudo guardar el adjunto.")

    def limpiar_lectura(self):
        self.model_lectura.clear()
        self.model_lectura.setHorizontalHeaderLabels(["Campo", "Detalle"])
        self._adjuntos_actuales = []
        self._limpiar_imagenes()

    # ------------------------------------------------------------------
    # Imágenes del correo (adjuntas, inline y PDF)
    # ------------------------------------------------------------------
    def _limpiar_imagenes(self):
        self._imagenes_actuales = []
        try:
            if self.lista_imagenes is not None:
                self.lista_imagenes.clear()
            if self.contenedor_imagenes is not None:
                self.contenedor_imagenes.setVisible(False)
        except Exception:
            pass

    def _cargar_miniaturas(self, imagenes):
        """Llena la tira con las imágenes del mensaje (sin descargar)."""
        self._limpiar_imagenes()
        if not imagenes or self.lista_imagenes is None:
            return
        from PySide6.QtGui import QIcon, QPixmap
        n_ok = 0
        for i, img in enumerate(imagenes):
            try:
                pm = QPixmap()
                if not pm.loadFromData(img.get("datos", b"")) \
                        or pm.isNull():
                    continue
                thumb = pm.scaled(
                    TAM_MINIATURA, TAM_MINIATURA,
                    Qt.KeepAspectRatio, Qt.SmoothTransformation)
                etiqueta = img.get("nombre", "imagen")
                if img.get("origen") == "pdf":
                    etiqueta += f" (p{img.get('pagina') or '?'}"
                    if img.get("paginas_total"):
                        etiqueta += f"/{img['paginas_total']}"
                    etiqueta += ")"
                item = QListWidgetItem(QIcon(thumb), etiqueta)
                item.setData(Qt.UserRole, i)
                item.setToolTip(f"{etiqueta} — clic para ver")
                self.lista_imagenes.addItem(item)
                n_ok += 1
            except Exception as e:
                logger.warning(f"[EMAIL] miniatura {i}: {e}")
        self._imagenes_actuales = list(imagenes)
        try:
            if self.lbl_imagenes is not None:
                extra = "" if n_ok == len(imagenes) else \
                    f" ({len(imagenes) - n_ok} no visibles)"
                self.lbl_imagenes.setText(f"Imágenes ({n_ok}){extra}:")
            if self.contenedor_imagenes is not None:
                self.contenedor_imagenes.setVisible(n_ok > 0)
        except Exception:
            pass

    def _on_miniatura(self, item):
        try:
            i = item.data(Qt.UserRole)
            img = self._imagenes_actuales[int(i)]
        except Exception:
            return
        try:
            dlg = _DialogoImagen(img, self)
            dlg.exec()
        except Exception as e:
            QMessageBox.warning(self, "Imagen",
                                f"No se pudo mostrar:\n{e}")
