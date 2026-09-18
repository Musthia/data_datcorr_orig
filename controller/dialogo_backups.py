# controller/dialogo_backups.py
"""
Diálogo para gestionar los respaldos de las bases de datos:

    * Realizar un respaldo manual en cualquier momento.
    * Activar / desactivar el respaldo periódico automático.
    * Configurar cada cuántos días reales se realiza el respaldo automático
      (por defecto 3, contando desde el primer respaldo realizado).
    * Ver la información del último respaldo y del próximo programado.

Todos los respaldos se conservan; la eliminación es manual.
"""

import os

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QCursor, QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ui.styles import (
    style_dialog_dark,
    style_dialog_light,
    style_pushbutton_dark,
    style_pushbutton_light,
)
from ui.fondo_manager import aplicar_fondo_efecto_actual

from controller.gestionador_backups import (
    GestorBackups,
    listar_respaldos,
    obtener_ruta_backups,
    obtener_ruta_bases,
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


class DialogoBackups(QDialog):
    """
    Ventana de respaldo de bases de datos.

    Recibe un GestorBackups ya creado por la aplicación principal.
    """

    def __init__(self, gestor, parent=None):
        super().__init__(parent)

        self.gestor = gestor

        self.setWindowTitle("Respaldo de Bases de Datos")
        self.setMinimumWidth(460)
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

        # ---------------- Respaldo manual ----------------
        grupo_manual = QGroupBox("Respaldo manual")
        layout.addWidget(grupo_manual)

        v_manual = QVBoxLayout(grupo_manual)

        lbl_info = QLabel(
            f"Se respaldarán todas las bases de:\n{obtener_ruta_bases()}"
        )
        v_manual.addWidget(lbl_info)

        self.btn_respaldar = QPushButton("Realizar respaldo ahora")
        self.btn_respaldar.setStyleSheet(_push_style())
        self.btn_respaldar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_respaldar.clicked.connect(self._respaldar_manual)
        v_manual.addWidget(self.btn_respaldar)

        self.lbl_ultimo = QLabel("Último respaldo: ---")
        self.lbl_ultimo.setWordWrap(True)
        v_manual.addWidget(self.lbl_ultimo)

        self.lbl_estado = QLabel("")
        self.lbl_estado.setWordWrap(True)
        v_manual.addWidget(self.lbl_estado)

        # ---------------- Respaldo automático ----------------
        grupo_auto = QGroupBox("Respaldo automático periódico")
        layout.addWidget(grupo_auto)

        form = QFormLayout(grupo_auto)

        self.chk_automatico = QCheckBox("Activar respaldo periódico automático")
        self.chk_automatico.toggled.connect(self._cambiar_automatico)
        form.addRow(self.chk_automatico)

        self.spin_periodo = QSpinBox()
        self.spin_periodo.setRange(1, 365)
        self.spin_periodo.setSuffix(" día(s)")
        self.spin_periodo.setValue(self.gestor.periodo_actual())
        self.spin_periodo.valueChanged.connect(self._cambiar_periodo)
        form.addRow("Cada:", self.spin_periodo)

        self.lbl_proximo = QLabel("Próximo respaldo: ---")
        form.addRow(self.lbl_proximo)

        lbl_ayuda = QLabel(
            "El respaldo automático se realiza cada la cantidad de días "
            "indicada, contando días REALES desde el primer respaldo "
            "realizado. Si la aplicación estuvo cerrada y ya venció el "
            "plazo, el respaldo se hace al abrirla de nuevo.\n\n"
            "Todos los respaldos se conservan: la eliminación es manual."
        )
        lbl_ayuda.setWordWrap(True)
        form.addRow(lbl_ayuda)

        # ---------------- Google Drive (Fase 4) ----------------
        grupo_drive = QGroupBox("Google Drive")
        layout.addWidget(grupo_drive)

        v_drive = QVBoxLayout(grupo_drive)

        # Guía rápida: solo visible si Drive aún no está conectado.
        self.lbl_drive_guia = QLabel(
            "Guía rápida para conectar:\n"
            "1) Coloque el archivo credentials.json en la carpeta drive\n"
            "    (al lado del exe o en %LOCALAPPDATA%\\MI APP\\drive).\n"
            "2) Pulse «Conectar Drive».\n"
            "3) Autorice en el navegador con su cuenta de Google.\n"
            "4) Listo: el acceso se guarda solo en este equipo."
        )
        self.lbl_drive_guia.setWordWrap(True)
        v_drive.addWidget(self.lbl_drive_guia)

        fila_conexion = QHBoxLayout()
        self.lbl_drive_estado = QLabel("Drive: no conectado")
        self.lbl_drive_estado.setWordWrap(True)
        fila_conexion.addWidget(self.lbl_drive_estado, 1)

        self.btn_drive_conectar = QPushButton("Conectar Drive")
        self.btn_drive_conectar.setStyleSheet(_push_style())
        self.btn_drive_conectar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_drive_conectar.clicked.connect(self._conectar_drive)
        fila_conexion.addWidget(self.btn_drive_conectar)

        self.btn_drive_desconectar = QPushButton("Desconectar")
        self.btn_drive_desconectar.setStyleSheet(_push_style())
        self.btn_drive_desconectar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_drive_desconectar.clicked.connect(self._desconectar_drive)
        fila_conexion.addWidget(self.btn_drive_desconectar)
        v_drive.addLayout(fila_conexion)

        self.lbl_drive_cuenta = QLabel("Cuenta: ---")
        v_drive.addWidget(self.lbl_drive_cuenta)

        # URL manual: aparece si el navegador no se abrió solo (típico en el exe).
        self.fila_drive_url = QHBoxLayout()
        self.edit_drive_url = QLineEdit()
        self.edit_drive_url.setReadOnly(True)
        self.edit_drive_url.setPlaceholderText("URL de autorización de Google")
        self.fila_drive_url.addWidget(self.edit_drive_url, 1)

        self.btn_drive_abrir_url = QPushButton("Abrir navegador")
        self.btn_drive_abrir_url.setStyleSheet(_push_style())
        self.btn_drive_abrir_url.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_drive_abrir_url.clicked.connect(self._abrir_drive_url)
        self.fila_drive_url.addWidget(self.btn_drive_abrir_url)

        self.btn_drive_copiar_url = QPushButton("Copiar")
        self.btn_drive_copiar_url.setStyleSheet(_push_style())
        self.btn_drive_copiar_url.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_drive_copiar_url.clicked.connect(self._copiar_drive_url)
        self.fila_drive_url.addWidget(self.btn_drive_copiar_url)

        self.contenedor_drive_url = QWidget()
        lay_url = QVBoxLayout(self.contenedor_drive_url)
        lay_url.setContentsMargins(0, 0, 0, 0)
        lbl_url_hint = QLabel(
            "Si el navegador no se abrió solo, abra o copie esta dirección:"
        )
        lbl_url_hint.setWordWrap(True)
        lay_url.addWidget(lbl_url_hint)
        lay_url.addLayout(self.fila_drive_url)
        v_drive.addWidget(self.contenedor_drive_url)
        self._set_drive_url_visible(False)

        self.btn_drive_subir = QPushButton("Subir último respaldo a Drive ahora")
        self.btn_drive_subir.setStyleSheet(_push_style())
        self.btn_drive_subir.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_drive_subir.clicked.connect(self._subir_drive_ahora)
        v_drive.addWidget(self.btn_drive_subir)

        self.bar_drive = QProgressBar()
        self.bar_drive.setRange(0, 1)
        self.bar_drive.setValue(0)
        self.bar_drive.setTextVisible(False)
        self.bar_drive.setVisible(False)
        v_drive.addWidget(self.bar_drive)

        form_drive = QFormLayout()
        self.chk_drive_auto = QCheckBox("Activar subida automática a Drive")
        self.chk_drive_auto.toggled.connect(self._cambiar_drive_auto)
        form_drive.addRow(self.chk_drive_auto)

        self.spin_drive_periodo = QSpinBox()
        self.spin_drive_periodo.setRange(1, 365)
        self.spin_drive_periodo.setSuffix(" día(s)")
        self.spin_drive_periodo.setValue(self.gestor.periodo_drive())
        self.spin_drive_periodo.valueChanged.connect(self._cambiar_drive_periodo)
        form_drive.addRow("Cada:", self.spin_drive_periodo)
        v_drive.addLayout(form_drive)

        self.lbl_drive_ultimo = QLabel("Último envío: ---")
        self.lbl_drive_ultimo.setWordWrap(True)
        v_drive.addWidget(self.lbl_drive_ultimo)

        self.lbl_drive_proximo = QLabel("Próximo envío: ---")
        v_drive.addWidget(self.lbl_drive_proximo)

        self.lbl_drive_error = QLabel("")
        self.lbl_drive_error.setWordWrap(True)
        v_drive.addWidget(self.lbl_drive_error)

        # ---------------- Botones ----------------
        fila_botones = QHBoxLayout()

        self.btn_abrir_carpeta = QPushButton("Abrir carpeta de respaldos")
        self.btn_abrir_carpeta.setStyleSheet(_push_style())
        self.btn_abrir_carpeta.clicked.connect(self._abrir_carpeta)
        fila_botones.addWidget(self.btn_abrir_carpeta)

        fila_botones.addStretch(1)

        self.btn_cerrar = QPushButton("Cerrar")
        self.btn_cerrar.setStyleSheet(_push_style())
        self.btn_cerrar.clicked.connect(self.accept)
        fila_botones.addWidget(self.btn_cerrar)

        layout.addLayout(fila_botones)

        # ---------------- Estado inicial ----------------
        self.chk_automatico.blockSignals(True)
        self.chk_automatico.setChecked(self.gestor.respaldo_automatico_activo())
        self.chk_automatico.blockSignals(False)
        self._actualizar_estado()

        # Fase 4: señales async (local + Drive) y estado inicial de Drive.
        # Se desconectan al cerrar para no tocar un diálogo destruido.
        self._senales_conectadas = False
        self._drive_connect_worker = None
        try:
            self.gestor.backup_iniciado.connect(self._on_local_iniciado)
            self.gestor.backup_completado.connect(self._on_local_ok)
            self.gestor.backup_fallido.connect(self._on_local_fail)
            self.gestor.backup_drive_iniciado.connect(self._on_drive_iniciado)
            self.gestor.backup_drive_completado.connect(self._on_drive_ok)
            self.gestor.backup_drive_fallido.connect(self._on_drive_fail)
            self._senales_conectadas = True
        except Exception:
            pass
        self.chk_drive_auto.blockSignals(True)
        self.chk_drive_auto.setChecked(self.gestor.drive_activo())
        self.chk_drive_auto.blockSignals(False)
        self._actualizar_drive_estado()

    def _desconectar_senales(self):
        if not getattr(self, "_senales_conectadas", False):
            return
        self._senales_conectadas = False
        pares = [
            (self.gestor.backup_iniciado, self._on_local_iniciado),
            (self.gestor.backup_completado, self._on_local_ok),
            (self.gestor.backup_fallido, self._on_local_fail),
            (self.gestor.backup_drive_iniciado, self._on_drive_iniciado),
            (self.gestor.backup_drive_completado, self._on_drive_ok),
            (self.gestor.backup_drive_fallido, self._on_drive_fail),
        ]
        for senal, slot in pares:
            try:
                senal.disconnect(slot)
            except Exception:
                pass

    def reject(self):
        self._desconectar_senales()
        super().reject()

    def closeEvent(self, event):
        self._desconectar_senales()
        super().closeEvent(event)

    # ------------------------------------------------------------------
    # Acciones
    # ------------------------------------------------------------------
    def _respaldar_manual(self):
        # Fase 4: respaldo local asíncrono (la UI no se congela).
        self.btn_respaldar.setEnabled(False)
        self.lbl_estado.setText("Realizando respaldo...")

        if not self.gestor.realizar_backup_async():
            self.btn_respaldar.setEnabled(True)
            self.lbl_estado.setText("Ya hay un respaldo en curso...")

    def _on_local_iniciado(self):
        try:
            self.btn_respaldar.setEnabled(False)
            self.lbl_estado.setText("Realizando respaldo...")
        except Exception:
            pass

    def _on_local_ok(self, info):
        try:
            self.btn_respaldar.setEnabled(True)
            self._actualizar_estado()
            self.lbl_estado.setText(
                f"Respaldo completado: {info.get('bases')} base(s) respaldada(s)."
            )
        except Exception:
            pass

    def _on_local_fail(self, mensaje):
        try:
            self.btn_respaldar.setEnabled(True)
            self.lbl_estado.setText(f"El respaldo no se pudo completar: {mensaje}")
        except Exception:
            pass

    def _cambiar_automatico(self, activo):
        if activo:
            self.gestor.iniciar_backup_automatico(self.spin_periodo.value())
            self._actualizar_estado()
            self.lbl_estado.setText(
                f"Respaldo automático activado cada "
                f"{self.spin_periodo.value()} día(s) reales."
            )
        else:
            self.gestor.detener_backup_automatico()
            self._actualizar_estado()
            self.lbl_estado.setText("Respaldo automático desactivado.")

    def _cambiar_periodo(self, dias):
        if self.chk_automatico.isChecked():
            self.gestor.iniciar_backup_automatico(dias)
            self._actualizar_estado()

    def _abrir_carpeta(self):
        ruta = obtener_ruta_backups()
        if not os.path.isdir(ruta):
            os.makedirs(ruta, exist_ok=True)

        if os.name == "nt":
            os.startfile(ruta)  # noqa: S606
        else:
            import subprocess
            subprocess.Popen(["xdg-open", ruta])

    def _actualizar_estado(self):
        ultimo = self.gestor.config.get("ultimo_backup")

        if ultimo:
            self.lbl_ultimo.setText(
                f"Último respaldo: {ultimo['fecha']} "
                f"({ultimo['bases']} base(s))"
            )
        else:
            self.lbl_ultimo.setText("Último respaldo: ---")

        proxima = self.gestor.proxima_fecha_respaldo()
        if proxima is None:
            self.lbl_proximo.setText(
                "Próximo respaldo: --- (se cuenta desde el primer respaldo)"
            )
        else:
            self.lbl_proximo.setText(
                f"Próximo respaldo: {proxima.strftime('%d/%m/%Y %H:%M')}"
            )

        cantidad = len(listar_respaldos())
        self.lbl_estado.setText(
            f"Carpeta de respaldos: {obtener_ruta_backups()}\n"
            f"Respaldo(s) existente(s): {cantidad}"
        )

    # ------------------------------------------------------------------
    # Google Drive (Fase 4)
    # ------------------------------------------------------------------
    def _conectar_drive(self):
        if getattr(self, "_drive_connect_worker", None) is not None:
            return
        from controller.workers_backups import DriveConnectWorker

        self.btn_drive_conectar.setEnabled(False)
        self.lbl_drive_estado.setText("Drive: conectando (puede abrir el navegador)...")

        worker = DriveConnectWorker()
        # Sin padre: si el diálogo se cierra con el flujo OAuth en curso,
        # el worker sobrevive (sus señales a slots muertos se desconectan
        # solas) y se autodestruye al terminar. Con padre colgaba del
        # diálogo y Qt lo destruía con el hilo aún corriendo.
        worker.finished.connect(worker.deleteLater)
        self._drive_connect_worker = worker
        worker.terminado.connect(self._on_connect_ok)
        worker.fallido.connect(self._on_connect_fail)
        worker.finished.connect(self._on_connect_finished)
        try:
            worker.url_lista.connect(self._on_drive_url)
        except Exception:
            pass
        worker.start()

    def _on_connect_finished(self):
        self._drive_connect_worker = None
        try:
            self.btn_drive_conectar.setEnabled(True)
        except Exception:
            pass

    def _on_connect_ok(self, email):
        try:
            self.gestor.set_drive_cuenta(email)
        except Exception:
            pass
        self._set_drive_url_visible(False)
        self._actualizar_drive_estado()
        self.lbl_drive_error.setText("")

    def _on_connect_fail(self, mensaje):
        self.lbl_drive_estado.setText("Drive: no conectado")
        self._set_drive_url_visible(False)
        self.lbl_drive_error.setText(f"No se pudo conectar: {mensaje}")

    def _set_drive_url_visible(self, visible):
        try:
            self.contenedor_drive_url.setVisible(bool(visible))
            if not visible:
                self.edit_drive_url.clear()
        except Exception:
            pass

    def _on_drive_url(self, url):
        """Muestra la URL de autorización por si el navegador no se abrió solo."""
        try:
            if url:
                self.edit_drive_url.setText(url)
                self._set_drive_url_visible(True)
        except Exception:
            pass

    def _abrir_drive_url(self):
        try:
            url = self.edit_drive_url.text().strip()
            if url:
                QDesktopServices.openUrl(QUrl(url))
        except Exception:
            pass

    def _copiar_drive_url(self):
        try:
            from PySide6.QtWidgets import QApplication
            QApplication.clipboard().setText(self.edit_drive_url.text().strip())
            self.lbl_drive_error.setText("Dirección copiada al portapapeles.")
        except Exception:
            pass

    def _desconectar_drive(self):
        try:
            from controller.drive_backups import DriveBackupService
            DriveBackupService().desconectar()
        except Exception:
            pass
        try:
            self.gestor.set_drive_cuenta(None)
        except Exception:
            pass
        self._set_drive_url_visible(False)
        self._actualizar_drive_estado()
        self.lbl_drive_error.setText("Cuenta desvinculada en este equipo.")

    def _subir_drive_ahora(self):
        self.lbl_drive_error.setText("")
        if not self.gestor.subir_ultimo_a_drive_async(manual=True):
            if getattr(self.gestor, "_subida_drive_en_curso", False):
                self.lbl_drive_error.setText("Ya hay una subida a Drive en curso...")
            else:
                self.lbl_drive_error.setText(
                    "No hay respaldo local para subir. Realice un respaldo primero."
                )

    def _on_drive_iniciado(self):
        try:
            self.btn_drive_subir.setEnabled(False)
            self.bar_drive.setRange(0, 0)
            self.bar_drive.setVisible(True)
            self.lbl_drive_error.setText("Subiendo a Drive...")
        except Exception:
            pass

    def _on_drive_ok(self, resultado):
        try:
            self.btn_drive_subir.setEnabled(True)
            self.bar_drive.setRange(0, 1)
            self.bar_drive.setValue(1)
            self.bar_drive.setVisible(False)
            self._actualizar_drive_estado()
            self.lbl_drive_error.setText(
                f"Subida completa: {resultado.get('nombre')} "
                f"({len(resultado.get('archivos', []))} base(s))."
            )
        except Exception:
            pass

    def _on_drive_fail(self, mensaje):
        try:
            self.btn_drive_subir.setEnabled(True)
            self.bar_drive.setRange(0, 1)
            self.bar_drive.setValue(0)
            self.bar_drive.setVisible(False)
            self.lbl_drive_error.setText(f"Subida a Drive fallida: {mensaje}")
        except Exception:
            pass

    def _cambiar_drive_auto(self, activo):
        try:
            self.gestor.set_drive_activo(activo)
        except Exception:
            pass
        self._actualizar_drive_estado()
        if activo:
            self.lbl_drive_error.setText(
                f"Subida automática a Drive cada {self.spin_drive_periodo.value()} día(s)."
            )
        else:
            self.lbl_drive_error.setText("Subida automática a Drive desactivada.")

    def _cambiar_drive_periodo(self, dias):
        if self.chk_drive_auto.isChecked():
            try:
                self.gestor.set_periodo_drive(dias)
            except Exception:
                pass
            self._actualizar_drive_estado()

    def _actualizar_drive_estado(self):
        try:
            cuenta = self.gestor.drive_cuenta()
        except Exception:
            cuenta = None
        if cuenta:
            self.lbl_drive_estado.setText("Drive: conectado")
            self.lbl_drive_cuenta.setText(f"Cuenta: {cuenta}")
            self.lbl_drive_guia.setVisible(False)
        else:
            self.lbl_drive_estado.setText("Drive: no conectado")
            self.lbl_drive_cuenta.setText("Cuenta: ---")
            self.lbl_drive_guia.setVisible(True)

        try:
            ultimo = (self.gestor.config.get("drive") or {}).get("ultimo_backup_drive")
        except Exception:
            ultimo = None
        if ultimo:
            self.lbl_drive_ultimo.setText(
                f"Último envío: {ultimo.get('fecha')} ({ultimo.get('nombre')})"
            )
        else:
            self.lbl_drive_ultimo.setText("Último envío: ---")

        try:
            proxima = self.gestor.proxima_fecha_drive()
        except Exception:
            proxima = None
        if proxima is None:
            self.lbl_drive_proximo.setText("Próximo envío: ---")
        else:
            self.lbl_drive_proximo.setText(
                f"Próximo envío: {proxima.strftime('%d/%m/%Y %H:%M')}"
            )