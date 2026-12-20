# WinterReady — Security & Safety Guardrails

1. **Human-in-the-Loop Mandatory:** `POST /scheduler/approve` and `wr-workflow-approve` require a human `coordinator` or `admin` identity. Automated triggers can only set `status = recommended`.
2. **Silence ≠ Safety:** Households with missing/expired check-ins are classified as **`unknown`** and surface in the dedicated **Unresolved Cases** tab.
3. **Unknown Data Integrity:** Missing thermal/battery fields remain `null` and render with dashed outlines and `"Unknown"`.
4. **Least-Privilege IAM:** Every Lambda function in `infrastructure/aws/` gets its own IAM role scoped to exact table/GSI ARNs, S3 prefixes, SQS/SNS ARNs, and CloudWatch log groups.
5. **Consent Enforcement:** Every household record stores purpose, recipient scope, grant time, expiry, and revocation. Revoked or expired consent hides non-essential details from responders.
6. **Encryption:** TLS 1.2+ in transit; SSE-S3 (AES-256) and AWS-managed DynamoDB/SQS encryption at rest (no paid KMS CMKs).
7. **Data Minimization:** No clinical diagnoses, no real phone numbers, no hardcoded secrets, no PII in structured logs.
8. **Immutable Audit Trail:** All consent edits, overrides, approvals, arrivals, outcomes, and simulation runs append to `AUDIT#<entity>` with `actor_id`, `role`, `action`, `reason`, `timestamp`, and `correlation_id`.
