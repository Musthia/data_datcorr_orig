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

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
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

    # ------------------------------------------------------------------
    # Acciones
    # ------------------------------------------------------------------
    def _respaldar_manual(self):
        self.btn_respaldar.setEnabled(False)
        self.lbl_estado.setText("Realizando respaldo...")

        info = self.gestor.realizar_backup()

        self.btn_respaldar.setEnabled(True)

        if info:
            self._actualizar_estado()
            self.lbl_estado.setText(
                f"Respaldo completado: {info['bases']} base(s) respaldada(s)."
            )
        else:
            self.lbl_estado.setText("El respaldo no se pudo completar.")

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