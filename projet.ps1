param([ValidateSet("setup","init-pg","cycle","controle","parcours","init-mongo","cycle-mongo","integrite-test","validation-bench","benchmarks")][string]$Action="setup")
$ErrorActionPreference="Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    $python312 = $null
    try {
        $launcherPython = (& py -3.12 -c "import sys; print(sys.executable)" 2>$null).Trim()
        if ($launcherPython -and (Test-Path $launcherPython)) { $python312 = $launcherPython }
    } catch { }
    if (-not $python312) {
        $standardPython = Join-Path $env:LocalAppData "Programs\Python\Python312\python.exe"
        if (Test-Path $standardPython) { $python312 = $standardPython }
    }
    if (-not $python312) { throw "Installer Python 3.12 avec le lanceur py ou depuis python.org." }
    & $python312 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Création de l'environnement Python impossible." }
}
$python = ".venv\Scripts\python.exe"
if (-not (Test-Path .venv\folio-ok) -or ((Get-Item requirements.txt).LastWriteTime -gt (Get-Item .venv\folio-ok).LastWriteTime)) {
    & $python -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw "Installation Python impossible." }
    Set-Content .venv\folio-ok "ok"
}
& $python local.py $Action
exit $LASTEXITCODE
