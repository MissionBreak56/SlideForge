@echo off
setlocal
cd /d "%~dp0"
set "APP=%~dp0dist_dark_gpu\SlideForge\SlideForge.exe"
if not exist "%APP%" (
    echo A nova versao ainda nao foi compilada.
    echo Execute BUILD_EXE.bat primeiro.
    pause
    exit /b 1
)
start "" "%APP%"