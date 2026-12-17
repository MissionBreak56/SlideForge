@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo ERRO: ambiente Python .venv nao encontrado.
    echo Crie com: py -3.11 -m venv .venv ^&^& .venv\Scripts\activate ^&^& pip install -r requirements-dev.txt
    pause
    exit /b 1
)

if not exist "runtime\llama\llama-server.exe" (
    echo ERRO: runtime\llama\llama-server.exe nao encontrado.
    pause
    exit /b 1
)

call ".venv\Scripts\activate.bat"
set "VER="
for /f "tokens=2 delims==" %%a in ('findstr /b "__version__" version.py') do set VER=%%a
set VER=%VER: =%
set VER=%VER:"=%
python -m PyInstaller --noconfirm --clean --distpath "dist\SlideForge-%VER%" --workpath "build\SlideForge-%VER%" SlideForge.spec
if errorlevel 1 (
    echo.
    echo FALHA NA COMPILACAO.
    pause
    exit /b 1
)

echo.
echo BUILD CONCLUIDO:
echo %CD%\dist\SlideForge-%VER%\SlideForge\SlideForge.exe
pause
