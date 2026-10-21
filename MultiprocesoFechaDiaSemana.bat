@echo off

set JAVA_HOME=%~dp0portable-java\jdk-21.0.11+10
set PATH=%JAVA_HOME%\bin;%PATH%

javac -cp "lib/*" src\AgregarFechaDiaSemana.java src\MultiProcesoAgregarFechaDiaSemana.java

if errorlevel 1 pause & exit /b

java -cp "lib/*;src" MultiProcesoAgregarFechaDiaSemana

pause