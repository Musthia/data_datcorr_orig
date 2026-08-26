@echo off
setlocal enabledelayedexpansion
echo ======================================================
echo  DATCORR - Compilador PyInstaller
echo ======================================================

REM 1. Generar recurso compilado si no existe (evita ModuleNotFoundError ui.labels_png_rc)
if not exist "ui\labels_png_rc.py" (
    echo [1/4] Generando ui\labels_png_rc.py desde ui\labels_png.qrc ...
    pyside6-rcc "ui\labels_png.qrc" -o "ui\labels_png_rc.py"
    if errorlevel 1 (
        echo ERROR: no se pudo generar labels_png_rc.py - verifique PySide6
        pause
        exit /b 1
    )
) else (
    echo [1/4] ui\labels_png_rc.py ya existe - OK
)

REM 2. Limpiar builds previos
echo [2/4] Limpiando build/ y dist/ ...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist __pycache__ rmdir /s /q __pycache__

REM 3. Detectar plantillas actuales para hidden-import (bundled)
REM    Las plantillas NUEVAS creadas tras compilar NO necesitan recompilar:
REM    se cargan desde disco via controller/cargador_plantillas.py (_cargar_modulo_desde_disco)
REM    que busca en exe_dir/ui y _MEIPASS/ui y soporta case-insensitive.
echo [3/4] Detectando plantillas bundled ...
set HIDDEN_PLANTILLAS=
for %%f in (ui\plantilla_*.py) do (
    set "fname=%%~nf"
    echo   - !fname!
    set "HIDDEN_PLANTILLAS=!HIDDEN_PLANTILLAS! --hidden-import ui.!fname!"
)
for %%f in (model\datcorr_dao_*.py) do (
    set "fname=%%~nf"
    set "HIDDEN_PLANTILLAS=!HIDDEN_PLANTILLAS! --hidden-import model.!fname!"
)

REM 4. Compilar
echo [4/4] Ejecutando PyInstaller (modo onefile) ...
echo NOTA: Modo onefile extrae a _MEIPASS en runtime.
echo       Las plantillas NUEVAS se guardan en exe_dir/ui y exe_dir/model
echo       y son detectadas automaticamente sin recompilar gracias al loader dinamico.
echo.

REM Para distribucion con carpeta visible (recomendado si creara muchas plantillas),
REM cambie --onefile por --onedir y descomente la linea siguiente:
REM set PYI_MODE=--onedir
set PYI_MODE=--onefile

pyinstaller --noconfirm --clean %PYI_MODE% --windowed ^
  --icon "img\Musthia.ico" ^
  --add-data "img;img" ^
  --add-data "ui;ui" ^
  --add-data "model;model" ^
  --hidden-import ui.labels_png_rc ^
  --hidden-import controller.dialogo_backups ^
  --hidden-import controller.gestionador_backups ^
  --hidden-import controller.restore_backups ^
  --hidden-import controller.dialogo_restaurar_backups ^
  --hidden-import controller.estadisticas ^
  --hidden-import controller.dialogo_estadisticas ^
  --hidden-import controller.exportador_excel ^
  --hidden-import controller.creador_plantillas ^
  --hidden-import controller.dialogo_crear_plantilla ^
  --hidden-import controller.cargador_plantillas ^
  --hidden-import controller.selector_bases ^
  --hidden-import controller.dialogo_campos_habilitados ^
  --hidden-import controller.helpers_campos ^
  --hidden-import ui.theme ^
  --hidden-import ui.styles ^
  !HIDDEN_PLANTILLAS! ^
  base_datcorr.py

if errorlevel 1 (
    echo ERROR en PyInstaller
    pause
    exit /b 1
)

REM 5. Preparar estructura externa para runtime (bases_g, ui, model junto al exe)
if "%PYI_MODE%"=="--onedir" (
    echo Creando carpetas externas en dist\base_datcorr\ ...
    if not exist "dist\base_datcorr\bases_g" mkdir "dist\base_datcorr\bases_g"
    if not exist "dist\base_datcorr\ui" mkdir "dist\base_datcorr\ui"
    if not exist "dist\base_datcorr\model" mkdir "dist\base_datcorr\model"
) else (
    echo Creando carpetas externas en dist\ ...
    if not exist "dist\bases_g" mkdir "dist\bases_g"
    REM No es necesario copiar ui/model completos - ya estan en _MEIPASS,
    REM pero crear carpetas vacias permite que el loader encuentre plantillas nuevas
    if not exist "dist\ui" mkdir "dist\ui"
    if not exist "dist\model" mkdir "dist\model"
    echo   Se ha creado dist\ui y dist\model vacios para plantillas futuras
    echo   Las plantillas bundled siguen dentro del exe (_MEIPASS)
)

echo.
echo ======================================================
echo  Compilacion terminada. Ejecute dist\base_datcorr.exe
echo  Las plantillas creadas despues de compilar se guardan
echo  en dist\ui, dist\model y dist\bases_g y se cargan
echo  dinamicamente sin necesidad de recompilar.
echo ======================================================
pause
