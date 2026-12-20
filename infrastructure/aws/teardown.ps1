param(
  [switch]$PreserveData
)

Write-Host "WinterReady AWS Teardown Script" -ForegroundColor Cyan
Set-Location $PSScriptRoot

$bucket = terraform output -raw s3_data_bucket 2>$null
if ($LASTEXITCODE -eq 0 -and $bucket) {
  if ($PreserveData) {
    $backupDir = Join-Path $PSScriptRoot "backup-$((Get-Date).ToString('yyyyMMdd-HHmmss'))"
    Write-Host "Preserving S3 data to $backupDir..." -ForegroundColor Yellow
    aws s3 sync "s3://$bucket" $backupDir
  }
  Write-Host "Emptying S3 bucket s3://$bucket..." -ForegroundColor Yellow
  aws s3 rm "s3://$bucket" --recursive
}

Write-Host "Running terraform destroy..." -ForegroundColor Red
terraform destroy
Write-Host "Teardown complete. Verify AWS Billing Console shows zero active resources." -ForegroundColor Green
