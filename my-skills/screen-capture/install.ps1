# Set up and check a Windows machine for the screen-capture skill.
#
#   .\install.ps1 -Check        report only, change nothing
#   .\install.ps1               set up what is missing
#   .\install.ps1 -Pillow       also install Pillow (faster crops) with pip --user
#   .\install.ps1 -To <dir>     copy the skill to <dir> first (old copy -> <dir>.bak-<time>)
#
# Run with: powershell -ExecutionPolicy Bypass -File .\install.ps1 [options]
param(
    [switch]$Check,
    [switch]$Pillow,
    [string]$To = ""
)
$ErrorActionPreference = "Stop"
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Missing = 0
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8   # what the Python scripts write

function Ok($m)   { Write-Host "  ok      $m" -ForegroundColor Green }
function Warn($m) { Write-Host "  missing $m" -ForegroundColor Yellow; $script:Missing++ }
function Info($m) { Write-Host "  $m" }

# ---------------------------------------------------------------- copy
if ($To) {
    $To = [System.IO.Path]::GetFullPath($To)
    Write-Host "==> Copy skill to $To"
    if ($To -eq $Here) { Ok "already there" }
    elseif ($Check) { Info "would copy $Here -> $To" }
    else {
        if (Test-Path $To) {
            $bak = "$To.bak-" + (Get-Date -Format "yyyyMMdd-HHmmss")
            Move-Item $To $bak; Info "old copy moved to $bak"
        }
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $To) | Out-Null
        Copy-Item -Recurse $Here $To
        Get-ChildItem -Path $To -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
        Ok "copied"; $Here = $To
    }
}

# ---------------------------------------------------------------- python
Write-Host "==> Python"
$PyExe = $null; $PyArgs = @()
foreach ($c in @("py -3", "python", "python3")) {
    $parts = $c.Split(" ")
    $exe = $parts[0]; $pre = @($parts | Select-Object -Skip 1)
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
    try {
        $v = & $exe @pre -c "import sys; print('%d.%d' % sys.version_info[:2]); sys.exit(sys.version_info < (3, 8))" 2>$null
        if ($LASTEXITCODE -eq 0) { $PyExe = $exe; $PyArgs = $pre; Ok "Python $v ($c)"; break }
    } catch { }
}
if (-not $PyExe) {
    Warn "Python 3.8+ : install from https://www.python.org/downloads/ or: winget install Python.Python.3.12"
    Write-Host "`nDone, Python is needed for the rest." ; exit 1
}
function RunPy {
    # With "Stop", Windows PowerShell 5.1 ends the script when Python writes to a redirected stderr.
    $ErrorActionPreference = "Continue"
    & $script:PyExe @script:PyArgs @args
}

RunPy -c "import PIL" 2>$null
if ($LASTEXITCODE -eq 0) { Ok "Pillow (fast crops and capture)" }
elseif ($Pillow -and -not $Check) {
    RunPy -m pip install --user pillow
    if ($LASTEXITCODE -eq 0) { Ok "Pillow installed" } else { Warn "Pillow: pip install failed" }
}
else { Info "optional: Pillow makes crops faster: .\install.ps1 -Pillow  (or: py -m pip install --user pillow)" }

Write-Host "==> Windows"
Ok "window focus: Win32 (built in)"
if (Get-Command powershell -ErrorAction SilentlyContinue) { Ok "screenshot fallback: PowerShell System.Drawing" }

# ---------------------------------------------------------------- self test
Write-Host "==> Self test"
$Sc = Join-Path $Here "scripts"
$out = RunPy (Join-Path $Sc "capture.py") --monitors 2>&1
if ($LASTEXITCODE -eq 0) {
    $mons = ($out | Out-String | ConvertFrom-Json).monitors | ForEach-Object { "$($_.name) $($_.width)x$($_.height)" }
    Ok ("monitors: " + ($mons -join ", "))
} else { Warn "capture.py --monitors: $out" }
$out = RunPy (Join-Path $Sc "open_app.py") --list 2>&1
if ($LASTEXITCODE -eq 0) { Ok ("windows visible: " + ($out | Out-String | ConvertFrom-Json).windows.Count) }
else { Warn "open_app.py --list: $out" }
Get-ChildItem -Path $Here -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

Write-Host ""
if ($Missing) { Write-Host "Done, $Missing item(s) missing (see above)."; exit 1 }
Write-Host "Ready. Try: py $Sc\shot.py --app notepad"
