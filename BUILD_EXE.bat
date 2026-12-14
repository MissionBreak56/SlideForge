@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo ERRO: ambiente Python .venv nao encontrado.
    pause
    exit /b 1
)

if not exist "runtime\llama\llama-server.exe" (
    echo ERRO: runtime\llama\llama-server.exe nao encontrado.
    pause
    exit /b 1
)

call ".venv\Scripts\activate.bat"
python -m PyInstaller --noconfirm --clean --windowed --name SlideForge --distpath dist_dark_gpu --workpath build_dark_gpu --collect-all PySide6 --add-data "runtime\llama;runtime\llama" main.py
if errorlevel 1 (
    echo.
    echo FALHA NA COMPILACAO.
    pause
    exit /b 1
)

echo.
echo BUILD CONCLUIDO:
echo %CD%\dist_dark_gpu\SlideForge\SlideForge.exe
pause