param(
  [string]$PythonVersion = "3.12"
)

Write-Host "Packaging WinterReady Lambda bundle for Python $PythonVersion..." -ForegroundColor Cyan
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$outDir = Join-Path $PSScriptRoot "build"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$stage = Join-Path $outDir "stage"
if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
New-Item -ItemType Directory -Force -Path $stage | Out-Null

# Copy shared source packages (zero duplication with FastAPI)
Copy-Item -Recurse "$root\packages\domain\src\winterready_domain" $stage
Copy-Item -Recurse "$root\packages\simulation\src\winterready_simulation" $stage
Copy-Item -Recurse "$root\packages\cloud-adapters\src\winterready_adapters" $stage
Copy-Item -Recurse "$root\apps\api\src\winterready_api" $stage

$zipPath = Join-Path $outDir "winterready-api.zip"
if (Test-Path $zipPath) { Remove-Item -Force $zipPath }
Compress-Archive -Path "$stage\*" -DestinationPath $zipPath -Force
$sizeMb = [Math]::Round((Get-Item $zipPath).Length / 1MB, 2)
Write-Host "Created $zipPath ($sizeMb MB). Note: install manylinux wheels (numpy/scipy/pydantic) via Docker for AWS deploy; keep OR-Tools in container image if total unzipped > 250 MB." -ForegroundColor Green
