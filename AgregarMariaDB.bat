@echo off
set JAVA_HOME=%~dp0portable-java\jdk-21.0.11+10
set PATH=%JAVA_HOME%\bin;%PATH%

echo Compilando AgregarBD.java...
javac -cp "lib/*" src/AgregarBD.java
if errorlevel 1 (
    echo Error de compilacion.
    pause
    exit /b 1
)

echo Ejecutando AgregarBD...
java -cp "src;lib/*" AgregarBD
pause