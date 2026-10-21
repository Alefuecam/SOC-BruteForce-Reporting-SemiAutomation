@echo off
setlocal
title Generador de Reporte Brute Force

echo.
echo =====================================================
echo   Generador de Reporte Semanal -- Brute Force
echo =====================================================
echo.

:: Cambiar al directorio donde esta el .bat (raiz del proyecto)
cd /d "%~dp0"

:: ─── Configuracion de Chrome ──────────────────────────
set "CHROME=C:\Program Files\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" set "CHROME=C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"

set "REAL_DATA=%LOCALAPPDATA%\Google\Chrome\User Data"
set "DEBUG_DATA=%LOCALAPPDATA%\GoogleChromeDebug"
set "PROFILE=Profile 1"
set "PORT=9222"

:: --- PASO 1: Preparar Chrome en modo debug ---
echo [1/4] Cerrando Chrome (si esta abierto)...
taskkill /IM chrome.exe /F >nul 2>&1
timeout /t 2 /nobreak >nul

echo [2/4] Preparando directorio de depuracion...
if not exist "%DEBUG_DATA%" (
    mklink /J "%DEBUG_DATA%" "%REAL_DATA%" >nul
    echo      Enlace creado: %DEBUG_DATA%
) else (
    echo      Enlace ya existe: %DEBUG_DATA%
)

echo [3/4] Abriendo Chrome con depuracion en puerto %PORT%...
start "" "%CHROME%" ^
    --remote-debugging-port=%PORT% ^
    --user-data-dir="%DEBUG_DATA%" ^
    --profile-directory="%PROFILE%" ^
    --no-first-run ^
    --no-default-browser-check ^
    --disable-background-mode

echo.
echo Chrome abierto con tu perfil. Inicia sesion en Falcon si es necesario.
echo Cuando estes listo y el dashboard haya cargado, presiona cualquier tecla...
echo.
pause

:: --- PASO 2: Capturas de Falcon ---
echo.
echo [1/3] Tomando capturas de Falcon...
echo       Script: falcon_screenshots_v2.py
echo.
python falcon_screenshots_v2.py
if errorlevel 1 (
    echo.
    echo [ERROR] El script de capturas termino con un error.
    echo         Revisa la salida anterior y vuelve a intentarlo.
    echo.
    pause
    exit /b 1
)

echo.
echo [OK] Capturas completadas.
echo.

:: --- PASO 3: Generacion de tablas Excel ---
echo [2/3] Generando tablas Excel...
echo       Script: generar_tablas.py
echo.
python generar_tablas.py
if errorlevel 1 (
    echo.
    echo [ERROR] El script de tablas termino con un error.
    echo         Revisa la salida anterior y vuelve a intentarlo.
    echo.
    pause
    exit /b 1
)

echo.
echo [OK] Tablas generadas en Exceles\
echo.

:: --- PASO 4: Generacion del reporte Word ---
echo [3/3] Generando reporte Word...
echo       Script: generar_reporte_word.py
echo.
python generar_reporte_word.py
if errorlevel 1 (
    echo.
    echo [ERROR] El script del reporte Word termino con un error.
    echo         Revisa la salida anterior y vuelve a intentarlo.
    echo.
    pause
    exit /b 1
)

echo.
echo =====================================================
echo   Proceso completado exitosamente.
echo   Revisa la carpeta Entregables\ para el reporte
echo   final y los exceles listos.
echo =====================================================
echo.
pause
