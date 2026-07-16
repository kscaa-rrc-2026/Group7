$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
$output = Join-Path $root "docs\modern_demo_screenshots"
New-Item -ItemType Directory -Path $output -Force | Out-Null

$apps = @(
    @{ App = "app.py"; Port = 8511; DebugPort = 9231; Expected = "See the cash position before it becomes a problem."; File = "V1-modern-overview.png" },
    @{ App = "app_v2.py"; Port = 8512; DebugPort = 9232; Expected = "Turn a projected cash gap into an owned action."; File = "V2-modern-overview.png" }
)

foreach ($app in $apps) {
    $stdout = Join-Path $output ($app.File + ".stdout.log")
    $stderr = Join-Path $output ($app.File + ".stderr.log")
    $server = Start-Process -FilePath python -ArgumentList @("-m", "streamlit", "run", $app.App, "--server.headless", "true", "--server.address", "127.0.0.1", "--server.port", "$($app.Port)", "--browser.gatherUsageStats", "false") -RedirectStandardOutput $stdout -RedirectStandardError $stderr -WindowStyle Hidden -PassThru
    try {
        $ready = $false
        for ($attempt = 0; $attempt -lt 45; $attempt++) {
            try {
                if ((Invoke-WebRequest -Uri "http://127.0.0.1:$($app.Port)" -UseBasicParsing -TimeoutSec 1).StatusCode -eq 200) { $ready = $true; break }
            } catch { Start-Sleep -Milliseconds 500 }
        }
        if (-not $ready) { throw "$($app.App) did not become ready." }
        python tools\capture_app_screenshot.py --edge $edge --url "http://127.0.0.1:$($app.Port)/" --expected $app.Expected --destination (Join-Path $output $app.File) --debug-port $app.DebugPort
        if ($LASTEXITCODE -ne 0) { throw "Screenshot failed for $($app.App)." }
    } finally {
        Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue
    }
}
