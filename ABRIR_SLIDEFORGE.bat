@echo off
setlocal
cd /d "%~dp0"
set "APP=%~dp0dist\SlideForge-2.5.0\SlideForge\SlideForge.exe"

if not exist "%APP%" (
    echo O pacote SlideForge 2.5.0 nao foi encontrado.
    echo Execute BUILD_EXE.bat para compilar a versao local.
    pause
    exit /b 1
)

tasklist /FI "IMAGENAME eq SlideForge.exe" 2>nul | find /I "SlideForge.exe" >nul
if not errorlevel 1 (
    echo.
    echo O SlideForge ja esta em execucao.
    echo Encerre o SlideForge pelo menu da bandeja: Sair.
    echo Depois execute este arquivo novamente.
    pause
    exit /b 2
)

start "" "%APP%"
