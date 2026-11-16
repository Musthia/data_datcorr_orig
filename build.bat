@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

REM ============================================================================
REM DATCORR - Compilacion reproducible de codigo base (produccion + diagnostico)
REM Condiciones obligatorias:
REM   - Recursos de usuario siempre externos, colocados manualmente junto al EXE.
REM   - No crear ni copiar DB, imagenes, PDF, Excel, CSV, MBOX, .env o credenciales.
REM   - No crear carpetas de datos/recursos; la app avisa si faltan o estan danados.
REM   - Empaquetar codigo Python, plantillas UI/DAO y dependencias de ejecucion.
REM   - Entregar GUIA_RECURSOS.txt junto a cada ejecutable.
REM ============================================================================

echo ======================================================
echo  DATCORR - Compilador seguro de codigo base
echo ======================================================

set "PYTHON=venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo ERROR: no existe %PYTHON%
    echo Cree o restaure el entorno virtual antes de compilar.
    exit /b 1
)
if not exist "base_datcorr.py" (
    echo ERROR: no existe base_datcorr.py
    exit /b 1
)
if not exist "GUIA_RECURSOS.txt" (
    echo ERROR: no existe GUIA_RECURSOS.txt
    exit /b 1
)

REM 1. El modulo Qt compilado es codigo fuente requerido. Se genera solo en el
REM    arbol de fuentes cuando falta; nunca se genera dentro de dist.
echo [1/6] Verificando codigo Qt compilado...
if not exist "ui\labels_png_rc.py" (
    if not exist "venv\Scripts\pyside6-rcc.exe" (
        echo ERROR: falta venv\Scripts\pyside6-rcc.exe
        exit /b 1
    )
    "venv\Scripts\pyside6-rcc.exe" "ui\labels_png.qrc" -o "ui\labels_png_rc.py"
    if errorlevel 1 exit /b 1
)

REM 2. Validar sintaxis del codigo principal modificado.
echo [2/6] Validando sintaxis Python...
"%PYTHON%" -m py_compile base_datcorr.py utils.py ventana_principal.py controller\buscador_ocr.py particionador_mbox.py database\conexion.py
if errorlevel 1 (
    echo ERROR: validacion de sintaxis fallida.
    exit /b 1
)

REM 3. Limpiar exclusivamente salidas de compilacion.
echo [3/6] Limpiando build y dist...
if exist "build" rmdir /s /q "build"
if exist "dist" rmdir /s /q "dist"

REM 4. Detectar codigo dinamico actual para hidden imports.
echo [4/6] Detectando plantillas y DAO...
set "HIDDEN_PLANTILLAS="
for %%f in (ui\plantilla_*.py) do (
    set "fname=%%~nf"
    set "HIDDEN_PLANTILLAS=!HIDDEN_PLANTILLAS! --hidden-import ui.!fname!"
)
for %%f in (model\datcorr_dao_*.py) do (
    set "fname=%%~nf"
    set "HIDDEN_PLANTILLAS=!HIDDEN_PLANTILLAS! --hidden-import model.!fname!"
)

set "HIDDEN_CORE=--hidden-import ui.labels_png_rc --hidden-import ui.theme --hidden-import ui.styles --hidden-import ui.fondo_manager --hidden-import ui.fondo_matrix --hidden-import ui.fondo_codigo --hidden-import ui.AplicacionPrincipal_ui --hidden-import ui.inicio_sesion_ui --hidden-import database.conexion --hidden-import config.settings --hidden-import controller.dialogo_backups --hidden-import controller.gestionador_backups --hidden-import controller.restore_backups --hidden-import controller.dialogo_restaurar_backups --hidden-import controller.estadisticas --hidden-import controller.dialogo_estadisticas --hidden-import controller.exportador_excel --hidden-import controller.creador_plantillas --hidden-import controller.dialogo_crear_plantilla --hidden-import controller.cargador_plantillas --hidden-import controller.selector_bases --hidden-import controller.dialogo_campos_habilitados --hidden-import controller.helpers_campos --hidden-import controller.delegates_carga --hidden-import controller.eliminador_plantillas --hidden-import controller.drive_backups --hidden-import controller.workers_backups --hidden-import controller.buscador_ocr --hidden-import controller.visor_ocr --hidden-import controller.visor_email --hidden-import lector_mbox --hidden-import indice_email --hidden-import particionador_mbox --hidden-import bcrypt --hidden-import dotenv --hidden-import googleapiclient.discovery --hidden-import googleapiclient.http --hidden-import google.auth.transport.requests --hidden-import google.oauth2.credentials --hidden-import google_auth_oauthlib.flow"

