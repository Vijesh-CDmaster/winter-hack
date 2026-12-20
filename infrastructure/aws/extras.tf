# ---------------------------------------------------------------------------
# Extra Always-Free AWS services (CloudTrail, CloudWatch alarms/dashboard),
# plus optional toggles for CloudFront, EventBridge custom bus, and IoT Core.
# All resources here stay inside published free allowances when used as a demo.
# ---------------------------------------------------------------------------

locals {
  trail_name     = "winterready-${var.environment}-management-trail"
  alarm_actions  = [aws_sns_topic.demo_alerts.arn]
  account_id     = data.aws_caller_identity.current.account_id
  iot_rule_name  = "winterready_${replace(var.environment, "-", "_")}_sensor_readings"
  event_bus_name = "winterready-${var.environment}-events"
  dashboard_name = "winterready-${var.environment}-ops"
  frontend_content_types = {
    css         = "text/css"
    html        = "text/html; charset=utf-8"
    ico         = "image/x-icon"
    js          = "application/javascript"
    json        = "application/json"
    jpg         = "image/jpeg"
    jpeg        = "image/jpeg"
    png         = "image/png"
    svg         = "image/svg+xml"
    txt         = "text/plain"
    webmanifest = "application/manifest+json"
    webp        = "image/webp"
    woff        = "font/woff"
    woff2       = "font/woff2"
  }
}

# ---------------------------------------------------------------------------
# CloudTrail — one management-event trail to S3 (one copy free)
# ---------------------------------------------------------------------------
resource "aws_s3_bucket" "cloudtrail" {
  count  = var.enable_cloudtrail ? 1 : 0
  bucket = "winterready-${var.environment}-cloudtrail-${local.account_id}-${var.aws_region}"
}

resource "aws_s3_bucket_public_access_block" "cloudtrail" {
  count                   = var.enable_cloudtrail ? 1 : 0
  bucket                  = aws_s3_bucket.cloudtrail[0].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "cloudtrail" {
  count  = var.enable_cloudtrail ? 1 : 0
  bucket = aws_s3_bucket.cloudtrail[0].id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "cloudtrail" {
  count  = var.enable_cloudtrail ? 1 : 0
  bucket = aws_s3_bucket.cloudtrail[0].id

  rule {
    id     = "expire-trail-logs"
    status = "Enabled"
    filter {}
    expiration {
      days = 90
    }
  }
}

resource "aws_s3_bucket_policy" "cloudtrail" {
  count  = var.enable_cloudtrail ? 1 : 0
  bucket = aws_s3_bucket.cloudtrail[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "AWSCloudTrailAclCheck"
        Effect    = "Allow"
        Principal = { Service = "cloudtrail.amazonaws.com" }
        Action    = "s3:GetBucketAcl"
        Resource  = aws_s3_bucket.cloudtrail[0].arn
        Condition = {
          StringEquals = {
            "aws:SourceArn" = "arn:aws:cloudtrail:${var.aws_region}:${local.account_id}:trail/${local.trail_name}"
          }
        }
      },
      {
        Sid       = "AWSCloudTrailWrite"
        Effect    = "Allow"
        Principal = { Service = "cloudtrail.amazonaws.com" }
        Action    = "s3:PutObject"
        Resource  = "${aws_s3_bucket.cloudtrail[0].arn}/AWSLogs/${local.account_id}/*"
        Condition = {
          StringEquals = {
            "s3:x-amz-acl"  = "bucket-owner-full-control"
            "aws:SourceArn" = "arn:aws:cloudtrail:${var.aws_region}:${local.account_id}:trail/${local.trail_name}"
          }
        }
      }
    ]
  })
}

resource "aws_cloudtrail" "management" {
  count                         = var.enable_cloudtrail ? 1 : 0
  name                          = local.trail_name
  s3_bucket_name                = aws_s3_bucket.cloudtrail[0].id
  include_global_service_events = true
  is_multi_region_trail         = false
  enable_log_file_validation    = true

  depends_on = [aws_s3_bucket_policy.cloudtrail]
}

# ---------------------------------------------------------------------------
# CloudWatch Alarms (6 standard alarms — free allowance is 10) + 1 Dashboard
# ---------------------------------------------------------------------------
resource "aws_cloudwatch_metric_alarm" "predictions_errors" {
  alarm_name          = "winterready-${var.environment}-predictions-errors"
  alarm_description   = "Prediction Lambda has errors."
  comparison_operator = "GreaterThanOrEqualToThreshold"
  evaluation_periods  = 1
  metric_name         = "Errors"
  namespace           = "AWS/Lambda"
  period              = 300
  statistic           = "Sum"
  threshold           = 5
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  dimensions = {
    FunctionName = aws_lambda_function.api["predictions"].function_name
  }
}

