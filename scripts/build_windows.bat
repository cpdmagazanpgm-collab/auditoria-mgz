@echo off
setlocal
cd /d "%~dp0.."

if not exist ".venv\Scripts\python.exe" py -m venv .venv
if errorlevel 1 exit /b 1

".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 exit /b 1

".venv\Scripts\python.exe" -m pip install -r requirements-build.txt
if errorlevel 1 exit /b 1

if not defined APP_VERSION set "APP_VERSION=0.1.0"
".venv\Scripts\python.exe" scripts\write_version_info.py "%APP_VERSION%" "build\AuditoriaMagazan-version.txt"
if errorlevel 1 exit /b 1

".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onedir --windowed ^
  --version-file "build\AuditoriaMagazan-version.txt" ^
  --exclude-module numpy --exclude-module PIL --exclude-module reportlab.graphics ^
  --name AuditoriaMagazan src\auditoria_magazan.py
if errorlevel 1 exit /b 1

powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\package_windows.ps1"
if errorlevel 1 exit /b 1

echo.
echo Aplicativo criado em: dist\AuditoriaMagazan\AuditoriaMagazan.exe
echo Pacote criado em: dist\AuditoriaMagazan-Windows.zip
echo Hash SHA-256: dist\SHA256SUMS.txt
endlocal
