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
    """

    def __init__(self, parent=None):
        super().__init__(parent)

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

    def _on_continuar(self):
        """Flujo: selección → doble confirmación → restauración."""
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

        # ──── Confirmación 1: ¿Está seguro? ────
        if bases_seleccionadas is None:
            texto = (
                f"Se restaurarán TODAS las bases ({cantidad}) desde el "
                f"respaldo seleccionado.\n\n"
                "Los archivos existentes en bases_g serán reescritos.\n"
                "La eliminación de respaldos es manual."
            )
        else:
            lista = "\n".join(f"  • {b.replace('.db','')}" for b in bases_seleccionadas)
            texto = (
                f"Se restaurarán {cantidad} base(s):\n\n"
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
            return

        # ──── Confirmación 2: código de superusuario ────
        codigo, ok = QInputDialog.getText(
            self,
            "Código de superusuario",
            "Ingrese el código de superusuario para autorizar la restauración:",
            QLineEdit.Password,
        )

        if not ok:
            return

        if not validar_codigo_superusuario(codigo):
            QMessageBox.critical(
                self,
                "Código incorrecto",
                "El código ingresado no es válido.\n"
                "La restauración fue cancelada.",
            )
            return

        # ──── Ejecutar restauración ────
        self.btn_continuar.setEnabled(False)
        self.setCursor(Qt.CursorShape.WaitCursor)

        resultado = restaurar_bases(ruta, bases_seleccionadas)

        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.btn_continuar.setEnabled(True)

        # ──── Resultado ────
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
        else:
            QMessageBox.information(
                self,
                "Restauración completada",
                f"Se restauraron {len(restauradas)} base(s) correctamente.",
            )
            self.accept()