resource "aws_cloudwatch_metric_alarm" "prediction_dlq" {
  alarm_name          = "winterready-${var.environment}-prediction-dlq-depth"
  alarm_description   = "Prediction DLQ has messages."
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "ApproximateNumberOfMessagesVisible"
  namespace           = "AWS/SQS"
  period              = 300
  statistic           = "Maximum"
  threshold           = 0
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  dimensions = {
    QueueName = aws_sqs_queue.prediction_dlq.name
  }
}

resource "aws_cloudwatch_metric_alarm" "simulation_dlq" {
  alarm_name          = "winterready-${var.environment}-simulation-dlq-depth"
  alarm_description   = "Simulation DLQ has messages."
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "ApproximateNumberOfMessagesVisible"
  namespace           = "AWS/SQS"
  period              = 300
  statistic           = "Maximum"
  threshold           = 0
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  dimensions = {
    QueueName = aws_sqs_queue.simulation_dlq.name
  }
}

resource "aws_cloudwatch_metric_alarm" "notification_dlq" {
  alarm_name          = "winterready-${var.environment}-notification-dlq-depth"
  alarm_description   = "Notification DLQ has messages."
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "ApproximateNumberOfMessagesVisible"
  namespace           = "AWS/SQS"
  period              = 300
  statistic           = "Maximum"
  threshold           = 0
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  dimensions = {
    QueueName = aws_sqs_queue.notification_dlq.name
  }
}

resource "aws_cloudwatch_metric_alarm" "workflow_failed" {
  alarm_name          = "winterready-${var.environment}-workflow-failed"
  alarm_description   = "Storm response workflow failed or timed out."
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "ExecutionsFailed"
  namespace           = "AWS/States"
  period              = 300
  statistic           = "Sum"
  threshold           = 0
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  dimensions = {
    StateMachineArn = aws_sfn_state_machine.storm_workflow.arn
  }
}

resource "aws_cloudwatch_metric_alarm" "dynamodb_throttles" {
  alarm_name          = "winterready-${var.environment}-dynamodb-throttles"
  alarm_description   = "DynamoDB is throttling requests (check provisioned capacity)."
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "ThrottledRequests"
  namespace           = "AWS/DynamoDB"
  period              = 300
  statistic           = "Sum"
  threshold           = 0
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  dimensions = {
    TableName = aws_dynamodb_table.main.name
  }
}

resource "aws_cloudwatch_dashboard" "ops" {
  dashboard_name = local.dashboard_name
  dashboard_body = jsonencode({
    widgets = [
      {
        type   = "metric"
        x      = 0
        y      = 0
        width  = 12
        height = 6
        properties = {
          title  = "Prediction Lambda"
          region = var.aws_region
          view   = "timeSeries"
          stat   = "Sum"
          period = 300
          metrics = [
            ["AWS/Lambda", "Invocations", "FunctionName", aws_lambda_function.api["predictions"].function_name],
            ["AWS/Lambda", "Errors", "FunctionName", aws_lambda_function.api["predictions"].function_name],
            ["AWS/Lambda", "Duration", "FunctionName", aws_lambda_function.api["predictions"].function_name]
          ]
        }
      },
      {
        type   = "metric"
        x      = 12
        y      = 0
        width  = 12
        height = 6
        properties = {
          title  = "Queues (jobs + DLQs)"
          region = var.aws_region
          view   = "timeSeries"
          stat   = "Maximum"
          period = 300
          metrics = [
            ["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", aws_sqs_queue.prediction_jobs.name],
            ["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", aws_sqs_queue.simulation_jobs.name],
            ["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", aws_sqs_queue.notification_jobs.name],
            ["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", aws_sqs_queue.prediction_dlq.name],
            ["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", aws_sqs_queue.simulation_dlq.name],
            ["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", aws_sqs_queue.notification_dlq.name]
          ]
        }
      },
      {
        type   = "metric"
        x      = 0
        y      = 6
        width  = 12
        height = 6
        properties = {
          title  = "Storm Response Workflow"
          region = var.aws_region
          view   = "timeSeries"
          stat   = "Sum"
          period = 300
          metrics = [
            ["AWS/States", "ExecutionsStarted", "StateMachineArn", aws_sfn_state_machine.storm_workflow.arn],
            ["AWS/States", "ExecutionsSucceeded", "StateMachineArn", aws_sfn_state_machine.storm_workflow.arn],
            ["AWS/States", "ExecutionsFailed", "StateMachineArn", aws_sfn_state_machine.storm_workflow.arn]
          ]
        }
      },
      {
        type   = "metric"
        x      = 12
        y      = 6
        width  = 12
        height = 6
        properties = {
          title  = "DynamoDB Provisioned Capacity"
          region = var.aws_region
          view   = "timeSeries"
          stat   = "Sum"
          period = 300
          metrics = [
            ["AWS/DynamoDB", "ConsumedReadCapacityUnits", "TableName", aws_dynamodb_table.main.name],
            ["AWS/DynamoDB", "ConsumedWriteCapacityUnits", "TableName", aws_dynamodb_table.main.name],
            ["AWS/DynamoDB", "ThrottledRequests", "TableName", aws_dynamodb_table.main.name]
          ]
        }
      }
    ]
  })
}

