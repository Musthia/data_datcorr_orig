@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PYTHON=venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo ERROR: restaure el entorno venv e instale requirements.txt y PyInstaller.
    exit /b 1
)
REM Nunca borrar build/dist existentes ni recursos reales.
set "OUTPUT=entrega_produccion_%RANDOM%_%RANDOM%"
set "WORK=build_produccion_%RANDOM%_%RANDOM%"
"%PYTHON%" -m pytest tests -q
if errorlevel 1 exit /b 1
"%PYTHON%" -m PyInstaller --noconfirm --distpath "%OUTPUT%" --workpath "%WORK%" datcorr_produccion.spec
if errorlevel 1 exit /b 1
"%OUTPUT%\base_datcorr_console.exe" --verificar-paquete
if errorlevel 1 exit /b 1
start /wait "" "%OUTPUT%\base_datcorr.exe" --verificar-paquete
if errorlevel 1 exit /b 1
REM Los diagnosticos se guardan fuera de la distribucion final.
move "%OUTPUT%\base_datcorr_console_verificacion.json" "%WORK%\" >nul
if errorlevel 1 exit /b 1
move "%OUTPUT%\base_datcorr_verificacion.json" "%WORK%\" >nul
if errorlevel 1 exit /b 1
"%PYTHON%" packaging\preparar_entrega.py "%OUTPUT%"
if errorlevel 1 exit /b 1
powershell -NoProfile -Command "Compress-Archive -Path '%OUTPUT%\*' -DestinationPath '%OUTPUT%.zip'"
if errorlevel 1 exit /b 1
echo ENTREGA TERMINADA: %OUTPUT%.zip
exit /b 0
