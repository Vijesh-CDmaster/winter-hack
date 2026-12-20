# WinterReady — Deployment & Teardown Guide

## Prerequisites for AWS Deployment
1. Verify your AWS account plan & Free Tier expiry in **AWS Billing & Cost Management** (see `AWS_FREE_TIER_MATRIX.md`).
2. Install **AWS CLI v2** and configure a least-privilege IAM Identity Center profile (`aws configure sso`). Never use root keys.
3. Package Python Lambda zip artifacts via `infrastructure/aws/package_lambdas.ps1` (uses Docker or Python 3.12).

## Deploy (Single Region)

```powershell
cd infrastructure/aws
Copy-Item terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars: set aws_region, alert_email, allowed_origins
terraform init
terraform validate
terraform plan
terraform apply   # Review plan carefully before confirming!
```

## Optional Flags (All Default to `false` to Protect Free Tier)
- `enable_eventbridge_custom_bus = false` (default uses free SNS → SQS)
- `enable_solver_container = false` (default uses zip Lambdas; set `true` only if ECR 500 MB free tier applies and OR-Tools zip >250 MB)
- `enable_cloudfront_frontend = false` (set `true` to host Next.js static export on S3 + CloudFront)

## Teardown (Zero Leftover Resources)

```powershell
cd infrastructure/aws
./teardown.ps1                  # Deletes all deployed resources + empties S3
./teardown.ps1 -PreserveData    # Exports S3 data locally before destroying stack
```
