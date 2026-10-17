@echo off
setlocal enabledelayedexpansion
REM Activar venv si existe
if exist "venv\Scripts\activate.bat" call "venv\Scripts\activate.bat"
echo ======================================================
echo  DATCORR - Compilador PyInstaller (con y sin consola)
echo ======================================================

REM 1. Generar recurso compilado si no existe (evita ModuleNotFoundError ui.labels_png_rc)
if not exist "ui\labels_png_rc.py" (
    echo [1/5] Generando ui\labels_png_rc.py desde ui\labels_png.qrc ...
    pyside6-rcc "ui\labels_png.qrc" -o "ui\labels_png_rc.py"
    if errorlevel 1 (
        echo ERROR: no se pudo generar labels_png_rc.py - verifique PySide6
        pause
        exit /b 1
    )
) else (
    echo [1/5] ui\labels_png_rc.py ya existe - OK
)

REM 2. Limpiar builds previos
echo [2/5] Limpiando build/ y dist/ ...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist __pycache__ rmdir /s /q __pycache__

REM 3. Detectar plantillas actuales para hidden-import (bundled)
REM    Las plantillas NUEVAS creadas tras compilar NO necesitan recompilar:
REM    se cargan desde disco via controller/cargador_plantillas.py (_cargar_modulo_desde_disco)
REM    que busca en exe_dir/ui y _MEIPASS/ui y soporta case-insensitive.
echo [3/5] Detectando plantillas bundled ...
set HIDDEN_PLANTILLAS=
for %%f in (ui\plantilla_*.py) do (
    set "fname=%%~nf"
    echo   - !fname!
    set "HIDDEN_PLANTILLAS=!HIDDEN_PLANTILLAS! --hidden-import ui.!fname!"
)
for %%f in (model\datcorr_dao_*.py) do (
    set "fname=%%~nf"
    echo   - DAO !fname!
    set "HIDDEN_PLANTILLAS=!HIDDEN_PLANTILLAS! --hidden-import model.!fname!"
)

set PYI_MODE=--onedir

REM Definir hidden imports completos (plantillas + core + deps externas)
set HIDDEN_CORE= --hidden-import ui.labels_png_rc --hidden-import ui.theme --hidden-import ui.styles --hidden-import ui.fondo_manager --hidden-import ui.fondo_matrix --hidden-import ui.fondo_codigo --hidden-import ui.AplicacionPrincipal_ui --hidden-import ui.inicio_sesion_ui --hidden-import database.conexion --hidden-import config.settings --hidden-import controller.dialogo_backups --hidden-import controller.gestionador_backups --hidden-import controller.restore_backups --hidden-import controller.dialogo_restaurar_backups --hidden-import controller.estadisticas --hidden-import controller.dialogo_estadisticas --hidden-import controller.exportador_excel --hidden-import controller.creador_plantillas --hidden-import controller.dialogo_crear_plantilla --hidden-import controller.cargador_plantillas --hidden-import controller.selector_bases --hidden-import controller.dialogo_campos_habilitados --hidden-import controller.helpers_campos --hidden-import controller.delegates_carga --hidden-import controller.eliminador_plantillas --hidden-import controller.drive_backups --hidden-import controller.workers_backups --hidden-import controller.buscador_ocr --hidden-import controller.visor_ocr --hidden-import controller.visor_email --hidden-import lector_mbox --hidden-import indice_email --hidden-import particionador_mbox --hidden-import pymupdf --hidden-import pytesseract --hidden-import PIL --hidden-import bcrypt --hidden-import dotenv --hidden-import googleapiclient.discovery --hidden-import googleapiclient.http --hidden-import google.auth.transport.requests --hidden-import google.oauth2.credentials --hidden-import google_auth_oauthlib.flow

