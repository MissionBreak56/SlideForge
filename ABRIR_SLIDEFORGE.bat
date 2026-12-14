@echo off
setlocal
cd /d "%~dp0"
set "APP=%~dp0dist\SlideForge\SlideForge.exe"
if not exist "%APP%" (
    echo A versao otimizada ainda nao foi compilada.
    echo Execute BUILD_EXE.bat primeiro.
    pause
    exit /b 1
)
start "" "%APP%"