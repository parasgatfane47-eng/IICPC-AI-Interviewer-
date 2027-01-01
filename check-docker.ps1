param(
    [string]$Kit,
    [string]$Scripts,
    [string]$Python
)
$ErrorActionPreference = 'Stop'
$parent = Split-Path -Parent $PSScriptRoot
if (-not $Kit) {
    $kits = @(Get-Item -Path "$parent\Asys*\*\*\starter-kit" -ErrorAction SilentlyContinue)
    if ($kits.Count -ne 1) { throw 'Pass -Kit with the original starter-kit directory.' }
    $Kit = $kits[0].FullName
}
$Kit = (Resolve-Path -LiteralPath $Kit).Path
if (-not (Test-Path -LiteralPath "$Kit\harness")) { throw 'Missing harness folder under the selected kit.' }
if (-not $Python) {
    $Python = Join-Path $parent 'backend\.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $Python)) { $Python = (Get-Command python.exe).Source }
}
if (-not (Get-Command docker.exe -ErrorAction SilentlyContinue)) {
    $env:Path = "$env:ProgramFiles\Docker\Docker\resources\bin;$env:Path"
}
if (-not $Scripts) {
    $previous = Join-Path $parent 'backend\reports\day12_20261223_125849_787487'
    if (Test-Path -LiteralPath "$previous\candidate_01.json") { $Scripts = $previous }
}
$options = @()
if ($Scripts) { $options = @('--scripts',(Resolve-Path -LiteralPath $Scripts).Path) }
Push-Location -LiteralPath $PSScriptRoot
try {
    & $Python -c "import subprocess,sys
try:
    result = subprocess.run(['docker','version','--format','{{.Server.Version}}'],timeout=20)
    sys.exit(result.returncode)
except subprocess.TimeoutExpired:
    sys.exit(124)"
    if ($LASTEXITCODE) { throw 'Docker engine unavailable. Finish any pending Windows restart, open Docker Desktop with Linux containers and wait until the engine is ready.' }
    docker.exe build -t submission .
    if ($LASTEXITCODE) { throw 'Image build failed.' }
    & $Python -X utf8 validate.py $Kit --engine docker --repro @options
    if ($LASTEXITCODE) { throw 'Validation failed. Check the run folder printed above.' }
} finally {
    Pop-Location
}
