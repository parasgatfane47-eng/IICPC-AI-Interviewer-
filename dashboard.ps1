param(
    [string]$Kit = $env:STARTER_KIT_DIR,
    [switch]$Setup,
    [switch]$Demo,
    [ValidateRange(1024,65535)][int]$Port = 8091
)
$ErrorActionPreference = "Stop"
Push-Location -LiteralPath $PSScriptRoot
try {
    if ($Kit) {
        if (-not (Test-Path -LiteralPath (Join-Path $Kit 'ranking/job_description.md'))) {
            throw 'Pass -Kit the original starter-kit directory containing ranking, harness and candidates.'
        }
        $env:STARTER_KIT_DIR = (Resolve-Path -LiteralPath $Kit).Path
    }
    $python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if ($Setup) {
        if (-not (Test-Path -LiteralPath $python)) {
            python.exe -m venv .venv
            if ($LASTEXITCODE) { throw 'Creating the Python environment failed.' }
        }
        & $python -m pip install -r backend/requirements.txt
        if ($LASTEXITCODE) { throw 'Installing Python dependencies failed.' }
        npm.cmd --prefix frontend ci --no-audit --no-fund
        if ($LASTEXITCODE) { throw 'Installing the frontend dependencies failed.' }
        npm.cmd --prefix frontend run build
        if ($LASTEXITCODE) { throw 'Building the dashboard failed.' }
    }
    if (-not (Test-Path -LiteralPath $python) -or -not (Test-Path -LiteralPath 'frontend/dist/index.html')) {
        throw 'Use -Setup on the first run.'
    }
    if ($Port -eq 5173) { throw 'Port 5173 is reserved for the frontend development server.' }
    $env:INTERVIEW_MODE = if ($Demo) { "demo" } else { "ollama" }
    $env:INTERVIEW_CPU = "1"
    Write-Host "Dashboard http://127.0.0.1:$Port/#competition"
    & $python -m uvicorn backend.main:app --host 127.0.0.1 --port $Port
    if ($LASTEXITCODE) { throw 'Dashboard stopped. Check the server output above.' }
} finally {
    Pop-Location
}
