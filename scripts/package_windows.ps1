$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$distributionDirectory = Join-Path $repoRoot "dist\AuditoriaMagazan"
$executablePath = Join-Path $distributionDirectory "AuditoriaMagazan.exe"
$distDirectory = Join-Path $repoRoot "dist"
$zipPath = Join-Path $distDirectory "AuditoriaMagazan-Windows.zip"
$checksumPath = Join-Path $distDirectory "SHA256SUMS.txt"

if (-not (Test-Path -LiteralPath $executablePath -PathType Leaf)) {
    throw "Executável não encontrado: $executablePath"
}

$files = Get-ChildItem -LiteralPath $distributionDirectory -File -Recurse
if (-not $files) {
    throw "A pasta de distribuição está vazia."
}

if (Test-Path -LiteralPath $zipPath) {
    Remove-Item -LiteralPath $zipPath -Force
}

Compress-Archive -Path $distributionDirectory -DestinationPath $zipPath -CompressionLevel Optimal
$hash = (Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash.ToLowerInvariant()
Set-Content -LiteralPath $checksumPath -Value "$hash  AuditoriaMagazan-Windows.zip" -Encoding ascii

Write-Output "Pacote: $zipPath"
Write-Output "SHA-256: $hash"
