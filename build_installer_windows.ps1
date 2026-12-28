$ErrorActionPreference = "Stop"

Write-Host "ScreenChurch - build completo: EXE + instalador Inno Setup" -ForegroundColor Cyan

# Single source of truth for the application version (the .iss reads it too).
$appVersion = (Get-Content (Join-Path $PSScriptRoot "VERSION") -TotalCount 1).Trim()
Write-Host "Versao do app: $appVersion" -ForegroundColor Cyan

Write-Host "1/3 - Gerando executavel com PyInstaller..." -ForegroundColor Cyan
& "$PSScriptRoot\build_windows.ps1"

Write-Host "2/3 - Localizando Inno Setup Compiler (ISCC.exe)..." -ForegroundColor Cyan
$isccCandidates = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LocalAppData\Programs\Inno Setup 6\ISCC.exe"
)
$iscc = $isccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-not $iscc) {
    throw "ISCC.exe nao encontrado. Instale o Inno Setup 6 e rode este script novamente."
}

Write-Host "3/3 - Gerando instalador..." -ForegroundColor Cyan
& $iscc "$PSScriptRoot\installer\ScreenChurch.iss"
if ($LASTEXITCODE -ne 0) { throw "O Inno Setup falhou (codigo $LASTEXITCODE)." }

$setup = "$PSScriptRoot\installer\Output\ScreenChurch_Setup_v$appVersion.exe"
Write-Host "OK: instalador gerado em $setup" -ForegroundColor Green
Write-Host "SHA-256: $((Get-FileHash $setup -Algorithm SHA256).Hash)" -ForegroundColor Green
Write-Host "Observacao: em maquinas de uso, instale tambem o VLC Media Player 64-bit." -ForegroundColor Yellow
