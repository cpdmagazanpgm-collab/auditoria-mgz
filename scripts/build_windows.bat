@echo off
setlocal
cd /d "%~dp0.."

if not exist ".venv\Scripts\python.exe" py -m venv .venv
if errorlevel 1 exit /b 1

".venv\Scripts\python.exe" -m pip install -r requirements-build.txt
if errorlevel 1 exit /b 1

".venv\Scripts\python.exe" scripts\version_info.py
if errorlevel 1 exit /b 1

".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onedir --windowed --noupx ^
  --version-file build\version_info.txt ^
  --exclude-module numpy --exclude-module PIL --exclude-module reportlab.graphics ^
  --name AuditoriaMagazan src\auditoria_magazan.py
if errorlevel 1 exit /b 1

echo.
echo Aplicativo criado em: dist\AuditoriaMagazan\AuditoriaMagazan.exe
endlocal
