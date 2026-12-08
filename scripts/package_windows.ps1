$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$distributionDirectory = Join-Path $repoRoot "dist\AuditoriaMagazan"
$executablePath = Join-Path $distributionDirectory "AuditoriaMagazan.exe"
$installerPath = Join-Path $repoRoot "dist\AuditoriaMagazan-Setup.exe"
$distDirectory = Join-Path $repoRoot "dist"
$zipPath = Join-Path $distDirectory "AuditoriaMagazan-Windows.zip"
$checksumPath = Join-Path $distDirectory "SHA256SUMS.txt"

if (-not (Test-Path -LiteralPath $executablePath -PathType Leaf)) { throw "Executável não encontrado: $executablePath" }
if (-not (Test-Path -LiteralPath $installerPath -PathType Leaf)) { throw "Instalador não encontrado: $installerPath" }
if (-not (Get-ChildItem -LiteralPath $distributionDirectory -File -Recurse)) { throw "A pasta de distribuição está vazia." }

if (Test-Path -LiteralPath $zipPath) { Remove-Item -LiteralPath $zipPath -Force }
Compress-Archive -Path $distributionDirectory -DestinationPath $zipPath -CompressionLevel Optimal

$zipHash = (Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash.ToLowerInvariant()
$exeHash = (Get-FileHash -LiteralPath $executablePath -Algorithm SHA256).Hash.ToLowerInvariant()
$installerHash = (Get-FileHash -LiteralPath $installerPath -Algorithm SHA256).Hash.ToLowerInvariant()
@(
    "$installerHash  AuditoriaMagazan-Setup.exe"
    "$zipHash  AuditoriaMagazan-Windows.zip"
    "$exeHash  AuditoriaMagazan/AuditoriaMagazan.exe"
) | Set-Content -LiteralPath $checksumPath -Encoding ascii

Write-Output "Instalador: $installerPath"
Write-Output "Pacote portátil: $zipPath"
Write-Output "SHA-256 Setup: $installerHash"
Write-Output "SHA-256 ZIP: $zipHash"
Write-Output "SHA-256 EXE: $exeHash"
