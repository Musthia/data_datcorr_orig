# controller/dialogo_restaurar_backups.py
"""
Diálogo para restaurar bases de datos desde un respaldo.

Flujo:
    1. El usuario selecciona un respaldo y el tipo (automática/manual).
    2. En modo manual, elige las bases a restaurar con checkboxes.
    3. Se muestra una primera confirmación (QMessageBox).
    4. Se solicita un código de superusuario (QInputDialog).
    5. Solo tras ambas confirmaciones se ejecuta la restauración.
"""

import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
)

from ui.styles import (
    style_combobox_dark,
    style_combobox_light,
    style_dialog_dark,
    style_dialog_light,
    style_pushbutton_dark,
    style_pushbutton_light,
)
from ui.fondo_manager import aplicar_fondo_efecto_actual

from controller.gestionador_backups import (
    FORMATO_FECHA,
    listar_respaldos,
    obtener_ruta_backups,
)


def _es_claro():
    try:
        from ui.theme import _obtener_tema
        return _obtener_tema() == "light"
    except Exception:
        return False


def _dialog_style():
    return style_dialog_light() if _es_claro() else style_dialog_dark()


def _push_style():
    return style_pushbutton_light() if _es_claro() else style_pushbutton_dark()


def _combo_style():
    return style_combobox_light() if _es_claro() else style_combobox_dark()
from controller.restore_backups import (
    bases_en_respaldo,
    restaurar_bases,
    ruta_ultimo_respaldo,
    validar_codigo_superusuario,
)


