param(
    [int]$Port = 8513,
    [string]$OutputDirectory = "docs\v3_demo_screenshots"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root

$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
if (-not (Test-Path -LiteralPath $edge)) {
    $edge = "C:\Program Files\Microsoft\Edge\Application\msedge.exe"
}
if (-not (Test-Path -LiteralPath $edge)) {
    throw "Microsoft Edge was not found."
}

$output = Join-Path $root $OutputDirectory
New-Item -ItemType Directory -Path $output -Force | Out-Null
$stdout = Join-Path $output "streamlit_stdout.log"
$stderr = Join-Path $output "streamlit_stderr.log"

$server = Start-Process -FilePath python -ArgumentList @(
    "-m", "streamlit", "run", "app_v3.py",
    "--server.headless", "true",
    "--server.address", "127.0.0.1",
    "--server.port", "$Port",
    "--browser.gatherUsageStats", "false"
) -RedirectStandardOutput $stdout -RedirectStandardError $stderr -WindowStyle Hidden -PassThru

try {
    $ready = $false
    for ($attempt = 0; $attempt -lt 45; $attempt++) {
        try {
            $response = Invoke-WebRequest -Uri "http://127.0.0.1:$Port" -UseBasicParsing -TimeoutSec 1
            if ($response.StatusCode -eq 200) { $ready = $true; break }
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }
    if (-not $ready) { throw "V3 did not become ready on port $Port." }

    python tools\capture_v3_screenshots.py --app-port $Port --output $output --edge $edge
    if ($LASTEXITCODE -ne 0) { throw "Screenshot capture failed." }
} finally {
    if (Get-Process -Id $server.Id -ErrorAction SilentlyContinue) {
        Stop-Process -Id $server.Id -Force
    }
}
