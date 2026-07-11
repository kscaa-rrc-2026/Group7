$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root

$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$distRoot = Join-Path $root ("dist_build_v2_" + $timestamp)

python -m PyInstaller `
  --noconfirm `
  --clean `
  --name MSMECashFlowProjectionAppV2 `
  --onedir `
  --distpath $distRoot `
  --collect-all streamlit `
  --collect-all plotly `
  --hidden-import pandas `
  --hidden-import sqlalchemy `
  --hidden-import statsmodels `
  --hidden-import sklearn `
  --add-data "app_v2.py;." `
  --add-data "database.py;." `
  --add-data "models.py;." `
  --add-data "msme_cashflow_app;msme_cashflow_app" `
  --add-data "msme_cashflow_app_v2;msme_cashflow_app_v2" `
  --add-data ".streamlit;.streamlit" `
  run_app_v2.py

$bundleRoot = (Resolve-Path (Join-Path $distRoot "MSMECashFlowProjectionAppV2")).Path
$internalRoot = (Resolve-Path (Join-Path $bundleRoot "_internal")).Path
$bytecodeCaches = Get-ChildItem -LiteralPath $internalRoot -Directory -Recurse -Filter "__pycache__"
foreach ($cache in $bytecodeCaches) {
  if (-not $cache.FullName.StartsWith($internalRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Refusing to remove bytecode cache outside the V2 bundle: $($cache.FullName)"
  }
  Remove-Item -LiteralPath $cache.FullName -Recurse -Force
}
Write-Output $bundleRoot
