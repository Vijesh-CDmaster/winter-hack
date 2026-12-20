# WinterReady — Deployment & Teardown Guide

## Prerequisites for AWS Deployment
1. Verify your AWS account plan & Free Tier expiry in **AWS Billing & Cost Management** (see `AWS_FREE_TIER_MATRIX.md`).
2. Install **AWS CLI v2** and configure a least-privilege IAM Identity Center profile (`aws configure sso`). Never use root keys.
3. Package Python Lambda artifacts for Amazon Linux with `.\package_lambdas.ps1` from `infrastructure/aws`. This requires Python 3.12-compatible manylinux wheels and uploads the bundle through the data S3 bucket.
4. For CloudFront hosting, build the static frontend before applying Terraform:
   ```powershell
   cd apps/web
   pnpm install
   $env:NEXT_PUBLIC_API_BASE_URL = "<API Gateway URL>/api/v1"
   $env:NEXT_PUBLIC_AUTH_MODE = "cognito"
   $env:NEXT_PUBLIC_COGNITO_REGION = "<AWS region>"
   $env:NEXT_PUBLIC_COGNITO_USER_POOL_ID = "<Cognito user pool ID>"
   $env:NEXT_PUBLIC_COGNITO_CLIENT_ID = "<Cognito app client ID>"
   $env:NEXT_PUBLIC_COGNITO_DOMAIN = "<Cognito hosted UI URL>"
   pnpm build
   ```
   `pnpm build` exports `apps/web/out/`; Terraform uploads it to the private frontend bucket.

## Deploy (Single Region)

```powershell
cd infrastructure/aws
Copy-Item terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars: set aws_region, alert_email, frontend_url, allowed_origins
.\package_lambdas.ps1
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
- `enable_cloudfront_frontend = false` (set `true` to host the exported frontend on S3 + CloudFront; charges may apply)
- `enable_iot_sensor_ingest = false` (AWS IoT Core is 12-month free tier only; set `true` only on an eligible account)
- `enable_cost_anomaly_monitor = false` (Cost Explorer has account quotas and may incur charges; set `true` only if your account has capacity)

The zip Lambda bundle omits optional SciPy and OR-Tools to stay within Lambda's package-size limit. The scheduler uses its built-in deterministic fallback when OR-Tools is unavailable.

## After Deploy

- Open the CloudWatch dashboard named in `terraform output cloudwatch_dashboard_name`.
- Open CloudTrail Event History to review account actions.
- If CloudFront is enabled, set `frontend_url` and `allowed_origins` in `terraform.tfvars` to the distribution URL from `terraform output -raw cloudfront_domain_name`, rebuild the frontend with the Cognito/API settings above, and re-apply Terraform to upload the final build and register OAuth callback URLs.
- Create/sign up the first Cognito user, then add it to the appropriate user-pool group (`coordinators` or `admins`) so privileged coordinator actions are authorized.
- The AWS DynamoDB table starts empty; synthetic demo households are not seeded automatically. Register households through the resident flow before expecting dashboard or responder queues to contain records. The destructive local demo reset is intentionally unavailable in Cognito mode.
- Confirm the AWS Budget SNS email subscription from the inbox for `alert_email`. Budget thresholds send alerts only; they do not cap spending.
- If `enable_iot_sensor_ingest = true`, read the endpoint with `terraform output iot_endpoint`. Read the certificate and private key with `terraform output -raw iot_sensor_certificate_pem` and `terraform output -raw iot_sensor_private_key` (sensitive; do not commit).

## Teardown (Zero Leftover Resources)

```powershell
cd infrastructure/aws
./teardown.ps1                  # Deletes all deployed resources + empties S3
./teardown.ps1 -PreserveData    # Exports S3 data locally before destroying stack
```
