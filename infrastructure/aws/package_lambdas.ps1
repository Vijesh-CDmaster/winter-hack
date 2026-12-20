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

# Lambda runs on Amazon Linux, so install binary wheels for its platform rather
# than copying Windows-native packages from the developer machine.
$pythonAbi = "cp" + $PythonVersion.Replace(".", "")
python -m pip install `
  --target $stage `
  --ignore-installed `
  --platform manylinux2014_x86_64 `
  --only-binary=:all: `
  --implementation cp `
  --python-version $PythonVersion `
  --abi $pythonAbi `
  "pydantic>=2.7" `
  "numpy>=1.26" `
  "boto3>=1.34"
if ($LASTEXITCODE -ne 0) {
  throw "Failed to install Lambda-compatible dependencies."
}

$zipPath = Join-Path $outDir "winterready-api.zip"
if (Test-Path $zipPath) { Remove-Item -Force $zipPath }
Compress-Archive -Path "$stage\*" -DestinationPath $zipPath -Force
$sizeMb = [Math]::Round((Get-Item $zipPath).Length / 1MB, 2)
Write-Host "Created $zipPath ($sizeMb MB)." -ForegroundColor Green