REM 4a. Compilar SIN CONSOLA (windowed) - produccion
echo.
echo [4/5] Compilando VENTANA (sin consola) -> dist\base_datcorr\ ...
echo NOTA: ui/ y model/ se EMPAQUETAN dentro del exe (_internal).
echo       img/ y bases_g/*.db y database/*.db NO se empaquetan: van al lado del exe manualmente.
echo.

pyinstaller --noconfirm --clean %PYI_MODE% --windowed ^
  --name base_datcorr ^
  --icon "img\Musthia.ico" ^
  --add-data "ui;ui" ^
  --add-data "model;model" ^
  %HIDDEN_CORE% ^
  !HIDDEN_PLANTILLAS! ^
  base_datcorr.py

if errorlevel 1 (
    echo ERROR en PyInstaller (windowed)
    pause
    exit /b 1
)

REM 5a. Post-proceso WINDOWED: estructura externa junto al exe, sin temp para DBs/imagenes
echo.
echo Post-proceso WINDOWED (dist\base_datcorr) ...
REM Eliminar DB empaquetada en _internal si PyInstaller la coloco por colecta automatica
if exist "dist\base_datcorr\_internal\database\User_data.db" (
    echo   Eliminando database/User_data.db de _internal (debe ser externa)...
    del /q "dist\base_datcorr\_internal\database\User_data.db"
)
if exist "dist\base_datcorr\_internal\bases_g" rmdir /s /q "dist\base_datcorr\_internal\bases_g"
if exist "dist\base_datcorr\_internal\img" rmdir /s /q "dist\base_datcorr\_internal\img"

REM Crear carpetas externas junto al exe (si no existen)
if not exist "dist\base_datcorr\bases_g" mkdir "dist\base_datcorr\bases_g"
if not exist "dist\base_datcorr\ui" mkdir "dist\base_datcorr\ui"
if not exist "dist\base_datcorr\model" mkdir "dist\base_datcorr\model"
if not exist "dist\base_datcorr\archivados_bd" mkdir "dist\base_datcorr\archivados_bd"
if not exist "dist\base_datcorr\backups_bases" mkdir "dist\base_datcorr\backups_bases"
if not exist "dist\base_datcorr\database" mkdir "dist\base_datcorr\database"
if not exist "dist\base_datcorr\img" mkdir "dist\base_datcorr\img"
if not exist "dist\base_datcorr\anexion" mkdir "dist\base_datcorr\anexion"
if not exist "dist\base_datcorr\guia_anexion" mkdir "dist\base_datcorr\guia_anexion"
if not exist "dist\base_datcorr\copias" mkdir "dist\base_datcorr\copias"
if not exist "dist\base_datcorr\pdf_email" mkdir "dist\base_datcorr\pdf_email"
if not exist "dist\base_datcorr\recursos" mkdir "dist\base_datcorr\recursos"
if not exist "dist\base_datcorr\particionados" mkdir "dist\base_datcorr\particionados"

echo   Carpetas externas creadas.
echo   Sincronizando plantillas externas ui/*.ui, ui/plantilla_*.py y model/*.py ...
copy /Y "ui\*.ui" "dist\base_datcorr\ui\" >nul 2>&1
copy /Y "ui\plantilla_*.py" "dist\base_datcorr\ui\" >nul 2>&1
copy /Y "model\datcorr_dao_*.py" "dist\base_datcorr\model\" >nul 2>&1
echo   ui/ y model/ sincronizados (para compat con plantillas creadas en runtime).

echo   Copiando imagenes externas (manual) ...
copy /Y "img\*.ico" "dist\base_datcorr\img\" >nul 2>&1
copy /Y "img\*.png" "dist\base_datcorr\img\" >nul 2>&1
if exist "img\*.jpg" copy /Y "img\*.jpg" "dist\base_datcorr\img\" >nul 2>&1

echo   Copiando .env externo ...
if exist ".env" copy /Y ".env" "dist\base_datcorr\.env" >nul
REM Crear database externa si no existe (plantilla minima)
if not exist "dist\base_datcorr\database\User_data.db" (
    if exist "database\User_data.db" copy /Y "database\User_data.db" "dist\base_datcorr\database\User_data.db" >nul
)
echo   WINDOWED post-proceso OK.

REM 4b. Compilar CON CONSOLA (debug)
echo.
echo [5/5] Compilando CONSOLA (con consola) -> dist\base_datcorr_console\ ...
echo.

pyinstaller --noconfirm --clean %PYI_MODE% --console ^
  --name base_datcorr_console ^
  --icon "img\Musthia.ico" ^
  --add-data "ui;ui" ^
  --add-data "model;model" ^
  %HIDDEN_CORE% ^
  !HIDDEN_PLANTILLAS! ^
  base_datcorr.py

if errorlevel 1 (
    echo ERROR en PyInstaller (console)
    pause
    exit /b 1
)

REM 5b. Post-proceso CONSOLE
echo.
echo Post-proceso CONSOLE (dist\base_datcorr_console) ...
if exist "dist\base_datcorr_console\_internal\database\User_data.db" (
    echo   Eliminando database/User_data.db de _internal (debe ser externa)...
    del /q "dist\base_datcorr_console\_internal\database\User_data.db"
)
if exist "dist\base_datcorr_console\_internal\bases_g" rmdir /s /q "dist\base_datcorr_console\_internal\bases_g"
if exist "dist\base_datcorr_console\_internal\img" rmdir /s /q "dist\base_datcorr_console\_internal\img"

if not exist "dist\base_datcorr_console\bases_g" mkdir "dist\base_datcorr_console\bases_g"
if not exist "dist\base_datcorr_console\ui" mkdir "dist\base_datcorr_console\ui"
if not exist "dist\base_datcorr_console\model" mkdir "dist\base_datcorr_console\model"
if not exist "dist\base_datcorr_console\archivados_bd" mkdir "dist\base_datcorr_console\archivados_bd"
if not exist "dist\base_datcorr_console\backups_bases" mkdir "dist\base_datcorr_console\backups_bases"
if not exist "dist\base_datcorr_console\database" mkdir "dist\base_datcorr_console\database"
if not exist "dist\base_datcorr_console\img" mkdir "dist\base_datcorr_console\img"
if not exist "dist\base_datcorr_console\anexion" mkdir "dist\base_datcorr_console\anexion"
if not exist "dist\base_datcorr_console\guia_anexion" mkdir "dist\base_datcorr_console\guia_anexion"
if not exist "dist\base_datcorr_console\copias" mkdir "dist\base_datcorr_console\copias"
if not exist "dist\base_datcorr_console\pdf_email" mkdir "dist\base_datcorr_console\pdf_email"
if not exist "dist\base_datcorr_console\recursos" mkdir "dist\base_datcorr_console\recursos"
if not exist "dist\base_datcorr_console\particionados" mkdir "dist\base_datcorr_console\particionados"

copy /Y "ui\*.ui" "dist\base_datcorr_console\ui\" >nul 2>&1
copy /Y "ui\plantilla_*.py" "dist\base_datcorr_console\ui\" >nul 2>&1
copy /Y "model\datcorr_dao_*.py" "dist\base_datcorr_console\model\" >nul 2>&1
copy /Y "img\*.ico" "dist\base_datcorr_console\img\" >nul 2>&1
copy /Y "img\*.png" "dist\base_datcorr_console\img\" >nul 2>&1
if exist "img\*.jpg" copy /Y "img\*.jpg" "dist\base_datcorr_console\img\" >nul 2>&1
if exist ".env" copy /Y ".env" "dist\base_datcorr_console\.env" >nul
if not exist "dist\base_datcorr_console\database\User_data.db" (
    if exist "database\User_data.db" copy /Y "database\User_data.db" "dist\base_datcorr_console\database\User_data.db" >nul
)
echo   CONSOLE post-proceso OK.

echo.
echo ======================================================
echo  COMPILACION TERMINADA - DOS VARIANTES
echo ======================================================
echo  1) SIN CONSOLA (produccion): dist\base_datcorr\base_datcorr.exe
echo     - No muestra consola, solo ventana GUI.
echo  2) CON CONSOLA (debug):      dist\base_datcorr_console\base_datcorr_console.exe
echo     - Muestra consola con logs para debugging.
echo.
echo  Estructura externa (manual) junto a cada exe:
echo    bases_g\  database\  img\  archivados_bd\  backups_bases\  anexion\  guia_anexion\  copias\
echo    pdf_email\  recursos\  particionados\  ui\  model\ (sincronizados para plantillas dinamicas)
echo.
echo  Bundled (empaquetado dentro de _internal):
echo    ui/ (incluye ventana_ocr.ui, lectura_email.ui y plantillas), model/, codigo Python, dependencias
echo    (incluye controller.buscador_ocr/visor_ocr/visor_email, lector_mbox, indice_email, particionador_mbox, pymupdf, pytesseract, PIL).
echo  NO bundled (externo, manual):
echo    bases_g/*.db, database/*.db, img/*.ico/*.png, pdf_email/*.pdf, recursos/*.mbox, particionados/*, .env
echo.
echo  NOTA Tesseract: la funcion OCR usa el programa Tesseract-OCR instalado en Windows
echo    (C:\Program Files\Tesseract-OCR). Instalarlo en la PC de produccion; sin el,
echo    la busqueda OCR usa solo el texto nativo de los PDF.
echo.
echo  Las plantillas NUEVAS se guardan en exe_dir/ui, exe_dir/model y exe_dir/bases_g
echo  y se cargan dinamicamente sin recompilar.
echo ======================================================
pause
