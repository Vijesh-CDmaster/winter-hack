terraform {
  required_version = ">= 1.6.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.60"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.5"
    }
  }
}

provider "aws" {
  region = var.aws_region
  default_tags {
    tags = {
      Project     = "WinterReady"
      Environment = var.environment
      ManagedBy   = "Terraform"
    }
  }
}

data "aws_caller_identity" "current" {}

# ---------------------------------------------------------------------------
# Cost Guardrails (Alert-only — does NOT hard-cap spend on Paid Plans)
# ---------------------------------------------------------------------------
resource "aws_budgets_budget" "monthly_guardrail" {
  name         = "winterready-monthly-budget-5usd"
  budget_type  = "COST"
  limit_amount = "5.00"
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  dynamic "notification" {
    for_each = var.alert_email == "" ? [] : [
      { comparison_operator = "GREATER_THAN", threshold = 20, notification_type = "ACTUAL" },
      { comparison_operator = "GREATER_THAN", threshold = 100, notification_type = "FORECASTED" },
    ]

    content {
      comparison_operator        = notification.value.comparison_operator
      threshold                  = notification.value.threshold
      threshold_type             = "PERCENTAGE"
      notification_type          = notification.value.notification_type
      subscriber_email_addresses = [var.alert_email]
    }
  }
}

resource "aws_ce_anomaly_monitor" "services" {
  count             = var.enable_cost_anomaly_monitor ? 1 : 0
  name              = "winterready-anomaly-monitor"
  monitor_type      = "DIMENSIONAL"
  monitor_dimension = "SERVICE"
}

resource "aws_ce_anomaly_subscription" "services" {
  count            = var.enable_cost_anomaly_monitor ? 1 : 0
  name             = "winterready-anomaly-subscription"
  frequency        = "DAILY"
  monitor_arn_list = [aws_ce_anomaly_monitor.services[0].arn]
  subscriber {
    address = aws_sns_topic.demo_alerts.arn
    type    = "SNS"
  }
  threshold_expression {
    dimension {
      key           = "ANOMALY_TOTAL_IMPACT_ABSOLUTE"
      values        = ["5"]
      match_options = ["GREATER_THAN_OR_EQUAL"]
    }
  }
}

# ---------------------------------------------------------------------------
# SSM Parameter Store (Standard tier — Always Free)
# ---------------------------------------------------------------------------
resource "aws_ssm_parameter" "danger_temp_c" {
  name  = "/winterready/${var.environment}/danger_temp_c"
  type  = "String"
  tier  = "Standard"
  value = "12.0"
}

resource "aws_ssm_parameter" "default_seed" {
  name  = "/winterready/${var.environment}/default_simulation_seed"
  type  = "String"
  tier  = "Standard"
  value = "20261220"
}

# ---------------------------------------------------------------------------
# DynamoDB Single-Table (PROVISIONED mode <= 25 RCU / 25 WCU Always Free pool)
# ---------------------------------------------------------------------------
resource "aws_dynamodb_table" "main" {
  name           = "winterready-${var.environment}-main"
  billing_mode   = "PROVISIONED"
  read_capacity  = 10
  write_capacity = 10
  hash_key       = "PK"
  range_key      = "SK"

  stream_enabled   = true
  stream_view_type = "NEW_AND_OLD_IMAGES"

  attribute {
    name = "PK"
    type = "S"
  }
  attribute {
    name = "SK"
    type = "S"
  }
  attribute {
    name = "GSI1PK"
    type = "S"
  }
  attribute {
    name = "GSI1SK"
    type = "S"
  }
  attribute {
    name = "GSI2PK"
    type = "S"
  }
  attribute {
    name = "GSI2SK"
    type = "S"
  }

  global_secondary_index {
    name            = "GSI1"
    hash_key        = "GSI1PK"
    range_key       = "GSI1SK"
    projection_type = "ALL"
    read_capacity   = 10
    write_capacity  = 10
  }

  global_secondary_index {
    name            = "GSI2"
    hash_key        = "GSI2PK"
    range_key       = "GSI2SK"
    projection_type = "ALL"
    read_capacity   = 5
    write_capacity  = 5
  }

  ttl {
    attribute_name = "ttl"
    enabled        = true
  }

  point_in_time_recovery {
    enabled = false # Disabled to avoid paid PITR charges
  }
}

