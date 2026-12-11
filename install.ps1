param([string]$Username = 'associate', [switch]$SkipUser, [switch]$SkipModelDownload)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    py -3.11 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.11 is required. Install it from python.org and run this command again.' }
}
$pythonExe = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
@'
import ssl,pathlib
certs=[]
for name in ('ROOT','CA'):
 for cert,encoding,trust in ssl.enum_certificates(name):
  if encoding=='x509_asn':certs.append(ssl.DER_cert_to_PEM_cert(cert))
pathlib.Path('.venv/windows-ca.pem').write_text(''.join(certs))
'@ | & $pythonExe -
$env:PIP_CERT = Join-Path $PSScriptRoot '.venv\windows-ca.pem'
$env:SSL_CERT_FILE = $env:PIP_CERT
$env:REQUESTS_CA_BUNDLE = $env:PIP_CERT
$requirementsFile = if (Test-Path -LiteralPath 'requirements-lock.txt') { 'requirements-lock.txt' } else { 'requirements.txt' }
if (Test-Path -LiteralPath 'wheelhouse') {
    & $pythonExe -m pip install --no-index --find-links wheelhouse -r $requirementsFile
} else {
    & $pythonExe -m pip install --timeout 120 --retries 5 -r $requirementsFile
}
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. Review the error above; no corpus reset was performed.' }
if ($SkipUser) { & $pythonExe -m app.setup --skip-user } else { & $pythonExe -m app.setup --username $Username }
if ($LASTEXITCODE -ne 0) { throw 'Account setup failed.' }
if (-not $SkipModelDownload) {
    & $pythonExe -c "from app.retrieval import load_embedder,load_reranker; from app.config import load_config; c=load_config(); load_embedder(c.embedding.model_name); load_reranker(c.reranker.model_name) if c.reranker.enabled else None; print('Local retrieval models ready.')"
    if ($LASTEXITCODE -ne 0) { throw 'Embedding model download failed. Check network access, then rerun the installer.' }
}
Write-Output 'Installation ready. Run .\start.ps1 and open http://127.0.0.1:8000.'
Write-Output 'The configured LLM endpoint must be running before asking questions. See README.md.'
