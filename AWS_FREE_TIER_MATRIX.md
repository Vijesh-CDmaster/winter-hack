# WinterReady — AWS Free Tier Eligibility & Cost Matrix

> [!WARNING]
> **Account Verification Required.** This matrix reflects **published AWS documentation as of late 2026**. Because no AWS CLI/Console access was provided, verify your actual account plan (Free Plan vs. Legacy 12-Month vs. Paid Plan), creation date, credit balance, and Region in **AWS Billing & Cost Management** before running `terraform apply`.

## Classification Legend
- **A:** Always Free within published monthly allowance (non-expiring)
- **B:** Free Account Plan eligible (subject to plan limits / credits)
- **C:** Credit-covered or 12-month limited-time trial
- **D:** Paid beyond allowance or immediately on activation
- **E:** Not eligible / unavailable

| Service | WinterReady Purpose | Class | Free Allowance | Expected Demo Usage | Risk of Charge | Decision |
|---|---|---|---|---|---|---|
| **IAM** | Per-Lambda least-privilege roles | A | Free | ~15 roles/policies | None | Include |
| **Cognito** (Lite/Essentials) | Auth, JWT, 4 RBAC groups | A | 10,000 MAUs/mo (no free tier on Plus) | ~20–50 demo users | None | Include (Lite/Essentials) |
| **SSM Parameter Store** (Std) | Non-secret config & thresholds | A | Free for Standard (<4 KB) | ~12 params | None | Include |
| **Secrets Manager** | Secret storage | D | None (~\$0.40/secret/mo) | 0 | High if idle | Excluded |
| **AWS Lambda** | API + compute + workflow tasks | A | 1M req + 400k GB-s/mo | <20k req, <5k GB-s | Very Low | Include |
| **API Gateway** (HTTP API) | REST `/api/v1` + JWT authorizer | C/D | 1M req/mo (12 mo), then \$1.00/M | <20k req | Very Low (~\$0.02 post-12mo) | Include |
| **DynamoDB** (Provisioned) | All cloud application data | A | 25 GB + 25 RCU + 25 WCU (Provisioned ONLY) | <50 MB, 25/25 total pool | Low (never On-Demand/PITR) | Include (Provisioned) |
| **Amazon S3** | Private datasets, reports, exports | C/D | 5 GB, 20k GET, 2k PUT (12 mo) | <100 MB | Very Low (<\$0.05 post-12mo) | Include (SSE-S3) |
| **CloudFront** | HTTPS static frontend delivery (OAC + private S3) | A | 1 TB egress + 10M req/mo | <1 GB | Very Low | Optional toggle (`enable_cloudfront_frontend`) |
| **Amazon SQS** (Standard) | Async job queues + DLQs | A | 1M req/mo | <5k msgs | None | Include |
| **Amazon SNS** | Event fanout + demo email only | A | 1M pub, 100k HTTP, 1k email/mo | <500 pub, <50 email | None (no SMS) | Include |
| **EventBridge Scheduler** | Hourly prediction recalculation | A | 14M invocations/mo | 720 invokes/mo | None | Include (`enable_scheduled_recalculation`, default `true`) |
| **EventBridge Custom Bus** | Optional domain event bus | D | No free tier (\$1.00/M custom events) | Disabled by default | Very Low (<\$0.01) | Optional toggle (`false`) |
| **AWS IoT Core** | Optional ESP32 temperature sensor ingest via IoT rule → SQS | C | 12-month free tier only (2.25M connection min, 500k messages/mo) | 0 (disabled by default) | Medium after 12 months | Optional toggle (`enable_iot_sensor_ingest = false`) |
| **Step Functions** (Standard) | Storm workflow + human approval | A | 4,000 transitions/mo | <1,500 transitions | None | Include (Standard) |
| **CloudWatch Logs / Metrics / Alarms / Dashboards** | Structured logs (7d), 6 alarms, 1 ops dashboard | A | 5 GB logs, 10 metrics, 10 alarms, 3 dashboards | <200 MB, 6 alarms, 1 dashboard | None | Include |
| **AWS X-Ray** | Active tracing on all Lambdas | A | 100k traces recorded, 1M retrieved/scanned per mo | <20k traces | None | Include (Active tracing) |
| **DynamoDB Streams** | Change feed to `streams` Lambda | A | 2.5M stream read requests/mo; Lambda trigger GetRecords not charged | <100k records | None | Include |
| **CloudTrail** | One management-event trail to S3 + 90-day Event History | A | One trail copy of management events free; Event History free | 1 single-region trail, <1 MB/day | None | Include (`enable_cloudtrail`, default `true`) |
| **IAM Access Analyzer** | External access analyzer | A | Free core external-access checks | 1 analyzer | None | Include |
| **AWS Budgets** | Alerting (\$1 & \$5 thresholds) | A | 2 free budgets | 2 budgets | None | Include (alert-only!) |
| **Cost Anomaly Detection** | Spend spike alerts | A | Always Free | 1 monitor | None | Include |
| **AWS KMS (CMK)** | Customer-managed keys | D | \$1.00/key/mo (AWS-managed free) | 0 CMKs | \$1/mo/key | Excluded (use SSE-S3) |
| **Amazon ECR** | Optional OR-Tools container | C/D | 500 MB/mo (12 mo), then \$0.10/GB-mo | 0 (toggle `false`) | Low | Optional toggle (`false`) |
| **AWS Config / Athena / Bedrock / RDS / ECS / Kinesis / NAT GW / ALB / SMS** | Excluded or Phase 2 | D | Paid, no free tier, or unsafe default | 0 | Medium–High | Excluded |

## Services Included by Default (Always Free Only)
IAM, Cognito, SSM Parameter Store, Lambda, API Gateway HTTP API, DynamoDB (Provisioned) + Streams, S3 (SSE-S3), SQS + DLQs, SNS, EventBridge Scheduler, Step Functions Standard, CloudWatch Logs/Metrics/Alarms/Dashboard, X-Ray, CloudTrail (one trail), IAM Access Analyzer, AWS Budgets, Cost Anomaly Detection.

## Optional (Enable Only When Needed)
- `enable_cloudfront_frontend = true` — CloudFront + private S3 frontend (Always Free allowance).
- `enable_eventbridge_custom_bus = true` — custom EventBridge bus (custom events are paid).
- `enable_iot_sensor_ingest = true` — IoT Core sensor ingest (12-month free tier only; default `false`).
- `enable_solver_container = true` — ECR container (12-month free tier only; default `false`).

> A **Free account plan** only has **Always Free** offers active. Keep all 12-month or paid toggles off on a Free account plan. A **Paid plan** can also use short-term trials and credits.

## Budget Alert Disclaimer
AWS Budgets and Cost Anomaly Detection **send email notifications only** — they do **not** enforce a hard spending cap on Paid Plans. Only AWS's Free Account Plan halts usage automatically once credits are exhausted. Always run `infrastructure/aws/teardown.ps1` after a demo if you do not intend to keep the stack deployed.
