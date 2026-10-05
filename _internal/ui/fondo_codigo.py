# ui/fondo_codigo.py
"""
Efecto de fondo 'escribiendo código' para todas las ventanas y listas.
Fondo animado tipo typewriter con sintaxis Python/SQL, semitransparente.
"""

from PySide6.QtWidgets import QWidget
from PySide6.QtCore import QTimer, Qt, QRect
from PySide6.QtGui import QPainter, QColor, QFont, QPen

# Fragmentos de código que se van escribiendo - más denso y visible
_SNIPPETS = [
    "def guardar_registro(self):",
    "    datos = {c: line.text() for c in campos}",
    "    id = self.dao.insertar(**datos)",
    "    self.modelo.appendRow([QStandardItem(v)])",
    "    # TODO: validar campos habilitados",
    "    if not any(v for v in datos.values()): return",
    "",
    "SELECT * FROM Datcorr_database",
    "WHERE caja = ? AND estado = ?",
    "ORDER BY registro DESC LIMIT 100",
    "/* 22.486 registros • IPS */",
    "",
    "class Plantilla(QWidget):",
    "    def __init__(self, base_actual):",
    "        self.dao = DatcorrDAO(ruta_db)",
    "        self._init_autocompletado()",
    "        aplicar_fondo_codigo(self)",
    "",
    "for campo in campos_habilitados:",
    "    le = getattr(self.ui, f'line_{campo}')",
    "    le.setEnabled(campo in habilitados)",
    "    le.setStyleSheet('border: 1px solid #3daee9')",
    "",
    "with sqlite3.connect(ruta_db) as conn:",
    "    conn.execute('INSERT INTO Datcorr_database VALUES (?,?,?,?,?)', datos)",
    "    conn.commit()  # 0.42s • 17182 lotes",
]

COLORS_DARK = {
    "bg": QColor(0, 0, 0, 0),
    "keyword": QColor(86, 156, 214, 42),
    "string": QColor(206, 145, 120, 40),
    "comment": QColor(106, 153, 85, 38),
    "plain": QColor(212, 212, 212, 32),
    "cursor": QColor(61, 174, 233, 110),
}

COLORS_LIGHT = {
    "bg": QColor(210, 215, 220, 14),
    "keyword": QColor(41, 121, 185, 52),
    "string": QColor(163, 21, 21, 46),
    "comment": QColor(106, 153, 85, 42),
    "plain": QColor(45, 45, 45, 44),
    "cursor": QColor(41, 121, 185, 115),
}

KEYWORDS = {"def", "class", "import", "from", "for", "in", "if", "else", "return", "SELECT", "WHERE", "ORDER", "BY", "AND"}


class FondoCodigo(QWidget):
    """Widget de fondo animado que simula escritura de código. No intercepta eventos."""

    def __init__(self, parent=None, light=False):
        super().__init__(parent)
        self._light = light
        self._colors = COLORS_LIGHT if light else COLORS_DARK
        self._snippet_idx = 0
        self._char_idx = 0
        self._lines = []
        self._blink = True

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        # No capturar foco
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self._font = QFont("Consolas", 9)
        self._font.setStyleHint(QFont.StyleHint.Monospace)
        self._font.setWeight(QFont.Weight.Medium)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._avanzar)
        self._timer.start(38)  # más rápido y visible

        self._blink_timer = QTimer(self)
        self._blink_timer.timeout.connect(self._toggle_blink)
        self._blink_timer.start(480)

        # Hacer que el parent repinte si es necesario
        if parent:
            parent.installEventFilter(self)

    def setLight(self, light: bool):
        self._light = light
        self._colors = COLORS_LIGHT if light else COLORS_DARK
        self.update()

    def _toggle_blink(self):
        self._blink = not self._blink
        self.update()

    def _avanzar(self):
        snippet = _SNIPPETS[self._snippet_idx]
        if self._char_idx < len(snippet):
            self._char_idx += 1
        else:
            # Línea completa, pasar a siguiente
            visible = snippet[:self._char_idx]
            self._lines.append(visible)
            # Mantener máximo de líneas visibles según altura
            max_lines = max(12, self.height() // 16)
            if len(self._lines) > max_lines:
                self._lines.pop(0)
            self._snippet_idx = (self._snippet_idx + 1) % len(_SNIPPETS)
            self._char_idx = 0
            # Pausa breve en líneas vacías
            if not snippet:
                self._timer.setInterval(180)
            else:
                self._timer.setInterval(45)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        # Fondo transparente (usa el del tema)
        painter.fillRect(self.rect(), self._colors["bg"])
        painter.setFont(self._font)

        fm = painter.fontMetrics()
        line_h = fm.height() + 2
        y = 10

        # Dibujar líneas ya completas
        for line in self._lines:
            y = self._dibujar_linea(painter, line, 12, y, False)
            if y > self.height() - 8:
                break

        # Línea actual en escritura
        if self._snippet_idx < len(_SNIPPETS):
            cur = _SNIPPETS[self._snippet_idx][:self._char_idx]
            y = self._dibujar_linea(painter, cur, 12, y, True)

    def _dibujar_linea(self, painter, text, x, y, con_cursor):
        # Tokenizado simple por espacios para colorear
        fm = painter.fontMetrics()
        cur_x = x
        # Si es línea vacía
        if not text:
            return y + painter.fontMetrics().height() + 2

        # Coloreo simple
        tokens = text.split(" ")
        for i, tok in enumerate(tokens):
            col = self._colors["plain"]
            clean = tok.strip("():,")
            if clean in KEYWORDS:
                col = self._colors["keyword"]
            elif tok.startswith('"') or tok.startswith("'") or '"' in tok or "'" in tok:
                col = self._colors["string"]
            elif tok.startswith("#"):
                col = self._colors["comment"]
            painter.setPen(QPen(col))
            w = fm.horizontalAdvance(tok + " ")
            painter.drawText(cur_x, y + fm.ascent(), tok + " ")
            cur_x += w

        if con_cursor and self._blink:
            painter.setPen(QPen(self._colors["cursor"]))
            # Dibujar cursor al final
            painter.drawRect(cur_x, y, 2, fm.height())

        return y + fm.height() + 2

    def eventFilter(self, obj, event):
        # Repintar si el parent cambia de tamaño
        if event.type() == event.Type.Resize:
            self.resize(obj.size())
            self.update()
        return False


def aplicar_fondo_codigo(widget, light=None):
    """
    Aplica el fondo animado a un widget (ventana, dialog, lista).
    Si el widget ya tiene un FondoCodigo, actualiza el tema.
    Si light es None, detecta automáticamente del tema actual.
    """
    if widget is None:
        return None
    # Detectar tema si no se especifica
    if light is None:
        try:
            from ui.theme import _obtener_tema
            light = _obtener_tema() == "light"
        except Exception:
            light = False

    # Buscar fondo existente
    for child in widget.findChildren(FondoCodigo):
        # Actualizar tema y salir
        child.setLight(light)
        return child

    fondo = FondoCodigo(widget, light=light)
    fondo.setGeometry(widget.rect())
    # Enviar al fondo para no tapar controles
    fondo.lower()
    fondo.show()
    # Asegurar que se redimensione con el parent
    try:
        widget.resizeEvent = lambda e, orig=widget.resizeEvent, f=fondo: (orig(e) if callable(orig) else None, f.resize(widget.size()))  # type: ignore
    except Exception:
        pass
    return fondo
