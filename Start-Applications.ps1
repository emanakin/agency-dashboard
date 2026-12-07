param([int]$Port = 8787)
$ErrorActionPreference = 'Stop'
$projectRoot = $PSScriptRoot
$pythonExecutable = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonExecutable)) {
    python -m venv (Join-Path $projectRoot '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'Could not create Python environment.' }
}
& $pythonExecutable -c 'import playwright, PIL'
if ($LASTEXITCODE -ne 0) {
    & $pythonExecutable -m pip install -r (Join-Path $projectRoot 'applications\requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Could not install application dependencies.' }
}
& $pythonExecutable (Join-Path $projectRoot 'applications\app.py') --port $Port