# ---------------------------------------------------------------------------
# Private S3 Bucket (SSE-S3 AES-256 — avoids KMS CMK $1/mo fee)
# ---------------------------------------------------------------------------
resource "aws_s3_bucket" "data" {
  bucket = "winterready-${var.environment}-data-${data.aws_caller_identity.current.account_id}-${var.aws_region}"
}

resource "aws_s3_bucket_public_access_block" "data" {
  bucket                  = aws_s3_bucket.data.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "data" {
  bucket = aws_s3_bucket.data.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "data" {
  bucket = aws_s3_bucket.data.id

  rule {
    id     = "expire-sim-outputs"
    status = "Enabled"
    filter {
      prefix = "simulations/outputs/"
    }
    expiration {
      days = 30
    }
  }

  rule {
    id     = "abort-multipart"
    status = "Enabled"
    filter {}
    abort_incomplete_multipart_upload {
      days_after_initiation = 1
    }
  }
}

# ---------------------------------------------------------------------------
# SQS Standard Queues + DLQs (Always Free 1M req/mo)
# ---------------------------------------------------------------------------
resource "aws_sqs_queue" "prediction_dlq" {
  name                      = "winterready-${var.environment}-prediction-dlq"
  message_retention_seconds = 604800
  sqs_managed_sse_enabled   = true
}

resource "aws_sqs_queue" "prediction_jobs" {
  name                       = "winterready-${var.environment}-prediction-jobs"
  visibility_timeout_seconds = 90
  receive_wait_time_seconds  = 20
  sqs_managed_sse_enabled    = true
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.prediction_dlq.arn
    maxReceiveCount     = 3
  })
}

resource "aws_sqs_queue" "simulation_dlq" {
  name                      = "winterready-${var.environment}-simulation-dlq"
  message_retention_seconds = 604800
  sqs_managed_sse_enabled   = true
}

resource "aws_sqs_queue" "simulation_jobs" {
  name                       = "winterready-${var.environment}-simulation-jobs"
  visibility_timeout_seconds = 180
  receive_wait_time_seconds  = 20
  sqs_managed_sse_enabled    = true
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.simulation_dlq.arn
    maxReceiveCount     = 3
  })
}

resource "aws_sqs_queue" "notification_dlq" {
  name                      = "winterready-${var.environment}-notification-dlq"
  message_retention_seconds = 604800
  sqs_managed_sse_enabled   = true
}

resource "aws_sqs_queue" "notification_jobs" {
  name                       = "winterready-${var.environment}-notification-jobs"
  visibility_timeout_seconds = 60
  receive_wait_time_seconds  = 20
  sqs_managed_sse_enabled    = true
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.notification_dlq.arn
    maxReceiveCount     = 3
  })
}

# ---------------------------------------------------------------------------
# SNS Topics (Fanout + Demo Email Only — NO SMS)
# ---------------------------------------------------------------------------
resource "aws_sns_topic" "system_events" {
  name = "winterready-${var.environment}-system-events"
}

resource "aws_sns_topic" "demo_alerts" {
  name = "winterready-${var.environment}-demo-alerts"
}

resource "aws_sns_topic_subscription" "demo_alerts_email" {
  count                = var.demo_alert_email != "" ? 1 : 0
  topic_arn            = aws_sns_topic.demo_alerts.arn
  protocol             = "email"
  endpoint             = var.demo_alert_email
  raw_message_delivery = false
}

resource "aws_sns_topic_subscription" "system_events_to_notifications" {
  topic_arn            = aws_sns_topic.system_events.arn
  protocol             = "sqs"
  endpoint             = aws_sqs_queue.notification_jobs.arn
  raw_message_delivery = false
}

resource "aws_sqs_queue_policy" "notification_jobs" {
  queue_url = aws_sqs_queue.notification_jobs.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "AllowSystemEventsTopic"
        Effect    = "Allow"
        Principal = { Service = "sns.amazonaws.com" }
        Action    = "sqs:SendMessage"
        Resource  = aws_sqs_queue.notification_jobs.arn
        Condition = {
          ArnEquals = { "aws:SourceArn" = aws_sns_topic.system_events.arn }
        }
      }
    ]
  })
}

