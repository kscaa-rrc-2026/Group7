$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
$output = Join-Path $root "docs\final_exec_screenshots"
New-Item -ItemType Directory -Path $output -Force | Out-Null

$v1Root = (Get-ChildItem -Directory "dist_build_20*" | Where-Object { $_.Name -notlike "dist_build_v*" } | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
$v2Root = (Get-ChildItem -Directory "dist_build_v2_modern_*" | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
$apps = @(
    @{ Version = "V1"; Bundle = Join-Path $v1Root "MSMECashFlowProjectionApp"; Exe = "MSMECashFlowProjectionApp.exe"; Port = 8501; Debug = 9241; Expected = "See the cash position before it becomes a problem."; Screenshot = "V1-executable.png" },
    @{ Version = "V2"; Bundle = Join-Path $v2Root "MSMECashFlowProjectionAppV2"; Exe = "MSMECashFlowProjectionAppV2.exe"; Port = 8502; Debug = 9242; Expected = "Turn a projected cash gap into an owned action."; Screenshot = "V2-executable.png" }
)

foreach ($app in $apps) {
    $bundle = (Resolve-Path $app.Bundle).Path
    $caches = Get-ChildItem -LiteralPath (Join-Path $bundle "_internal") -Directory -Recurse -Filter "__pycache__"
    if ($caches.Count -ne 0) { throw "$($app.Version) contains stale bytecode caches." }
    $env:BROWSER = "none"
    $process = Start-Process -FilePath (Join-Path $bundle $app.Exe) -WindowStyle Hidden -PassThru
    try {
        $ready = $false
        for ($attempt = 0; $attempt -lt 45; $attempt++) {
            try {
                if ((Invoke-WebRequest -Uri "http://127.0.0.1:$($app.Port)" -UseBasicParsing -TimeoutSec 1).StatusCode -eq 200) { $ready = $true; break }
            } catch { Start-Sleep -Milliseconds 500 }
        }
        if (-not $ready) { throw "$($app.Version) executable did not become ready." }
        python tools\capture_app_screenshot.py --edge $edge --url "http://127.0.0.1:$($app.Port)/" --expected $app.Expected --destination (Join-Path $output $app.Screenshot) --debug-port $app.Debug
        if ($LASTEXITCODE -ne 0) { throw "$($app.Version) screenshot validation failed." }
        Write-Output "$($app.Version)_EXECUTABLE_UI=modern"
    } finally {
        Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 500
        Get-ChildItem -LiteralPath (Join-Path $bundle "data") -Filter "*.db" -File -ErrorAction SilentlyContinue | Remove-Item -Force
    }
}
