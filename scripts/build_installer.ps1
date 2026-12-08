$ErrorActionPreference = "Stop"

param(
    [string]$AppVersion = "0.1.0"
)

$repoRoot = Split-Path -Parent $PSScriptRoot
$scriptPath = Join-Path $repoRoot "packaging\AuditoriaMagazan.iss"
$exePath = Join-Path $repoRoot "dist\AuditoriaMagazan\AuditoriaMagazan.exe"
$outputPath = Join-Path $repoRoot "dist\AuditoriaMagazan-Setup.exe"

if (-not (Test-Path -LiteralPath $exePath -PathType Leaf)) {
    throw "Executável principal não encontrado: $exePath"
}
if (-not (Test-Path -LiteralPath $scriptPath -PathType Leaf)) {
    throw "Script do instalador não encontrado: $scriptPath"
}

$compiler = (Get-Command "ISCC.exe" -ErrorAction SilentlyContinue).Source
if (-not $compiler) {
    $programFilesX86 = [Environment]::GetEnvironmentVariable("ProgramFiles(x86)")
    $candidates = @(
        (Join-Path $programFilesX86 "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe")
    ) | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) }
    $compiler = $candidates | Select-Object -First 1
}

if (-not $compiler) {
    throw "Inno Setup 6 não encontrado. Instale o Inno Setup 6 ou use o workflow GitHub Actions."
}

if (Test-Path -LiteralPath $outputPath) {
    Remove-Item -LiteralPath $outputPath -Force
}

Write-Output "Compilando instalador Auditoria Magazan versão $AppVersion..."
& $compiler "/DAppVersion=$AppVersion" $scriptPath
if ($LASTEXITCODE -ne 0) {
    throw "O compilador Inno Setup retornou código $LASTEXITCODE."
}
if (-not (Test-Path -LiteralPath $outputPath -PathType Leaf)) {
    throw "O instalador não foi gerado no caminho esperado: $outputPath"
}

Write-Output "Instalador criado: $outputPath"
