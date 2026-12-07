"""Ventana independiente de consulta de auditoría de actividad."""
from __future__ import annotations

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QDateEdit, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
)


class DialogoAuditoriaActividad(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Auditoría de actividad")
        self.resize(1050, 650)
        self.setMinimumSize(800, 500)

        layout = QVBoxLayout(self)
        filtros = QHBoxLayout()

        self.desde = QDateEdit()
        self.desde.setCalendarPopup(True)
        self.desde.setDisplayFormat("dd/MM/yyyy")
        self.desde.setDate(QDate(2000, 1, 1))
        self.hasta = QDateEdit()
        self.hasta.setCalendarPopup(True)
        self.hasta.setDisplayFormat("dd/MM/yyyy")
        self.hasta.setDate(QDate.currentDate())
        self.usuario = QLineEdit()
        self.usuario.setPlaceholderText("Usuario")
        self.accion = QLineEdit()
        self.accion.setPlaceholderText("Actividad")
        self.base = QLineEdit()
        self.base.setPlaceholderText("Base")

        for etiqueta, widget in (
            ("Desde:", self.desde), ("Hasta:", self.hasta),
            ("Usuario:", self.usuario), ("Actividad:", self.accion),
            ("Base:", self.base),
        ):
            filtros.addWidget(QLabel(etiqueta))
            filtros.addWidget(widget)

        self.consultar = QPushButton("Consultar")
        self.consultar.clicked.connect(self.consultar_eventos)
        self.exportar = QPushButton("Exportar a Excel")
        self.exportar.clicked.connect(self.exportar_eventos)
        filtros.addWidget(self.consultar)
        filtros.addWidget(self.exportar)
        layout.addLayout(filtros)

        self.resumen = QLabel("Auditoría central almacenada en auditoria_actividad.db")
        layout.addWidget(self.resumen)
        self.tabla = QTableWidget(0, 8)
        self.tabla.setHorizontalHeaderLabels([
            "ID", "Fecha", "Usuario", "Acción", "Origen", "Base",
            "Registro", "Detalle",
        ])
        self.tabla.setAlternatingRowColors(True)
        self.tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.tabla)
        self.filas = []
        self.consultar_eventos()

    def consultar_eventos(self):
        if self.desde.date() > self.hasta.date():
            QMessageBox.warning(
                self, "Rango inválido",
                "La fecha 'Desde' no puede ser posterior a 'Hasta'.",
            )
            return
        try:
            from controller.auditoria_actividad import consultar_eventos
            self.filas = consultar_eventos(
                desde=self.desde.date().toString("yyyy-MM-ddT00:00:00"),
                hasta=self.hasta.date().addDays(1).toString("yyyy-MM-ddT00:00:00"),
                usuario=self.usuario.text().strip() or None,
                accion=self.accion.text().strip() or None,
                base=self.base.text().strip() or None,
            )
        except Exception as exc:
            QMessageBox.critical(self, "Error de auditoría", str(exc))
            return

        columnas = (
            "id", "ocurrido_en", "usuario", "accion",
            "origen", "base", "registro_id", "detalle",
        )
        self.tabla.setRowCount(len(self.filas))
        for fila_indice, fila in enumerate(self.filas):
            for columna_indice, nombre in enumerate(columnas):
                item = QTableWidgetItem(str(fila.get(nombre) or ""))
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
                )
                self.tabla.setItem(fila_indice, columna_indice, item)
        self.tabla.resizeColumnsToContents()
        self.resumen.setText(
            f"Eventos encontrados: {len(self.filas)}"
            " | Base: auditoria_actividad.db"
        )

    def exportar_eventos(self):
        if not self.filas:
            self.consultar_eventos()
        if not self.filas:
            return
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Exportar auditoría de actividad",
            "auditoria_actividad.xlsx", "Excel (*.xlsx)",
        )
        if not ruta:
            return
        if not ruta.lower().endswith(".xlsx"):
            ruta += ".xlsx"
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font

            wb = Workbook()
            ws = wb.active
            ws.title = "Auditoría actividad"
            cabeceras = [
                "ID", "Fecha", "Usuario", "Acción",
                "Origen", "Base", "Registro", "Detalle",
            ]
            ws.append(cabeceras)
            for celda in ws[1]:
                celda.font = Font(bold=True)
            for fila in self.filas:
                ws.append([
                    fila.get("id"), fila.get("ocurrido_en"),
                    fila.get("usuario"), fila.get("accion"),
                    fila.get("origen"), fila.get("base"),
                    fila.get("registro_id"), fila.get("detalle"),
                ])
            ws.freeze_panes = "A2"
            wb.save(ruta)
            try:
                from controller.auditoria_actividad import registrar_evento
                registrar_evento(
                    "EXPORTACION_AUDITORIA_ACTIVIDAD",
                    origen="auditoria_actividad",
                    detalle=f"formato=xlsx; filas={len(self.filas)}",
                )
            except Exception:
                pass
            QMessageBox.information(
                self, "Exportación exitosa",
                f"Auditoría exportada a:\n{ruta}",
            )
        except Exception as exc:
            QMessageBox.critical(
                self, "Error al exportar auditoría", str(exc)
            )
