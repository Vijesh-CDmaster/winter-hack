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

## Flags (Defaults Protect Free Tier)

Enabled by default (Always Free):
- `enable_cloudtrail = true` — one single-region management-event trail to a private S3 bucket (90-day lifecycle).
- `enable_scheduled_recalculation = true` — EventBridge Scheduler runs prediction recalculation every hour.

Optional flags (default `false`):
- `enable_eventbridge_custom_bus = false` (default uses free SNS → SQS; custom bus events are paid)
- `enable_solver_container = false` (default uses zip Lambdas; set `true` only if ECR 500 MB free tier applies and OR-Tools zip >250 MB)
- `enable_cloudfront_frontend = false` (set `true` to host Next.js static export on S3 + CloudFront)
- `enable_iot_sensor_ingest = false` (AWS IoT Core is 12-month free tier only; set `true` only on an eligible account)

## After Deploy (Optional Checks)

- Open the CloudWatch dashboard named in `terraform output cloudwatch_dashboard_name`.
- Open CloudTrail Event History to review account actions.
- If `enable_cloudfront_frontend = true`, export the Next.js app (`cd apps/web && pnpm build`), then upload `apps/web/out/` to `terraform output -raw frontend_bucket_name` and open `terraform output -raw cloudfront_domain_name`.
- If `enable_iot_sensor_ingest = true`, read the endpoint with `terraform output iot_endpoint`. Read the certificate and private key with `terraform output -raw iot_sensor_certificate_pem` and `terraform output -raw iot_sensor_private_key` (sensitive; do not commit).

## Teardown (Zero Leftover Resources)

```powershell
cd infrastructure/aws
./teardown.ps1                  # Deletes all deployed resources + empties S3
./teardown.ps1 -PreserveData    # Exports S3 data locally before destroying stack
```
