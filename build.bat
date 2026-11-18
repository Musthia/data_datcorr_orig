@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

REM ============================================================================
REM DATCORR - Compilacion reproducible ONEFILE (produccion + diagnostico)
REM Condiciones obligatorias:
REM   - El resultado es un unico EXE por variante.
REM   - Se empaquetan solo codigo, plantillas Qt y los iconos propios del proyecto.
REM   - DB, PDF, Excel, CSV, MBOX, .env y credenciales son recursos externos.
REM   - Los recursos externos se colocan/crean manualmente junto al EXE, nunca en _MEI.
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
"%PYTHON%" -m py_compile base_datcorr.py utils.py ventana_principal.py controller\buscador_ocr.py controller\gestor_plantillas.py controller\plantilla_dinamica.py controller\dialogo_editar_plantilla.py particionador_mbox.py database\conexion.py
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

set "HIDDEN_CORE=--hidden-import ui.labels_png_rc --hidden-import ui.theme --hidden-import ui.styles --hidden-import ui.fondo_manager --hidden-import ui.fondo_matrix --hidden-import ui.fondo_codigo --hidden-import ui.AplicacionPrincipal_ui --hidden-import ui.inicio_sesion_ui --hidden-import database.conexion --hidden-import config.settings --hidden-import controller.dialogo_backups --hidden-import controller.gestionador_backups --hidden-import controller.restore_backups --hidden-import controller.dialogo_restaurar_backups --hidden-import controller.estadisticas --hidden-import controller.dialogo_estadisticas --hidden-import controller.exportador_excel --hidden-import controller.creador_plantillas --hidden-import controller.dialogo_crear_plantilla --hidden-import controller.cargador_plantillas --hidden-import controller.gestor_plantillas --hidden-import controller.plantilla_dinamica --hidden-import controller.dialogo_editar_plantilla --hidden-import controller.selector_bases --hidden-import controller.dialogo_campos_habilitados --hidden-import controller.helpers_campos --hidden-import controller.delegates_carga --hidden-import controller.eliminador_plantillas --hidden-import controller.drive_backups --hidden-import controller.workers_backups --hidden-import controller.buscador_ocr --hidden-import controller.visor_ocr --hidden-import controller.visor_email --hidden-import lector_mbox --hidden-import indice_email --hidden-import particionador_mbox --hidden-import bcrypt --hidden-import dotenv --hidden-import googleapiclient.discovery --hidden-import googleapiclient.http --hidden-import google.auth.transport.requests --hidden-import google.oauth2.credentials --hidden-import google_auth_oauthlib.flow"

REM Los modulos de plantillas cargan los .ui con QFile usando __file__.
REM Se incluyen solo esos .ui y los iconos propios; no se incorporan bases,
REM documentos, PDFs, hojas de calculo, MBOX ni credenciales.
set "UI_DATA=--add-data "ui\usuarios.ui;ui" --add-data "ui\pestaña_plantilla.ui;ui" --add-data "ui\selector_bases.ui;ui" --add-data "ui\inicio_sesion.ui;ui" --add-data "ui\plantilla_ips.ui;ui" --add-data "ui\plantilla_maternidad_orig.ui;ui" --add-data "ui\plantilla_maternidad.ui;ui" --add-data "ui\plantilla_igpj_listado_nuevo.ui;ui" --add-data "ui\plantilla_pediatrico.ui;ui" --add-data "ui\plantilla_igpj.ui;ui" --add-data "ui\plantilla_documentos.ui;ui" --add-data "ui\plantilla_dpec.ui;ui" --add-data "ui\plantilla_escribania.ui;ui" --add-data "ui\plantilla_listado_vinculaciones.ui;ui" --add-data "ui\plantilla_lista_listados.ui;ui" --add-data "ui\plantilla_mesa_entrada.ui;ui" --add-data "ui\plantilla_mined.ui;ui" --add-data "ui\plantilla_pedidos_vinculaciones.ui;ui" --add-data "ui\AplicacionPrincipal.ui;ui" --add-data "ui\lectura_email.ui;ui" --add-data "ui\ventana_ocr.ui;ui""
set "ICON_DATA=--add-data "img\Datcorr.ico;img" --add-data "img\personeria.ico;img" --add-data "img\Musthia.ico;img" --add-data "img\FEP.ico;img" --add-data "img\taitalo.ico;img" --add-data "img\Musthia.png;img""
set "PROJECT_ICON=--icon "img\Datcorr.ico""
echo [5/6] Compilando produccion ONEFILE sin consola...
"%PYTHON%" -m PyInstaller --noconfirm --clean --onefile --windowed !PROJECT_ICON! ^
  --name base_datcorr ^
  %HIDDEN_CORE% !HIDDEN_PLANTILLAS! %UI_DATA% !ICON_DATA! ^
  base_datcorr.py
