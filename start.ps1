param([int]$Port = 8000, [string]$BindAddress = '127.0.0.1')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$pythonExe = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonExe)) { throw 'Run .\install.ps1 first.' }
if (Test-Path -LiteralPath '.venv\windows-ca.pem') {
    $env:SSL_CERT_FILE = Join-Path $PSScriptRoot '.venv\windows-ca.pem'
    $env:REQUESTS_CA_BUNDLE = $env:SSL_CERT_FILE
}
& $pythonExe -m uvicorn app.main:app --host $BindAddress --port $Port