# ---------------------------------------------------------------------------
# Optional CloudFront + private S3 frontend; charges may apply.
# ---------------------------------------------------------------------------
resource "aws_s3_bucket" "frontend" {
  count  = var.enable_cloudfront_frontend ? 1 : 0
  bucket = "winterready-${var.environment}-frontend-${local.account_id}-${var.aws_region}"
}

resource "aws_s3_bucket_public_access_block" "frontend" {
  count                   = var.enable_cloudfront_frontend ? 1 : 0
  bucket                  = aws_s3_bucket.frontend[0].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "frontend" {
  count  = var.enable_cloudfront_frontend ? 1 : 0
  bucket = aws_s3_bucket.frontend[0].id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_cloudfront_origin_access_control" "frontend" {
  count                             = var.enable_cloudfront_frontend ? 1 : 0
  name                              = "winterready-${var.environment}-frontend-oac"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

resource "aws_cloudfront_function" "frontend_router" {
  count   = var.enable_cloudfront_frontend ? 1 : 0
  name    = "winterready-${var.environment}-static-router"
  runtime = "cloudfront-js-1.0"
  publish = true
  code    = <<-EOT
    function handler(event) {
      var request = event.request;
      var uri = request.uri;
      if (uri.indexOf(".") === -1) {
        request.uri = uri.charAt(uri.length - 1) === "/"
          ? uri + "index.html"
          : uri + "/index.html";
      }
      return request;
    }
  EOT
}

resource "aws_s3_bucket_policy" "frontend" {
  count  = var.enable_cloudfront_frontend ? 1 : 0
  bucket = aws_s3_bucket.frontend[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "AllowCloudFrontServicePrincipal"
        Effect    = "Allow"
        Principal = { Service = "cloudfront.amazonaws.com" }
        Action    = "s3:GetObject"
        Resource  = "${aws_s3_bucket.frontend[0].arn}/*"
        Condition = {
          StringEquals = {
            "AWS:SourceArn" = aws_cloudfront_distribution.frontend[0].arn
          }
        }
      }
    ]
  })
}

resource "aws_cloudfront_distribution" "frontend" {
  count               = var.enable_cloudfront_frontend ? 1 : 0
  enabled             = true
  is_ipv6_enabled     = true
  default_root_object = "index.html"
  price_class         = "PriceClass_100"
  comment             = "WinterReady static frontend"

  origin {
    domain_name              = aws_s3_bucket.frontend[0].bucket_regional_domain_name
    origin_id                = "winterready-frontend-s3"
    origin_access_control_id = aws_cloudfront_origin_access_control.frontend[0].id
  }

  default_cache_behavior {
    target_origin_id       = "winterready-frontend-s3"
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD", "OPTIONS"]
    cached_methods         = ["GET", "HEAD"]
    compress               = true

    forwarded_values {
      query_string = false
      cookies {
        forward = "none"
      }
    }

    function_association {
      event_type   = "viewer-request"
      function_arn = aws_cloudfront_function.frontend_router[0].arn
    }
  }

  custom_error_response {
    error_code            = 403
    response_code         = 200
    response_page_path    = "/index.html"
    error_caching_min_ttl = 10
  }

  custom_error_response {
    error_code            = 404
    response_code         = 200
    response_page_path    = "/index.html"
    error_caching_min_ttl = 10
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }
}

resource "aws_s3_object" "frontend" {
  for_each = var.enable_cloudfront_frontend ? fileset("${path.module}/../../apps/web/out", "**") : toset([])

  bucket        = aws_s3_bucket.frontend[0].id
  key           = each.value
  source        = "${path.module}/../../apps/web/out/${each.value}"
  etag          = filemd5("${path.module}/../../apps/web/out/${each.value}")
  content_type  = lookup(local.frontend_content_types, try(element(reverse(split(".", each.value)), 0), ""), "application/octet-stream")
  cache_control = endswith(each.value, ".html") ? "no-cache" : "public, max-age=31536000, immutable"
}

