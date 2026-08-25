
¡Excelente elección! Un Frame Colapsable Animado mantendrá la interfaz de tu aplicación con un aspecto limpio, profesional y moderno, sin alterar drásticamente lo que ya diseñaste en Qt Designer.
Para lograrlo de la manera más limpia en tu código actual de PySide6, crearemos un widget personalizado llamado WidgetColapsable. Este actuará como el contenedor de tus 5 botones de uso periódico y se encargará de animar su tamaño vertical (alto) de forma fluida de 0 a su tamaño máximo al hacer clic en un botón de expansión.
A continuación, tienes la solución paso a paso implementada directamente sobre tu estructura actual:

## 1. El código del Contenedor Animado

Agrega esta clase en la parte superior de tu archivo principal (o en un archivo utilitario si lo prefieres), justo antes de la definición de VentanaPrincipal:

from PySide6.QtCore import QPropertyAnimation, QEasingCurve, QParallelAnimationGroup
class WidgetColapsable(QWidget):
    """
    Contenedor personalizado que expande y colapsa su contenido
    mediante una animación fluida de su propiedad 'maximumHeight'.
    """
    def __init__(self, titulo="Opciones Periódicas", parent=None):
        super().__init__(parent)

        # Layout principal vertical
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(5)

        # Botón disparador (El que hace el clic)
        self.toggle_button = QPushButton(f"▼ {titulo}")
        self.toggle_button.setCheckable(True)
        self.toggle_button.setChecked(False)
        self.toggle_button.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        # Contenedor interno para los botones reales
        self.content_area = QWidget()
        self.content_layout = QVBoxLayout(self.content_area)
        self.content_layout.setContentsMargins(5, 5, 5, 5)
        self.content_layout.setSpacing(6)

        # Añadir al layout principal
        self.main_layout.addWidget(self.toggle_button)
        self.main_layout.addWidget(self.content_area)

        # Animación
        self.toggle_animation = QPropertyAnimation(self, b"maximumHeight")
        self.toggle_animation.setDuration(300) # Duración en milisegundos
        self.toggle_animation.setEasingCurve(QEasingCurve.InOutQuad)

        # Conectar la señal de clic
        self.toggle_button.toggled.connect(self.operar_animacion)

        # Estado inicial: Colapsado (Oculto)
        self.content_area.setMaximumHeight(0)
        self.content_area.setVisible(False)
        self.setMaximumHeight(self.toggle_button.sizeHint().height())

    def agregar_widget(self, widget):
        """Método para meter tus botones de PySide6 aquí dentro"""
        self.content_layout.addWidget(widget)

    def operar_animacion(self, expandido):
        # Cambiar flecha del botón
        self.toggle_button.setText(f"▲ Opciones Periódicas" if expandido else f"▼ Opciones Periódicas")

        # Calcular alturas de destino
        alto_boton = self.toggle_button.sizeHint().height()
        alto_contenido = self.content_layout.sizeHint().height()

        alto_inicio = self.height()
        alto_fin = alto_boton + (alto_contenido if expandido else 0)

        if expandido:
            self.content_area.setVisible(True)
            self.content_area.setMaximumHeight(alto_contenido)

        self.toggle_animation.setStartValue(alto_inicio)
        self.toggle_animation.setEndValue(alto_fin)

        # Al terminar de ocultar, desactivar visibilidad para que no robe focus/eventos
        if not expandido:
            self.toggle_animation.finished.connect(lambda: self.content_area.setVisible(False))
        else:
            try: self.toggle_animation.finished.disconnect()
            except RuntimeError: pass

        self.toggle_animation.start()

---

## 2. Integración en tu VentanaPrincipal

Ahora, dentro del método __init__ de tu clase VentanaPrincipal, localizaremos la sección donde configuras tus botones (self.ui.pushButton_respaldar_bases, etc.).
Modificaremos esa sección para extraer los botones que deseas ocultar, meterlos al contenedor animado y posicionar el contenedor en el Frame que ya tienes diseñado en Qt Designer.
Busca en tu archivo la sección donde estilizas los botones y reemplázala o compleméntala con lo siguiente:

        # ==========================================
        # Configuración de Botones y Contenedor Animado
        # ==========================================

        # 1. Tus 2 botones de uso cotidiano se quedan visibles normalmente:
        self.ui.pushButton_consulta_bases.setStyleSheet(style_pushbutton_dark()) # Cotidiano 1
        self.ui.pushButton_exportar_a_excel.setStyleSheet(style_pushbutton_dark()) # Cotidiano 2

        # 2. Creamos la instancia del Frame Colapsable Animado
        self.seccion_periodica = WidgetColapsable(titulo="Herramientas Avanzadas", parent=self)

        # Estilo rápido para el botón del colapsable para que combine con tus estilos oscuros
        self.seccion_periodica.toggle_button.setStyleSheet(style_pushbutton_dark())

        # 3. Agrupamos y movemos los botones PERIÓDICOS dentro del colapsable
        # (Esto los remueve automáticamente de su layout original en el UI)
        self.seccion_periodica.agregar_widget(self.ui.pushButton_respaldar_bases)
        self.seccion_periodica.agregar_widget(self.ui.pushButton_restaurar_bases)
        self.seccion_periodica.agregar_widget(self.ui.pushButton_estadisticas)
        # Puedes seguir usando .agregar_widget() si sigues creando más botones periódicos de forma dinámica o desde el UI...

        # 4. Inyectamos el Frame Colapsable dentro del Frame Contenedor de Qt Designer
        # NOTA: Reemplaza 'frame_botones_contenedor' por el nombre del objeto QFrame/QWidget
        # que creaste en Qt Designer para albergar este grupo de botones.
        if hasattr(self.ui, "frame_botones_contenedor"):
            # Si tu frame ya tiene un layout asignado en Qt Designer, lo añadimos ahí:
            if self.ui.frame_botones_contenedor.layout():
                self.ui.frame_botones_contenedor.layout().addWidget(self.seccion_periodica)
            else:
                # Si no tiene layout, le creamos uno dinámico
                layout_frame = QVBoxLayout(self.ui.frame_botones_contenedor)
                layout_frame.setContentsMargins(0, 0, 0, 0)
                layout_frame.addWidget(self.seccion_periodica)

## 💡 ¿Por qué funciona también este enfoque?

* No rompe tus conexiones: Todas las líneas de código que ya escribiste abajo de tu archivo (como self.ui.pushButton_respaldar_bases.clicked.connect(...)) seguirán funcionando exactamente igual. PySide6 permite cambiar un botón de un Layout a otro sin romper sus señales ni sus configuraciones previas.
* Ahorro extremo de espacio: Mientras no se presione el botón ▼ Herramientas Avanzadas, los 5 botones adicionales estarán comprimidos consumiendo únicamente el alto exacto de una sola línea de botón.

¿Pudiste identificar cómo se llama tu QFrame contenedor en el Object Inspector de Qt Designer para reemplazar el nombre en el paso 4?
