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
| **CloudFront** | HTTPS static frontend delivery | A | 1 TB egress + 10M req/mo | <1 GB | Very Low | Optional toggle |
| **Amazon SQS** (Standard) | Async job queues + DLQs | A | 1M req/mo | <5k msgs | None | Include |
| **Amazon SNS** | Event fanout + demo email only | A | 1M pub, 100k HTTP, 1k email/mo | <500 pub, <50 email | None (no SMS) | Include |
| **EventBridge Scheduler** | Scheduled simulation ticks | A | 14M invocations/mo | <500 invokes | None | Include |
| **EventBridge Custom Bus** | Optional domain event bus | D | No free tier (\$1.00/M custom events) | Disabled by default | Very Low (<\$0.01) | Optional toggle (`false`) |
| **Step Functions** (Standard) | Storm workflow + human approval | A | 4,000 transitions/mo | <1,500 transitions | None | Include (Standard) |
| **CloudWatch Logs/Metrics** | Structured logs (7d), alarms | A | 5 GB, 10 metrics, 10 alarms | <200 MB | None | Include (7d retention) |
| **CloudTrail** | Account activity history | A | 90-day Event History free | Console review | None | Event History only |
| **IAM Access Analyzer** | External access analyzer | A | Free core external-access checks | 1 analyzer | None | Include |
| **AWS Budgets** | Alerting (\$1 & \$5 thresholds) | A | 2 free budgets | 2 budgets | None | Include (alert-only!) |
| **Cost Anomaly Detection** | Spend spike alerts | A | Always Free | 1 monitor | None | Include |
| **AWS KMS (CMK)** | Customer-managed keys | D | \$1.00/key/mo (AWS-managed free) | 0 CMKs | \$1/mo/key | Excluded (use SSE-S3) |
| **Amazon ECR** | Optional OR-Tools container | C/D | 500 MB/mo (12 mo), then \$0.10/GB-mo | 0 (toggle `false`) | Low | Optional toggle (`false`) |
| **AWS Config / Athena / IoT / Bedrock / RDS / ECS / NAT GW / ALB / SMS** | Excluded or Phase 2 | D | Paid or unnecessary | 0 | Medium–High | Excluded |

## Budget Alert Disclaimer
AWS Budgets and Cost Anomaly Detection **send email notifications only** — they do **not** enforce a hard spending cap on Paid Plans. Only AWS's Free Account Plan halts usage automatically once credits are exhausted. Always run `infrastructure/aws/teardown.ps1` after a demo if you do not intend to keep the stack deployed.
