param(
    [Parameter(Mandatory = $true)]
    [string]$TargetPath
)

$ErrorActionPreference = "Stop"

if (-not $env:WINDOWS_CERTIFICATE_BASE64 -or -not $env:WINDOWS_CERTIFICATE_PASSWORD) {
    throw "Secrets de certificado não foram configurados."
}

if (-not (Test-Path -LiteralPath $TargetPath -PathType Leaf)) {
    throw "Arquivo para assinatura não encontrado: $TargetPath"
}

$programFilesX86 = [Environment]::GetEnvironmentVariable("ProgramFiles(x86)")
$sdkRoot = Join-Path $programFilesX86 "Windows Kits\10\bin"
$signtool = Get-ChildItem -Path $sdkRoot -Filter signtool.exe -Recurse -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -match '[\\/]x64[\\/]signtool\.exe$' } |
    Sort-Object FullName -Descending |
    Select-Object -First 1 -ExpandProperty FullName

if (-not $signtool) {
    throw "SignTool.exe não foi encontrado no runner Windows."
}

$certificatePath = Join-Path $env:RUNNER_TEMP "auditoria-magazan-signing.pfx"
try {
    $certificateBytes = [Convert]::FromBase64String($env:WINDOWS_CERTIFICATE_BASE64)
    [IO.File]::WriteAllBytes($certificatePath, $certificateBytes)

    & $signtool sign /fd SHA256 /td SHA256 /tr http://timestamp.digicert.com /f $certificatePath /p $env:WINDOWS_CERTIFICATE_PASSWORD $TargetPath
    if ($LASTEXITCODE -ne 0) {
        throw "A assinatura Authenticode falhou para: $TargetPath"
    }

    & $signtool verify /pa /v $TargetPath
    if ($LASTEXITCODE -ne 0) {
        throw "A verificação Authenticode falhou para: $TargetPath"
    }
}
finally {
    Remove-Item -LiteralPath $certificatePath -Force -ErrorAction SilentlyContinue
}
