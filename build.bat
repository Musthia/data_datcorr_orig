@echo off
setlocal enabledelayedexpansion
REM Activar venv si existe
if exist "venv\Scripts\activate.bat" call "venv\Scripts\activate.bat"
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

REM 4. Compilar - MODO ONEDIR: todos los archivos al lado del exe (no en temp)
echo [4/4] Ejecutando PyInstaller (modo onedir - archivos junto al exe) ...
echo NOTA: Modo onedir mantiene ui/ y model/ junto al exe en dist/base_datcorr/.
echo       img/ y bases_g/*.db NO se empaquetan: se agregan manualmente al lado del exe.
echo       Las plantillas NUEVAS se guardan en exe_dir/ui y exe_dir/model
echo       Las plantillas NUEVAS se guardan en exe_dir/ui y exe_dir/model
echo       y son detectadas automaticamente sin recompilar.
echo.

set PYI_MODE=--onedir

pyinstaller --noconfirm --clean %PYI_MODE% --windowed ^
  --icon "img\Musthia.ico" ^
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
  --hidden-import controller.drive_backups ^
  --hidden-import controller.workers_backups ^
  --hidden-import ui.theme ^
  --hidden-import ui.styles ^
  --hidden-import googleapiclient.discovery ^
  --hidden-import googleapiclient.http ^
  --hidden-import google.auth.transport.requests ^
  --hidden-import google.oauth2.credentials ^
  --hidden-import google_auth_oauthlib.flow ^
  !HIDDEN_PLANTILLAS! ^
  base_datcorr.py

if errorlevel 1 (
    echo ERROR en PyInstaller
    pause
    exit /b 1
)

REM 5. Preparar estructura externa para runtime (bases_g, ui, model junto al exe)
REM    Recursos externos (DBs, imgs) se agregan manualmente, solo se crean carpetas guia
if "%PYI_MODE%"=="--onedir" (
    echo Creando carpetas externas en dist\base_datcorr\ ...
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
    echo   Carpetas guia creadas: bases_g, ui, model, archivados_bd, backups_bases, database, img, anexion, guia_anexion, copias
    echo Sincronizando ui/*.ui, ui/plantilla_*.py y model/datcorr_dao_*.py al lado del exe ...
    copy /Y "ui\*.ui" "dist\base_datcorr\ui\" >nul
    copy /Y "ui\plantilla_*.py" "dist\base_datcorr\ui\" >nul
    copy /Y "model\datcorr_dao_*.py" "dist\base_datcorr\model\" >nul
    echo   ui/ y model/ sincronizados junto al exe (img/ y bases_g/*.db se agregan a mano)
) else (
    echo Creando carpetas externas en dist\ ...
    if not exist "dist\bases_g" mkdir "dist\bases_g"
    REM No es necesario copiar ui/model completos - ya estan en _MEIPASS,
    REM pero crear carpetas vacias permite que el loader encuentre plantillas nuevas
    if not exist "dist\ui" mkdir "dist\ui"
    if not exist "dist\model" mkdir "dist\model"
    if not exist "dist\archivados_bd" mkdir "dist\archivados_bd"
    if not exist "dist\backups_bases" mkdir "dist\backups_bases"
    if not exist "dist\database" mkdir "dist\database"
    if not exist "dist\img" mkdir "dist\img"
    if not exist "dist\anexion" mkdir "dist\anexion"
    if not exist "dist\guia_anexion" mkdir "dist\guia_anexion"
    if not exist "dist\copias" mkdir "dist\copias"
    echo   Se ha creado dist\ui y dist\model vacios para plantillas futuras
    echo   Se crearon carpetas guia: archivados_bd, backups_bases, database, img, anexion, guia_anexion, copias
    echo   Las plantillas bundled siguen dentro del exe (_MEIPASS)
    REM Crear placeholder README en guia_anexion
    if not exist "dist\guia_anexion\README.txt" (
        echo Guia de Anexi%on - coloque aqui los archivos de anexi%on > "dist\guia_anexion\README.txt"
        echo Estructura: bases_g\  archivados_bd\  backups_bases\  anexion\  guia_anexion\ >> "dist\guia_anexion\README.txt"
    )
)

echo.
echo ======================================================
if "%PYI_MODE%"=="--onedir" (
    echo  Compilacion terminada. Ejecute dist\base_datcorr\base_datcorr.exe
    echo  ui/ y model/ estan sincronizados en dist\base_datcorr\ junto al exe
    echo  Solo img/ y bases_g\*.db se agregan manualmente.
) else (
    echo  Compilacion terminada. Ejecute dist\base_datcorr.exe
)
echo  Las plantillas creadas despues de compilar se guardan
echo  en dist\base_datcorr\ui, dist\base_datcorr\model y dist\base_datcorr\bases_g
echo  y se cargan dinamicamente sin necesidad de recompilar.
echo ======================================================
pause
