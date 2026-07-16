$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root

$source = (Resolve-Path "dist_build_v2_20260711_001953\MSMECashFlowProjectionAppV2").Path
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$distRoot = Join-Path $root ("dist_build_v2_modern_" + $timestamp)
$bundle = Join-Path $distRoot "MSMECashFlowProjectionAppV2"
New-Item -ItemType Directory -Path $distRoot -Force | Out-Null
Copy-Item -LiteralPath $source -Destination $bundle -Recurse

$internal = (Resolve-Path (Join-Path $bundle "_internal")).Path
Copy-Item -LiteralPath "app_v2.py","database.py","models.py" -Destination $internal -Force
Copy-Item -Path "msme_cashflow_app\*" -Destination (Join-Path $internal "msme_cashflow_app") -Recurse -Force
Copy-Item -Path "msme_cashflow_app_v2\*" -Destination (Join-Path $internal "msme_cashflow_app_v2") -Recurse -Force
Copy-Item -LiteralPath ".streamlit" -Destination $bundle -Recurse -Force

$bytecodeCaches = Get-ChildItem -LiteralPath $internal -Directory -Recurse -Filter "__pycache__"
foreach ($cache in $bytecodeCaches) {
    if (-not $cache.FullName.StartsWith($internal, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to remove bytecode outside V2 bundle: $($cache.FullName)"
    }
    Remove-Item -LiteralPath $cache.FullName -Recurse -Force
}

$data = Join-Path $bundle "data"
New-Item -ItemType Directory -Path $data -Force | Out-Null
Get-ChildItem -LiteralPath $data -Filter "*.db" -File -ErrorAction SilentlyContinue | Remove-Item -Force
Write-Output $bundle