# ---------------------------------------------------------------------------
# Cognito User Pool (ESSENTIALS/LITE — 10,000 MAU Always Free; NEVER Plus)
# ---------------------------------------------------------------------------
resource "aws_cognito_user_pool" "main" {
  name                     = "winterready-${var.environment}-users"
  user_pool_tier           = "ESSENTIALS"
  username_attributes      = ["email"]
  auto_verified_attributes = ["email"]

  password_policy {
    minimum_length    = 10
    require_lowercase = true
    require_uppercase = true
    require_numbers   = true
    require_symbols   = false
  }
}

resource "aws_cognito_user_pool_client" "web" {
  name                                 = "winterready-${var.environment}-web"
  user_pool_id                         = aws_cognito_user_pool.main.id
  allowed_oauth_flows_user_pool_client = true
  allowed_oauth_flows                  = ["code"]
  allowed_oauth_scopes                 = ["openid", "email", "profile"]
  callback_urls                        = ["${trimsuffix(var.frontend_url, "/")}/auth/callback/"]
  logout_urls                          = ["${trimsuffix(var.frontend_url, "/")}/"]
  supported_identity_providers         = ["COGNITO"]
  explicit_auth_flows = [
    "ALLOW_USER_SRP_AUTH",
    "ALLOW_REFRESH_TOKEN_AUTH",
  ]
  generate_secret = false
}

resource "aws_cognito_user_pool_domain" "managed" {
  domain       = "winterready-${var.environment}-${local.account_id}"
  user_pool_id = aws_cognito_user_pool.main.id
}

resource "aws_cognito_user_group" "groups" {
  for_each     = toset(["residents", "responders", "coordinators", "admins"])
  name         = each.value
  user_pool_id = aws_cognito_user_pool.main.id
  description  = "WinterReady ${each.value} RBAC group"
}

# ---------------------------------------------------------------------------
# Least-Privilege IAM Roles & CloudWatch 7-Day Log Groups
# ---------------------------------------------------------------------------
data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "api_lambda" {
  name               = "winterready-${var.environment}-api-lambda-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_role_policy" "api_lambda_access" {
  name = "winterready-api-least-privilege"
  role = aws_iam_role.api_lambda.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = [for g in aws_cloudwatch_log_group.lambda : "${g.arn}:*"]
      },
      {
        Effect   = "Allow"
        Action   = ["xray:PutTraceSegments", "xray:PutTelemetryRecords"]
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = [
          "dynamodb:GetItem",
          "dynamodb:PutItem",
          "dynamodb:UpdateItem",
          "dynamodb:Query",
          "dynamodb:BatchWriteItem",
          "dynamodb:TransactWriteItems",
          "dynamodb:DescribeStream",
          "dynamodb:GetRecords",
          "dynamodb:GetShardIterator",
          "dynamodb:ListStreams"
        ]
        Resource = [
          aws_dynamodb_table.main.arn,
          "${aws_dynamodb_table.main.arn}/index/*",
          "${aws_dynamodb_table.main.arn}/stream/*"
        ]
      },
      {
        Effect = "Allow"
        Action = ["sqs:SendMessage"]
        Resource = [
          aws_sqs_queue.prediction_jobs.arn,
          aws_sqs_queue.simulation_jobs.arn,
          aws_sqs_queue.notification_jobs.arn
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "sqs:ReceiveMessage",
          "sqs:DeleteMessage",
          "sqs:GetQueueAttributes",
          "sqs:ChangeMessageVisibility"
        ]
        Resource = [aws_sqs_queue.notification_jobs.arn]
      },
      {
        Effect   = "Allow"
        Action   = ["sns:Publish"]
        Resource = [aws_sns_topic.system_events.arn, aws_sns_topic.demo_alerts.arn]
      },
      {
        Effect   = "Allow"
        Action   = ["ssm:GetParameter", "ssm:GetParameters"]
        Resource = "arn:aws:ssm:${var.aws_region}:${data.aws_caller_identity.current.account_id}:parameter/winterready/${var.environment}/*"
      },
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:PutObject"]
        Resource = "${aws_s3_bucket.data.arn}/*"
      },
      {
        Effect   = "Allow"
        Action   = ["states:SendTaskSuccess", "states:SendTaskFailure"]
        Resource = aws_sfn_state_machine.storm_workflow.arn
      }
    ]
  })
}