class DialogoRestaurarBackups(QDialog):
    """
    Ventana de restauración de bases de datos desde respaldos.

    Origen local: flujo original (selección → doble confirmación → restore).
    Origen Google Drive (Fase 5): listado remoto → descarga a temporal →
    preflight (manifiesto/hash/integrity_check) → doble confirmación →
    restore → limpieza del temporal.
    """

    def __init__(self, parent=None, drive_factory=None):
        super().__init__(parent)
        # Fábrica inyectable del servicio Drive (tests). None = real.
        self._drive_factory = drive_factory
        self._origen = "local"
        self._drive_items = {}  # nombre remoto -> item listado
        self._drive_temp = None  # carpeta temporal validada
        self._drive_bases = []  # bases del manifiesto descargado
        self._drive_list_worker = None
        self._drive_dl_worker = None

        self.setWindowTitle("Restaurar Bases de Datos")
        self.setMinimumWidth(520)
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
        layout = QVBoxLayout(self)

        # ─────────────── Origen del respaldo (Fase 5) ───────────────
        grupo_origen = QGroupBox("Origen del respaldo")
        layout.addWidget(grupo_origen)

        v_origen = QVBoxLayout(grupo_origen)

        fila_origen = QHBoxLayout()
        self.radio_local = QRadioButton("Local")
        self.radio_local.setChecked(True)
        self.radio_local.toggled.connect(self._cambiar_origen)
        fila_origen.addWidget(self.radio_local)

        self.radio_drive = QRadioButton("Google Drive")
        fila_origen.addWidget(self.radio_drive)
        fila_origen.addStretch(1)

        self.btn_actualizar_drive = QPushButton("Actualizar lista de Drive")
        self.btn_actualizar_drive.setStyleSheet(_push_style())
        self.btn_actualizar_drive.setCursor(
            QCursor(Qt.CursorShape.PointingHandCursor)
        )
        self.btn_actualizar_drive.clicked.connect(self._actualizar_lista_drive)
        self.btn_actualizar_drive.setVisible(False)
        fila_origen.addWidget(self.btn_actualizar_drive)
        v_origen.addLayout(fila_origen)

        self.lbl_estado_drive = QLabel("")
        self.lbl_estado_drive.setWordWrap(True)
        self.lbl_estado_drive.setVisible(False)
        v_origen.addWidget(self.lbl_estado_drive)

        # ─────────────── Seleccionar respaldo ───────────────
        grupo_respaldo = QGroupBox("Respaldo a restaurar")
        layout.addWidget(grupo_respaldo)

        v_respaldo = QVBoxLayout(grupo_respaldo)

        v_respaldo.addWidget(QLabel("Seleccione un respaldo disponible:"))

        self.combo_respaldos = QComboBox()
        self.combo_respaldos.setStyleSheet(_combo_style())
        self.combo_respaldos.setCursor(
            QCursor(Qt.CursorShape.PointingHandCursor)
        )
        self.combo_respaldos.currentIndexChanged.connect(
            self._actualizar_info_respaldo
        )
        v_respaldo.addWidget(self.combo_respaldos)

        self.lbl_info_respaldo = QLabel("")
        self.lbl_info_respaldo.setWordWrap(True)
        v_respaldo.addWidget(self.lbl_info_respaldo)

        # ─────────────── Tipo de restauración ───────────────
        grupo_tipo = QGroupBox("Tipo de restauración")
        layout.addWidget(grupo_tipo)

        v_tipo = QVBoxLayout(grupo_tipo)

        self.radio_automatica = QRadioButton(
            "Automática — Restaurar todas las bases del respaldo seleccionado"
        )
        self.radio_automatica.setChecked(True)
        v_tipo.addWidget(self.radio_automatica)

        self.radio_manual = QRadioButton(
            "Manual — Seleccionar las bases a restaurar"
        )
        self.radio_manual.toggled.connect(self._cambiar_modo)
        v_tipo.addWidget(self.radio_manual)

        # ─────────────── Bases (modo manual) ───────────────
        self.grupo_bases = QGroupBox("Bases a restaurar")
        layout.addWidget(self.grupo_bases)

        self.grid_bases = QGridLayout()
        self.grupo_bases.setLayout(self.grid_bases)

        self.checkboxes_bases = {}
        self.grupo_bases.setVisible(False)

        # ─────────────── Botones ───────────────
        fila_botones = QHBoxLayout()

        self.btn_continuar = QPushButton("Continuar")
        self.btn_continuar.setStyleSheet(_push_style())
        self.btn_continuar.setCursor(
            QCursor(Qt.CursorShape.PointingHandCursor)
        )
        self.btn_continuar.clicked.connect(self._on_continuar)
        fila_botones.addWidget(self.btn_continuar)

        fila_botones.addStretch(1)

        self.btn_cerrar = QPushButton("Cerrar")
        self.btn_cerrar.setStyleSheet(_push_style())
        self.btn_cerrar.setCursor(
            QCursor(Qt.CursorShape.PointingHandCursor)
        )
        self.btn_cerrar.clicked.connect(self.accept)
        fila_botones.addWidget(self.btn_cerrar)

        layout.addLayout(fila_botones)

        # ─────────────── Estado inicial ───────────────
        self._cargar_respaldos()

    # ─────────────── Métodos internos ───────────────

    def _cambiar_origen(self):
        """Alterna entre respaldo local y Google Drive."""
        self._origen = "drive" if self.radio_drive.isChecked() else "local"
        self.btn_actualizar_drive.setVisible(self._origen == "drive")
        self.lbl_estado_drive.setVisible(self._origen == "drive")
        self._limpiar_temp_drive()
        self.combo_respaldos.blockSignals(True)
        self.combo_respaldos.clear()
        self.combo_respaldos.blockSignals(False)
        self.checkboxes_bases.clear()
        while self.grid_bases.count():
            item = self.grid_bases.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        if self._origen == "local":
            self.lbl_estado_drive.setText("")
            self._cargar_respaldos()
        else:
            self.lbl_info_respaldo.setText(
                "Pulse «Actualizar lista de Drive» para ver los respaldos remotos."
            )
            self.lbl_estado_drive.setText("")
            self.btn_continuar.setEnabled(False)

    def _cargar_respaldos(self):
        """Carga la lista de respaldos disponibles en el combo."""
        respaldos = listar_respaldos()

        if not respaldos:
            self.lbl_info_respaldo.setText(
                "No hay respaldos disponibles para restaurar."
            )
            self.btn_continuar.setEnabled(False)
            return

        self.combo_respaldos.addItems(respaldos)
        self._actualizar_info_respaldo()

    def _actualizar_info_respaldo(self):
        """Actualiza la info del respaldo seleccionado y las checkboxes."""
        nombre = self.combo_respaldos.currentText()

        if not nombre:
            self.lbl_info_respaldo.setText("")
            return

        if self._origen == "drive":
            item = self._drive_items.get(nombre, {})
            modificado = item.get("modifiedTime", "")
            # Si había una descarga validada de otro respaldo, invalidarla.
            if self._drive_temp is not None:
                self._limpiar_temp_drive()
                self._crear_checkboxes([])
                self.grupo_bases.setVisible(False)
            self.lbl_info_respaldo.setText(
                f"Fecha (Drive): {modificado}\n"
                "Al continuar se descargará a un temporal y se validará "
                "(manifiesto, hashes e integridad) antes de restaurar."
            )
            return

        ruta = os.path.join(obtener_ruta_backups(), nombre)
        bases = bases_en_respaldo(ruta)

        # Extraer fecha del nombre del backup
        fecha = nombre.replace("backup_", "").replace("_", " ", 1)
        # Formato legible: YYYYMMDD HH:MM:SS → DD/MM/YYYY HH:MM
        try:
            partes = nombre.split("_")
            fecha_str = f"{partes[1][:4]}-{partes[1][4:6]}-{partes[1][6:8]} {partes[2][:2]}:{partes[2][2:4]}:{partes[2][4:6]}"
        except (IndexError, ValueError):
            fecha_str = nombre

        self.lbl_info_respaldo.setText(
            f"Fecha: {fecha_str}\n"
            f"Base(s) disponible(s): {len(bases)}\n"
            f"Bases: {', '.join(bases)}"
        )

        self._crear_checkboxes(bases)

    def _crear_checkboxes(self, bases):
        """Crea checkboxes para cada base disponible."""
        # Limpiar widgets previos
        while self.grid_bases.count():
            item = self.grid_bases.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        self.checkboxes_bases.clear()

        for i, base in enumerate(bases):
            chk = QCheckBox(base.replace(".db", ""))
            self.checkboxes_bases[base] = chk
            row = i // 3
            col = i % 3
            self.grid_bases.addWidget(chk, row, col)

    def _cambiar_modo(self, checked):
        """Muestra u oculta las checkboxes según el modo."""
        self.grupo_bases.setVisible(checked)
        if not checked:
            for chk in self.checkboxes_bases.values():
                chk.setChecked(False)

    def _obtener_bases_seleccionadas(self):
        """Devuelve los nombres de archivo de las bases seleccionadas."""
        seleccionadas = []
        for base, chk in self.checkboxes_bases.items():
            if chk.isChecked():
                seleccionadas.append(base)
        return seleccionadas
    def _actualizar_lista_drive(self):
        """Trae el listado remoto en un worker (usa IDs, no solo nombres)."""
        if self._drive_list_worker is not None:
            return
        from controller.workers_backups import DriveListWorker

        self.btn_actualizar_drive.setEnabled(False)
        self.btn_continuar.setEnabled(False)
        self.lbl_estado_drive.setText("Consultando Google Drive...")

        worker = DriveListWorker(factory=self._drive_factory)
        # Sin padre + autodestrucción: cerrar el diálogo en curso no
        # destruye el hilo (ver DialogoBackups._conectar_drive).
        worker.finished.connect(worker.deleteLater)
        self._drive_list_worker = worker
        worker.terminado.connect(self._on_lista_drive_ok)
        worker.fallido.connect(self._on_lista_drive_fail)
        worker.finished.connect(self._on_lista_drive_finished)
        worker.start()

    def _on_lista_drive_finished(self):
        self._drive_list_worker = None
        try:
            self.btn_actualizar_drive.setEnabled(True)
        except Exception:
            pass

    def _on_lista_drive_ok(self, items):
        try:
            self._drive_items = {it.get("name"): it for it in items}
            self.combo_respaldos.blockSignals(True)
            self.combo_respaldos.clear()
            self.combo_respaldos.addItems(sorted(self._drive_items))
            self.combo_respaldos.blockSignals(False)
            if self._drive_items:
                self.btn_continuar.setEnabled(True)
                self.lbl_estado_drive.setText(
                    f"Se encontraron {len(self._drive_items)} respaldo(s) en Drive."
                )
                self._actualizar_info_respaldo()
            else:
                self.lbl_estado_drive.setText("No hay respaldos en Google Drive.")
        except Exception:
            pass

    def _on_lista_drive_fail(self, mensaje):
        self.lbl_estado_drive.setText(f"No se pudo listar Drive: {mensaje}")

    def _iniciar_descarga_drive(self, nombre):
        """Descarga + preflight en worker; al terminar sigue el flujo."""
        if self._drive_dl_worker is not None:
            return
        from datetime import datetime as _dt

        from controller.drive_backups import dir_temporal_drive
        from controller.workers_backups import DriveDownloadWorker

        destino = os.path.join(
            dir_temporal_drive(),
            f"{nombre}_{_dt.now().strftime('%Y%m%d_%H%M%S_%f')}",
        )
        self.btn_continuar.setEnabled(False)
        self.lbl_estado_drive.setText(
            "Descargando y validando desde Drive (manifiesto, hashes, integridad)..."
        )

        worker = DriveDownloadWorker(nombre, destino, factory=self._drive_factory)
        # Sin padre + autodestrucción: cerrar el diálogo en curso no
        # destruye el hilo (ver DialogoBackups._conectar_drive).
        worker.finished.connect(worker.deleteLater)
        self._drive_dl_worker = worker
        worker.terminado.connect(self._on_drive_descargado)
        worker.fallido.connect(self._on_drive_descarga_fallo)
        worker.finished.connect(self._on_drive_dl_finished)
        worker.start()

    def _on_drive_dl_finished(self):
        self._drive_dl_worker = None

    def _on_drive_descargado(self, ruta_temp):
        """Temporal validado: en auto restaura ya; en manual pide selección."""
        try:
            from controller.drive_backups import NOMBRE_MANIFIESTO
            import json as _json

            with open(os.path.join(ruta_temp, NOMBRE_MANIFIESTO), "r", encoding="utf-8") as f:
                manifiesto = _json.load(f)
            self._drive_temp = ruta_temp
            self._drive_bases = [i["nombre"] for i in manifiesto.get("archivos", [])]
            self.lbl_estado_drive.setText(
                f"Descarga validada: {len(self._drive_bases)} base(s) íntegras."
            )
            if self.radio_automatica.isChecked():
                self._continuar_drive_confirmado()
            else:
                self._crear_checkboxes(self._drive_bases)
                self.grupo_bases.setVisible(True)
                self.lbl_estado_drive.setText(
                    "Descarga validada. Seleccione las bases y pulse "
                    "«Continuar» para restaurar."
                )
                self.btn_continuar.setEnabled(True)
        except Exception as e:
            self._on_drive_descarga_fallo(f"Manifiesto inválido: {e}")

    def _on_drive_descarga_fallo(self, mensaje):
        QMessageBox.critical(
            self,
            "Descarga inválida",
            f"No se puede restaurar desde Drive:\n{mensaje}\n\n"
            "No se tocó ninguna base local.",
        )
        self._limpiar_temp_drive()
        self.lbl_estado_drive.setText(f"Validación fallida: {mensaje}")
        self.btn_continuar.setEnabled(True)

    def _limpiar_temp_drive(self):
        import shutil

        if self._drive_temp:
            try:
                shutil.rmtree(self._drive_temp, ignore_errors=True)
            except Exception:
                pass
        self._drive_temp = None
        self._drive_bases = []

    def reject(self):
        self._limpiar_temp_drive()
        super().reject()

    def closeEvent(self, event):
        self._limpiar_temp_drive()
        super().closeEvent(event)

    def _continuar_drive_confirmado(self):
        """Ya descargado+validado: confirmaciones y restore desde el temporal."""
        if self.radio_automatica.isChecked():
            bases = None
            cantidad = len(self._drive_bases)
        else:
            bases = self._obtener_bases_seleccionadas()
            cantidad = len(bases)
            if cantidad == 0:
                QMessageBox.warning(
                    self,
                    "Sin selección",
                    "Seleccione al menos una base a restaurar.",
                )
                return

        if not self._pedir_doble_confirmacion(cantidad, bases, origen="Google Drive"):
            self._limpiar_temp_drive()
            self.btn_continuar.setEnabled(True)
            return

        ok_total = self._ejecutar_y_reportar(self._drive_temp, bases)
        self._limpiar_temp_drive()
        self.btn_continuar.setEnabled(True)
        if ok_total:
            self.accept()

    def _pedir_doble_confirmacion(self, cantidad, bases_seleccionadas, origen="respaldo"):
        """Confirmación visual + código de superusuario. True si autoriza."""
        if bases_seleccionadas is None:
            texto = (
                f"Se restaurarán TODAS las bases ({cantidad}) desde el "
                f"{origen} seleccionado.\n\n"
                "Los archivos existentes en bases_g serán reescritos.\n"
                "La eliminación de respaldos es manual."
            )
        else:
            lista = "\n".join(f"  • {b.replace('.db','')}" for b in bases_seleccionadas)
            texto = (
                f"Se restaurarán {cantidad} base(s) desde el {origen}:\n\n"
                f"{lista}\n\n"
                "Los archivos existentes en bases_g serán reescritos."
            )

        respuesta = QMessageBox.question(
            self,
            "Confirmación de restauración",
            texto,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if respuesta != QMessageBox.Yes:
            return False

        codigo, ok = QInputDialog.getText(
            self,
            "Código de superusuario",
            "Ingrese el código de superusuario para autorizar la restauración:",
            QLineEdit.Password,
        )
        if not ok:
            return False

        if not validar_codigo_superusuario(codigo):
            QMessageBox.critical(
                self,
                "Código incorrecto",
                "El código ingresado no es válido.\n"
                "La restauración fue cancelada.",
            )
            return False
        return True

    def _ejecutar_y_reportar(self, ruta, bases_seleccionadas):
        """Ejecuta restaurar_bases y reporta total/parcial. True si total."""
        self.btn_continuar.setEnabled(False)
        self.setCursor(Qt.CursorShape.WaitCursor)

        resultado = restaurar_bases(ruta, bases_seleccionadas)

        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.btn_continuar.setEnabled(True)

        restauradas = resultado["restauradas"]
        fallidas = resultado["fallidas"]

        if fallidas:
            QMessageBox.warning(
                self,
                "Restauración parcial",
                f"Restauradas: {len(restauradas)} base(s)\n"
                f"Fallidas:   {len(fallidas)} base(s)\n\n"
                f"No se pudo sobrescribir:\n"
                + "\n".join(f"  • {f}" for f in fallidas)
                + "\n\nEs posible que alguna base esté abierta. "
                  "Cierre los registros y reintente.",
            )
            return False

        QMessageBox.information(
            self,
            "Restauración completada",
            f"Se restauraron {len(restauradas)} base(s) correctamente.",
        )
        return True

    def _on_continuar(self):
        """Flujo: selección → (descarga+preflight si Drive) → doble confirmación → restauración."""
        # ──── Origen Google Drive ────
        if self._origen == "drive":
            nombre = self.combo_respaldos.currentText()
            if not nombre:
                QMessageBox.warning(
                    self,
                    "Sin respaldo",
                    "Actualice la lista de Drive y seleccione un respaldo.",
                )
                return
            # Segunda pulsación en modo manual: ya descargado, ir a confirmar.
            if self._drive_temp is not None:
                self._continuar_drive_confirmado()
                return
            self._iniciar_descarga_drive(nombre)
            return

        # ──── Origen local (flujo original) ────
        nombre = self.combo_respaldos.currentText()

        if not nombre:
            QMessageBox.warning(
                self,
                "Sin respaldo",
                "No hay respaldos disponibles para restaurar.",
            )
            return

        ruta = os.path.join(obtener_ruta_backups(), nombre)

        # Determinar qué bases restaurar
        if self.radio_automatica.isChecked():
            bases_seleccionadas = None  # todas
            cantidad = len(bases_en_respaldo(ruta))
        else:
            bases_seleccionadas = self._obtener_bases_seleccionadas()
            cantidad = len(bases_seleccionadas)

            if cantidad == 0:
                QMessageBox.warning(
                    self,
                    "Sin selección",
                    "Seleccione al menos una base a restaurar.",
                )
                return

        if not self._pedir_doble_confirmacion(cantidad, bases_seleccionadas):
            return

        if self._ejecutar_y_reportar(ruta, bases_seleccionadas):
            self.accept()