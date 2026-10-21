@echo off
chcp 65001 >nul
echo ====================================
echo  ordenarCarpetas - File Organizer
echo ====================================

:: This .bat lives at CodigosJava/ level, src/ is one level down
cd /d "%~dp0src"

:: Compile
echo Compiling...
javac -encoding UTF-8 ordenarCarpetas.java
if %errorlevel% neq 0 (
    echo [ERROR] Compilation failed.
    pause
    exit /b 1
)

:: Run
echo Running...
java -Duser.dir="%~dp0src" ordenarCarpetas

echo.
pause