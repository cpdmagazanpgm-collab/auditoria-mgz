@echo off
setlocal
cd /d "%~dp0"

py -m pip install -r requirements-build.txt
if errorlevel 1 exit /b 1

py -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --exclude-module numpy --exclude-module PIL --exclude-module reportlab.graphics ^
  --name AuditoriaMagazan auditoria_magazan.py
if errorlevel 1 exit /b 1

echo.
echo Aplicativo criado em: dist\AuditoriaMagazan.exe
endlocal
