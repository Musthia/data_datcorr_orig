# -*- coding: utf-8 -*-
"""
Regenera ui/AplicacionPrincipal_ui.py desde ui/AplicacionPrincipal.ui.

Uso:
    python generar_ui.py
    python generar_ui.py ui\\Otra.ui ui\\Otra_ui.py

El archivo generado por pyside6-uic pierde los ajustes manuales
(``from utils import ruta_recurso`` y los iconos con ``ruta_recurso(...)``),
asi que este script los vuelve a aplicar automaticamente despues de
compilar. Edita tranquilo la .ui en Qt Designer y ejecuta este script:
los cambios aparecen en la ventana sin romper nada.
"""
import os
import re
import subprocess
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UI_DIR = os.path.join(BASE_DIR, "ui")

UIC_EXE = os.path.join(BASE_DIR, "venv", "Scripts", "pyside6-uic.exe")


def _buscar_uic():
    if os.path.isfile(UIC_EXE):
        return UIC_EXE
    for nombre in ("pyside6-uic", "pyside6-uic.exe"):
        for carpeta in os.environ.get("PATH", "").split(os.pathsep):
            candidato = os.path.join(carpeta, nombre)
            if os.path.isfile(candidato):
                return candidato
    return None


def _ruta_img(ruta_original):
    """
    Convierte cualquier ruta de icono en ``img/<nombre>``.
    Qt Designer guarda rutas absolutas de la otra PC; el proyecto
    guarda sus imagenes en ``img/`` junto al ejecutable/proyecto.
    """
    normal = ruta_original.replace("\\", "/")
    nombre = normal.rsplit("/", 1)[-1]
    return "img/" + nombre


def _parchear_ruta_recurso(texto):
    """
    Envuelve cada icon.addFile(u"...") con ruta_recurso("img/...") y
    agrega el import. Devuelve (texto, cantidad_de_reemplazos).
    """
    patron = re.compile(r'\.addFile\(u?"([^"]+)"')

    def _reemplazo(match):
        return '.addFile(ruta_recurso("%s")' % _ruta_img(match.group(1))

    texto, cantidad = patron.subn(_reemplazo, texto)
    if cantidad and "from utils import ruta_recurso" not in texto:
        texto = texto.replace(
            "class Ui_",
            "from utils import ruta_recurso\n\n\nclass Ui_",
            1,
        )
    return texto, cantidad


def generar(ui_origen, py_destino):
    uic = _buscar_uic()
    if not uic:
        print("ERROR: no se encontro pyside6-uic (ni en venv ni en PATH)")
        return 1

    resultado = subprocess.run(
        [uic, ui_origen, "-o", py_destino],
        capture_output=True,
        text=True,
    )
    if resultado.returncode != 0:
        print("ERROR compilando la .ui:")
        print(resultado.stderr or resultado.stdout)
        return 1

    with open(py_destino, "r", encoding="utf-8") as fh:
        generado = fh.read()

    generado, cantidad = _parchear_ruta_recurso(generado)

    with open(py_destino, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(generado)

    print("OK: %s -> %s (iconos con ruta_recurso: %d)" % (
        ui_origen, py_destino, cantidad,
    ))
    return 0


def main(argv):
    if len(argv) == 3:
        ui_origen, py_destino = argv[1], argv[2]
    else:
        ui_origen = os.path.join(UI_DIR, "AplicacionPrincipal.ui")
        py_destino = os.path.join(UI_DIR, "AplicacionPrincipal_ui.py")

    if not os.path.isfile(ui_origen):
        print("ERROR: no existe %s" % ui_origen)
        return 1

    return generar(ui_origen, py_destino)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