REM Los modulos de plantillas cargan los .ui con QFile usando __file__.
REM Se incluyen solo esos .ui; no se incorporan bases, documentos ni imagenes.
set "UI_DATA=--add-data "ui\usuarios.ui;ui" --add-data "ui\pestaña_plantilla.ui;ui" --add-data "ui\selector_bases.ui;ui" --add-data "ui\inicio_sesion.ui;ui" --add-data "ui\plantilla_ips.ui;ui" --add-data "ui\plantilla_maternidad_orig.ui;ui" --add-data "ui\plantilla_maternidad.ui;ui" --add-data "ui\plantilla_igpj_listado_nuevo.ui;ui" --add-data "ui\plantilla_pediatrico.ui;ui" --add-data "ui\plantilla_igpj.ui;ui" --add-data "ui\plantilla_documentos.ui;ui" --add-data "ui\plantilla_dpec.ui;ui" --add-data "ui\plantilla_escribania.ui;ui" --add-data "ui\plantilla_listado_vinculaciones.ui;ui" --add-data "ui\plantilla_lista_listados.ui;ui" --add-data "ui\plantilla_mesa_entrada.ui;ui" --add-data "ui\plantilla_mined.ui;ui" --add-data "ui\plantilla_pedidos_vinculaciones.ui;ui" --add-data "ui\AplicacionPrincipal.ui;ui" --add-data "ui\lectura_email.ui;ui" --add-data "ui\ventana_ocr.ui;ui""
echo [5/6] Compilando produccion sin consola...
"%PYTHON%" -m PyInstaller --noconfirm --clean --onedir --windowed ^
  --name base_datcorr ^
  %HIDDEN_CORE% !HIDDEN_PLANTILLAS! %UI_DATA% ^
  base_datcorr.py
if errorlevel 1 (
    echo ERROR en PyInstaller: variante de produccion.
    exit /b 1
)

echo [5/6] Compilando variante de diagnostico con consola...
"%PYTHON%" -m PyInstaller --noconfirm --clean --onedir --console ^
  --name base_datcorr_console ^
  %HIDDEN_CORE% !HIDDEN_PLANTILLAS! %UI_DATA% ^
  base_datcorr.py
if errorlevel 1 (
    echo ERROR en PyInstaller: variante de diagnostico.
    exit /b 1
)

REM 6. Copiar solamente la guia textual y comprobar exclusiones.
echo [6/6] Agregando guia y verificando paquetes...
copy /Y "GUIA_RECURSOS.txt" "dist\base_datcorr\GUIA_RECURSOS.txt" >nul
copy /Y "GUIA_RECURSOS.txt" "dist\base_datcorr_console\GUIA_RECURSOS.txt" >nul

set "VERIFY_SCRIPT=build_verify_dist.py"
>"%VERIFY_SCRIPT%" echo from pathlib import Path
>>"%VERIFY_SCRIPT%" echo import sys
>>"%VERIFY_SCRIPT%" echo forbidden={'.db','.sqlite','.sqlite3','.pdf','.xlsx','.xls','.csv','.png','.jpg','.jpeg','.ico','.mbox'}
>>"%VERIFY_SCRIPT%" echo roots=[Path('dist/base_datcorr'),Path('dist/base_datcorr_console')]
>>"%VERIFY_SCRIPT%" echo bad=[]
>>"%VERIFY_SCRIPT%" echo for root in roots:
>>"%VERIFY_SCRIPT%" echo.    if not root.is_dir(): bad.append(str(root)+' [FALTA]'); continue
>>"%VERIFY_SCRIPT%" echo.    if not (root/'GUIA_RECURSOS.txt').is_file(): bad.append(str(root/'GUIA_RECURSOS.txt')+' [FALTA]')
>>"%VERIFY_SCRIPT%" echo.    bad.extend(str(p) for p in root.rglob('*') if p.is_file() and p.suffix.lower() in forbidden)
>>"%VERIFY_SCRIPT%" echo.    bad.extend(str(p) for p in root.rglob('.env') if p.is_file())
>>"%VERIFY_SCRIPT%" echo print('VERIFICACION_DIST_OK' if not bad else 'RECURSOS_PROHIBIDOS:\n'+'\n'.join(bad))
>>"%VERIFY_SCRIPT%" echo sys.exit(1 if bad else 0)
"%PYTHON%" "%VERIFY_SCRIPT%"
set "VERIFY_ERROR=%ERRORLEVEL%"
del /q "%VERIFY_SCRIPT%" >nul 2>&1
if not "%VERIFY_ERROR%"=="0" (
    echo ERROR: dist contiene recursos externos o esta incompleto.
    exit /b 1
)

echo.
echo ======================================================
echo  COMPILACION TERMINADA Y VERIFICADA
echo ======================================================
echo  Produccion:  dist\base_datcorr\base_datcorr.exe
echo  Diagnostico: dist\base_datcorr_console\base_datcorr_console.exe
echo.
echo  Cada carpeta contiene solo codigo/dependencias y GUIA_RECURSOS.txt.
echo  Agregue manualmente junto al EXE los recursos indicados en la guia.
echo  El script NO crea carpetas de recursos ni copia bases o documentos.
echo ======================================================
exit /b 0
