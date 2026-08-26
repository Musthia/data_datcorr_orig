from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from ventana_principal import VentanaPrincipal
w = VentanaPrincipal()
w.show()
app.processEvents()
from ui.fondo_manager import obtener_efecto_actual
from ui.fondo_codigo import FondoCodigo
from ui.fondo_matrix import FondoMatrix
print('Efecto:', obtener_efecto_actual())
print('Codigo count:', len(w.findChildren(FondoCodigo)))
print('Matrix count:', len(w.findChildren(FondoMatrix)))
w._switch_efecto._toggle.setChecked(False)
w._on_switch_efecto_toggled(False)
print('After OFF - efecto:', obtener_efecto_actual())
print('Matrix visible after OFF:', any(c.isVisible() for c in w.findChildren(FondoMatrix)))
w._switch_efecto._toggle.setChecked(True)
w._on_switch_efecto_toggled(True)
print('After ON - efecto:', obtener_efecto_actual())
print('Matrix visible after ON:', any(c.isVisible() for c in w.findChildren(FondoMatrix)))
app.quit()