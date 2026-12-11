param([switch]$Cli)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
try {
    $venvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    $versionCheck = 'import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)'
    if (Test-Path -LiteralPath $venvPython) {
        & $venvPython -c $versionCheck
        if ($LASTEXITCODE -ne 0) { throw 'The existing .venv requires Python 3.11 or newer. Rename .venv and retry.' }
    } else {
        $candidates = @(
            @{Name='py'; Args=@('-3.14')}, @{Name='py'; Args=@('-3.13')},
            @{Name='py'; Args=@('-3.12')}, @{Name='py'; Args=@('-3.11')},
            @{Name='python'; Args=@()}, @{Name='python3'; Args=@()},
            @{Name=(Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'); Args=@()}
        )
        $found = $false
        foreach ($candidate in $candidates) {
            $command = Get-Command $candidate.Name -ErrorAction SilentlyContinue
            if (-not $command) { continue }
            if ($command.Source -like '*\Microsoft\WindowsApps\*') { continue }
            $pythonArgs = $candidate.Args
            try { & $command.Source @pythonArgs -c $versionCheck 2>$null }
            catch { continue }
            if ($LASTEXITCODE -eq 0) {
                & $command.Source @pythonArgs -m venv .venv
                if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python environment.' }
                $found = $true
                break
            }
        }
        if (-not $found) { throw 'Install Python 3.11 or newer from python.org, then run this launcher again.' }
    }
    $dependencyCheck = @'
import importlib.metadata as m
try:
    valid = m.version("cryptography") == "51.0.1"
except m.PackageNotFoundError:
    valid = False
raise SystemExit(0 if valid else 1)
'@
    $dependencyCheck | & $venvPython -
    if ($LASTEXITCODE -ne 0) {
        Write-Host 'Installing dependencies. Internet is needed for this first setup.'
        & $venvPython -m pip install -r requirements.txt
        if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. Check the connection and retry.' }
    }
    if ($Cli) { & $venvPython app.py }
    else { & $venvPython web_app.py --port 0 }
    if ($LASTEXITCODE -ne 0) { throw 'PasswordManager stopped with an error.' }
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    Read-Host 'Press Enter to close'
    exit 1
}