resource "aws_cloudwatch_log_group" "lambda" {
  for_each          = local.api_lambdas
  name              = "/aws/lambda/winterready-${var.environment}-${each.key}"
  retention_in_days = 7 # Short retention to stay inside Always Free 5 GB
}

# ---------------------------------------------------------------------------
# Step Functions Standard Workflow (Human-Approval Callback — NEVER Auto-Dispatch)
# ---------------------------------------------------------------------------
resource "aws_iam_role" "sfn" {
  name = "winterready-${var.environment}-sfn-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "states.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "sfn_access" {
  name = "winterready-sfn-least-privilege"
  role = aws_iam_role.sfn.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["sns:Publish"]
        Resource = [aws_sns_topic.demo_alerts.arn]
      },
      {
        Effect   = "Allow"
        Action   = ["sqs:SendMessage"]
        Resource = [aws_sqs_queue.prediction_jobs.arn]
      }
    ]
  })
}

resource "aws_sfn_state_machine" "storm_workflow" {
  name     = "winterready-${var.environment}-storm-workflow"
  type     = "STANDARD" # 4,000 state transitions/mo Always Free
  role_arn = aws_iam_role.sfn.arn
  definition = jsonencode({
    Comment = "WinterReady Storm Response Workflow — Mandatory Human Approval via waitForTaskToken"
    StartAt = "QueueRiskRecalculation"
    States = {
      QueueRiskRecalculation = {
        Type     = "Task"
        Resource = "arn:aws:states:::sqs:sendMessage"
        Parameters = {
          QueueUrl        = aws_sqs_queue.prediction_jobs.id
          "MessageBody.$" = "States.JsonToString($)"
        }
        Next = "AwaitHumanCoordinatorApproval"
      }
      AwaitHumanCoordinatorApproval = {
        Type           = "Task"
        Resource       = "arn:aws:states:::sns:publish.waitForTaskToken"
        TimeoutSeconds = 86400
        Parameters = {
          TopicArn = aws_sns_topic.demo_alerts.arn
          Message = {
            "taskToken.$" = "$$.Task.Token"
            "notice"      = "HUMAN APPROVAL REQUIRED — Never auto-dispatch."
            "context.$"   = "$"
          }
        }
        Catch = [
          {
            ErrorEquals = ["States.Timeout", "HumanRejected"]
            Next        = "RecordUnmetOrRejected"
          }
        ]
        Next = "RecordApprovedOutcome"
      }
      RecordApprovedOutcome = {
        Type = "Succeed"
      }
      RecordUnmetOrRejected = {
        Type  = "Fail"
        Error = "HumanApprovalNotGranted"
        Cause = "Assignment not approved; household stays visible in Unresolved/Queue."
      }
    }
  })
}

# ---------------------------------------------------------------------------
# API Gateway HTTP API (1M req/mo free first 12 months) + Cognito JWT Authorizer
# ---------------------------------------------------------------------------
resource "aws_apigatewayv2_api" "http" {
  name          = "winterready-${var.environment}-http-api"
  protocol_type = "HTTP"

  cors_configuration {
    allow_origins = var.allowed_origins
    allow_methods = ["GET", "POST", "PATCH", "OPTIONS"]
    allow_headers = ["content-type", "authorization", "x-correlation-id"]
    max_age       = 300
  }
}

resource "aws_apigatewayv2_authorizer" "cognito" {
  api_id           = aws_apigatewayv2_api.http.id
  authorizer_type  = "JWT"
  identity_sources = ["$request.header.Authorization"]
  name             = "cognito-jwt"

  jwt_configuration {
    audience = [aws_cognito_user_pool_client.web.id]
    issuer   = "https://cognito-idp.${var.aws_region}.amazonaws.com/${aws_cognito_user_pool.main.id}"
  }
}

resource "aws_apigatewayv2_stage" "v1" {
  api_id      = aws_apigatewayv2_api.http.id
  name        = "v1"
  auto_deploy = true

  default_route_settings {
    throttling_burst_limit = 20
    throttling_rate_limit  = 10
  }
}

# Optional IAM Access Analyzer (Always Free external-access check)
resource "aws_accessanalyzer_analyzer" "account" {
  analyzer_name = "winterready-${var.environment}-external-access"
  type          = "ACCOUNT"
}
