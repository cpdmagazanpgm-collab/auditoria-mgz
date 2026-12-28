$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$runtimeDirectory = Join-Path $repoRoot "dist\AuditoriaMagazan\_internal"
$pillowDirectory = Join-Path $runtimeDirectory "PIL"
$reportlabDirectory = Join-Path $runtimeDirectory "reportlab"

if (-not (Test-Path -LiteralPath $pillowDirectory -PathType Container)) {
    throw "Pillow não foi incluído no aplicativo: $pillowDirectory"
}
if (-not (Test-Path -LiteralPath $reportlabDirectory -PathType Container)) {
    throw "ReportLab não foi incluído no aplicativo: $reportlabDirectory"
}
if (-not (Get-ChildItem -LiteralPath $pillowDirectory -Filter "_imaging*.pyd" -File)) {
    throw "O módulo nativo do Pillow não foi incluído em: $pillowDirectory"
}

Write-Output "Dependências de PDF verificadas no pacote: Pillow e ReportLab."
