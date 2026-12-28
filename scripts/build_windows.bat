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
set "VERSION_INFO=%TEMP%\AuditoriaMagazan-version.txt"
".venv\Scripts\python.exe" scripts\write_version_info.py "%APP_VERSION%" "%VERSION_INFO%"
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onedir --windowed ^
  --version-file "%VERSION_INFO%" ^
  --exclude-module numpy --collect-all PIL --collect-all reportlab ^
  --name AuditoriaMagazan src\auditoria_magazan.py
if errorlevel 1 exit /b 1
if exist "%VERSION_INFO%" del "%VERSION_INFO%"

powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\verify_pdf_runtime.ps1"
if errorlevel 1 exit /b 1

powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\build_installer.ps1" -AppVersion "%APP_VERSION%"
if errorlevel 1 exit /b 1
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\package_windows.ps1"
if errorlevel 1 exit /b 1

echo.
echo Instalador criado em: dist\AuditoriaMagazan-Setup.exe
echo Pacote portatil criado em: dist\AuditoriaMagazan-Windows.zip
echo Hashes SHA-256: dist\SHA256SUMS.txt
endlocal