if errorlevel 1 (
    echo ERROR en PyInstaller: variante de produccion.
    exit /b 1
)

echo [5/6] Compilando variante ONEFILE de diagnostico con consola...
"%PYTHON%" -m PyInstaller --noconfirm --clean --onefile --console !PROJECT_ICON! ^
  --name base_datcorr_console ^
  %HIDDEN_CORE% !HIDDEN_PLANTILLAS! %UI_DATA% !ICON_DATA! ^
  base_datcorr.py
if errorlevel 1 (
    echo ERROR en PyInstaller: variante de diagnostico.
    exit /b 1
)

REM 6. Copiar solamente la guia textual y comprobar que dist sea ONEFILE.
echo [6/6] Agregando guia y verificando paquetes ONEFILE...
copy /Y "GUIA_RECURSOS.txt" "dist\GUIA_RECURSOS.txt" >nul
copy /Y "GUIA_RECURSOS.txt" "dist\GUIA_RECURSOS_CONSOLA.txt" >nul

set "VERIFY_SCRIPT=build_verify_dist.py"
>"%VERIFY_SCRIPT%" echo from pathlib import Path
>>"%VERIFY_SCRIPT%" echo import sys
>>"%VERIFY_SCRIPT%" echo dist=Path('dist')
>>"%VERIFY_SCRIPT%" echo expected={dist/'base_datcorr.exe',dist/'base_datcorr_console.exe',dist/'GUIA_RECURSOS.txt',dist/'GUIA_RECURSOS_CONSOLA.txt'}
>>"%VERIFY_SCRIPT%" echo bad=[]
>>"%VERIFY_SCRIPT%" echo for item in expected:
>>"%VERIFY_SCRIPT%" echo.    if not item.is_file(): bad.append(str(item)+' [FALTA]')
>>"%VERIFY_SCRIPT%" echo for item in dist.rglob('*'):
>>"%VERIFY_SCRIPT%" echo.    if item.is_file() and item not in expected: bad.append(str(item)+' [ARTEFACTO NO AUTORIZADO]')
>>"%VERIFY_SCRIPT%" echo forbidden={'.db','.sqlite','.sqlite3','.pdf','.xlsx','.xls','.csv','.jpg','.jpeg','.mbox','.env'}
>>"%VERIFY_SCRIPT%" echo bad.extend(str(item) for item in dist.rglob('*') if item.is_file() and item.suffix.lower() in forbidden)
>>"%VERIFY_SCRIPT%" echo print('VERIFICACION_ONEFILE_OK' if not bad else 'RECURSOS_PROHIBIDOS:\n'+'\n'.join(sorted(set(bad))))
>>"%VERIFY_SCRIPT%" echo sys.exit(1 if bad else 0)
"%PYTHON%" "%VERIFY_SCRIPT%"
set "VERIFY_ERROR=%ERRORLEVEL%"
del /q "%VERIFY_SCRIPT%" >nul 2>&1
if not "%VERIFY_ERROR%"=="0" (
    echo ERROR: dist no cumple el contrato ONEFILE o contiene recursos externos.
    exit /b 1
)

echo.
echo ======================================================
echo  COMPILACION ONEFILE TERMINADA Y VERIFICADA
echo ======================================================
echo  Produccion:  dist\base_datcorr.exe
echo  Diagnostico: dist\base_datcorr_console.exe
echo.
echo  Solo se entregan los EXE y la guia textual.
echo  Agregue manualmente junto a cada EXE los recursos externos indicados.
echo  La aplicacion busca y gestiona esos recursos junto al EXE, nunca en _MEI.
echo ======================================================
exit /b 0