# ---------------------------------------------------------------------------
# Optional EventBridge custom bus (custom events are paid beyond free tier;
# keep enable_eventbridge_custom_bus = false for zero cost)
# ---------------------------------------------------------------------------
resource "aws_cloudwatch_event_bus" "custom" {
  count = var.enable_eventbridge_custom_bus ? 1 : 0
  name  = local.event_bus_name
}

resource "aws_iam_role" "eventbridge_to_sqs" {
  count = var.enable_eventbridge_custom_bus ? 1 : 0
  name  = "winterready-${var.environment}-eventbridge-to-sqs-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "events.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "eventbridge_to_sqs" {
  count = var.enable_eventbridge_custom_bus ? 1 : 0
  name  = "winterready-eventbridge-send-to-sqs"
  role  = aws_iam_role.eventbridge_to_sqs[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["sqs:SendMessage"]
      Resource = aws_sqs_queue.notification_jobs.arn
    }]
  })
}

resource "aws_cloudwatch_event_rule" "custom_simulation_events" {
  count          = var.enable_eventbridge_custom_bus ? 1 : 0
  name           = "winterready-${var.environment}-simulation-events"
  event_bus_name = aws_cloudwatch_event_bus.custom[0].name
  event_pattern = jsonencode({
    source = ["winterready.simulation"]
  })
}

resource "aws_cloudwatch_event_target" "custom_to_sqs" {
  count          = var.enable_eventbridge_custom_bus ? 1 : 0
  rule           = aws_cloudwatch_event_rule.custom_simulation_events[0].name
  event_bus_name = aws_cloudwatch_event_bus.custom[0].name
  arn            = aws_sqs_queue.notification_jobs.arn
  role_arn       = aws_iam_role.eventbridge_to_sqs[0].arn
}

# ---------------------------------------------------------------------------
# Optional AWS IoT Core sensor ingest (12-month free tier only — default off)
# ---------------------------------------------------------------------------
resource "aws_iot_thing" "sensor" {
  count = var.enable_iot_sensor_ingest ? 1 : 0
  name  = "winterready-${var.environment}-esp32-sensor"
}

resource "aws_iot_policy" "sensor" {
  count = var.enable_iot_sensor_ingest ? 1 : 0
  name  = "winterready-${var.environment}-sensor-policy"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["iot:Connect"]
        Resource = "arn:aws:iot:${var.aws_region}:${local.account_id}:client/winterready-*"
      },
      {
        Effect   = "Allow"
        Action   = ["iot:Publish"]
        Resource = "arn:aws:iot:${var.aws_region}:${local.account_id}:topic/winterready/${var.environment}/sensors/*"
      },
      {
        Effect   = "Allow"
        Action   = ["iot:Subscribe"]
        Resource = "arn:aws:iot:${var.aws_region}:${local.account_id}:topicfilter/winterready/${var.environment}/commands/*"
      },
      {
        Effect   = "Allow"
        Action   = ["iot:Receive"]
        Resource = "arn:aws:iot:${var.aws_region}:${local.account_id}:topic/winterready/${var.environment}/commands/*"
      }
    ]
  })
}

resource "aws_iot_certificate" "sensor" {
  count  = var.enable_iot_sensor_ingest ? 1 : 0
  active = true
}

resource "aws_iot_policy_attachment" "sensor" {
  count  = var.enable_iot_sensor_ingest ? 1 : 0
  policy = aws_iot_policy.sensor[0].name
  target = aws_iot_certificate.sensor[0].arn
}

resource "aws_iot_thing_principal_attachment" "sensor" {
  count     = var.enable_iot_sensor_ingest ? 1 : 0
  thing     = aws_iot_thing.sensor[0].name
  principal = aws_iot_certificate.sensor[0].arn
}

resource "aws_iam_role" "iot_rule" {
  count = var.enable_iot_sensor_ingest ? 1 : 0
  name  = "winterready-${var.environment}-iot-rule-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "iot.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "iot_rule" {
  count = var.enable_iot_sensor_ingest ? 1 : 0
  name  = "winterready-iot-send-to-sqs"
  role  = aws_iam_role.iot_rule[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["sqs:SendMessage"]
      Resource = aws_sqs_queue.notification_jobs.arn
    }]
  })
}

resource "aws_iot_topic_rule" "sensor_readings" {
  count       = var.enable_iot_sensor_ingest ? 1 : 0
  name        = local.iot_rule_name
  enabled     = true
  sql         = "SELECT * FROM 'winterready/${var.environment}/sensors/+'"
  sql_version = "2016-10-31"

  sqs {
    queue_url  = aws_sqs_queue.notification_jobs.id
    role_arn   = aws_iam_role.iot_rule[0].arn
    use_base64 = false
  }
}

data "aws_iot_endpoint" "sensor" {
  count         = var.enable_iot_sensor_ingest ? 1 : 0
  endpoint_type = "iot:Data-ATS"
}
