# ui/fondo_matrix.py
"""
Efecto Matrix para fondo animado.
Lluvia de caracteres verdes estilo Matrix.
"""

from PySide6.QtWidgets import QWidget
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QPainter, QColor, QFont, QPen
import random

# Caracteres Matrix: katakana + latin + números
_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜﾝ0123456789"

COLORS_DARK = {
    "bg": QColor(0, 0, 0, 0),
    "head": QColor(180, 255, 180, 200),
    "mid": QColor(0, 255, 70, 55),
    "tail": QColor(0, 140, 0, 18),
}

COLORS_LIGHT = {
    # En claro, verde más oscuro y menos brillante para contraste
    "bg": QColor(230, 230, 220, 12),
    "head": QColor(0, 100, 0, 170),
    "mid": QColor(0, 130, 30, 45),
    "tail": QColor(0, 100, 0, 14),
}


class FondoMatrix(QWidget):
    """Lluvia Matrix. No intercepta eventos."""

    def __init__(self, parent=None, light=False):
        super().__init__(parent)
        self._light = light
        self._colors = COLORS_LIGHT if light else COLORS_DARK

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self._font = QFont("Consolas", 9)
        self._font.setStyleHint(QFont.StyleHint.Monospace)
        self._font.setWeight(QFont.Weight.Bold)

        # Columnas de lluvia: cada una es una lista de caracteres con posición
        self._columns = []
        self._col_width = 14
        self._col_count = 40

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._avanzar)
        self._timer.start(85)

        if parent:
            parent.installEventFilter(self)
            self._recalcular_columnas()

    def setLight(self, light: bool):
        self._light = light
        self._colors = COLORS_LIGHT if light else COLORS_DARK
        self.update()

    def _recalcular_columnas(self):
        w = self.width() if self.width() > 0 else 800
        self._col_count = max(12, w // self._col_width)
        # Inicializar columnas con posiciones aleatorias
        self._columns = []
        for i in range(self._col_count):
            length = random.randint(8, 22)
            y = random.randint(-300, 100)
            speed = random.uniform(2.0, 5.5)
            chars = [random.choice(_CHARS) for _ in range(length)]
            self._columns.append({"y": y, "speed": speed, "chars": chars, "len": length})

    def _avanzar(self):
        h = self.height()
        for col in self._columns:
            col["y"] += col["speed"]
            # Cambiar aleatoriamente algunos caracteres para parpadeo
            if random.random() < 0.12:
                idx = random.randrange(len(col["chars"]))
                col["chars"][idx] = random.choice(_CHARS)
            # Reiniciar cuando sale por abajo
            if col["y"] - col["len"] * 14 > h:
                col["y"] = random.randint(-120, -20)
                col["len"] = random.randint(8, 22)
                col["chars"] = [random.choice(_CHARS) for _ in range(col["len"])]
                col["speed"] = random.uniform(2.0, 5.5)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), self._colors["bg"])
        painter.setFont(self._font)
        fm = painter.fontMetrics()
        col_w = self._col_width

        for idx, col in enumerate(self._columns):
            x = idx * col_w + 6
            base_y = int(col["y"])
            for j, ch in enumerate(col["chars"]):
                y = base_y - j * 14
                if y < -14 or y > self.height():
                    continue
                # Degradado: cabeza brillante, cola desvanecida
                if j == 0:
                    colr = self._colors["head"]
                elif j < 3:
                    colr = self._colors["mid"]
                else:
                    colr = self._colors["tail"]
                painter.setPen(QPen(colr))
                painter.drawText(x, y, ch)

    def eventFilter(self, obj, event):
        if event.type() == event.Type.Resize:
            self.resize(obj.size())
            self._recalcular_columnas()
            self.update()
        return False


def aplicar_fondo_matrix(widget, light=None):
    if widget is None:
        return None
    if light is None:
        try:
            from ui.theme import _obtener_tema
            light = _obtener_tema() == "light"
        except Exception:
            light = False
    for child in widget.findChildren(FondoMatrix):
        child.setLight(light)
        return child
    fondo = FondoMatrix(widget, light=light)
    fondo.setGeometry(widget.rect())
    fondo.lower()
    fondo.show()
    try:
        widget.resizeEvent = lambda e, orig=widget.resizeEvent, f=fondo: (orig(e) if callable(orig) else None, f.resize(widget.size()))
    except Exception:
        pass
    return fondo
