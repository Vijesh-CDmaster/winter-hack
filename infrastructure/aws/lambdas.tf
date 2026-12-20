# ---------------------------------------------------------------------------
# Lambda Functions, API Gateway Integrations, Routes, & Event Permissions
# ---------------------------------------------------------------------------
locals {
  lambda_env = {
    DYNAMODB_TABLE_NAME = aws_dynamodb_table.main.name
    S3_DATA_BUCKET      = aws_s3_bucket.data.id
    SNS_EVENTS_TOPIC    = aws_sns_topic.system_events.arn
    SNS_ALERTS_TOPIC    = aws_sns_topic.demo_alerts.arn
    PREDICTION_QUEUE    = aws_sqs_queue.prediction_jobs.id
    SIMULATION_QUEUE    = aws_sqs_queue.simulation_jobs.id
    NOTIFICATION_QUEUE  = aws_sqs_queue.notification_jobs.id
    WINTERREADY_ENV     = var.environment
  }

  api_lambdas = {
    summary       = { handler = "winterready_api.lambda_handlers.summary_handler", timeout = 15, memory = 512 }
    households    = { handler = "winterready_api.lambda_handlers.households_handler", timeout = 10, memory = 256 }
    events        = { handler = "winterready_api.lambda_handlers.events_handler", timeout = 60, memory = 1024 }
    checkins      = { handler = "winterready_api.lambda_handlers.checkins_handler", timeout = 10, memory = 256 }
    predictions   = { handler = "winterready_api.lambda_handlers.predictions_handler", timeout = 30, memory = 512 }
    scheduler     = { handler = "winterready_api.lambda_handlers.scheduler_handler", timeout = 60, memory = 1024 }
    tasks         = { handler = "winterready_api.lambda_handlers.tasks_handler", timeout = 10, memory = 256 }
    simulations   = { handler = "winterready_api.lambda_handlers.simulations_handler", timeout = 60, memory = 512 }
    audit         = { handler = "winterready_api.lambda_handlers.audit_handler", timeout = 10, memory = 256 }
    approve       = { handler = "winterready_api.lambda_handlers.workflow_approve_handler", timeout = 10, memory = 256 }
    notifications = { handler = "winterready_api.lambda_handlers.notifications_handler", timeout = 30, memory = 256 }
    streams       = { handler = "winterready_api.lambda_handlers.dynamodb_stream_handler", timeout = 30, memory = 256 }
  }

  api_routes = {
    "GET /api/v1/summary"                                  = "summary"
    "GET /api/v1/households"                               = "households"
    "POST /api/v1/households"                              = "households"
    "GET /api/v1/households/{id}"                          = "households"
    "PATCH /api/v1/households/{id}"                        = "households"
    "POST /api/v1/households/{id}/consent"                 = "households"
    "GET /api/v1/events"                                   = "events"
    "POST /api/v1/events"                                  = "events"
    "POST /api/v1/events/simulate"                         = "events"
    "POST /api/v1/check-ins"                               = "checkins"
    "GET /api/v1/check-ins"                                = "checkins"
    "POST /api/v1/check-ins/parse"                         = "checkins"
    "POST /api/v1/check-ins/review"                        = "checkins"
    "POST /api/v1/predictions/recompute"                   = "predictions"
    "POST /api/v1/scheduler/run"                           = "scheduler"
    "GET /api/v1/scheduler/queue"                          = "scheduler"
    "GET /api/v1/scheduler/explain/{household_or_task_id}" = "scheduler"
    "POST /api/v1/scheduler/approve"                       = "scheduler"
    "POST /api/v1/scheduler/override"                      = "scheduler"
    "GET /api/v1/responders"                               = "tasks"
    "GET /api/v1/responders/{id}/tasks"                    = "tasks"
    "POST /api/v1/tasks/{id}/accept"                       = "tasks"
    "POST /api/v1/tasks/{id}/reject"                       = "tasks"
    "POST /api/v1/tasks/{id}/arrive"                       = "tasks"
    "POST /api/v1/tasks/{id}/complete"                     = "tasks"
    "POST /api/v1/tasks/{id}/unable"                       = "tasks"
    "POST /api/v1/simulations"                             = "simulations"
    "GET /api/v1/simulations/{id}"                         = "simulations"
    "POST /api/v1/simulations/{id}/compare"                = "simulations"
    "POST /api/v1/simulations/latest/compare"              = "simulations"
    "POST /api/v1/simulations/{id}/replay"                 = "simulations"
    "GET /api/v1/audit"                                    = "audit"
    "POST /api/v1/workflow/approve"                        = "approve"
  }
}

locals {
  lambda_bundle_path = "${path.module}/build/winterready-api.zip"
}

resource "aws_s3_object" "lambda_bundle" {
  bucket      = aws_s3_bucket.data.id
  key         = "lambda/winterready-api.zip"
  source      = local.lambda_bundle_path
  source_hash = fileexists(local.lambda_bundle_path) ? filemd5(local.lambda_bundle_path) : "missing"

  lifecycle {
    precondition {
      condition     = fileexists(local.lambda_bundle_path)
      error_message = "Run .\\package_lambdas.ps1 before applying Terraform so Lambda dependencies are included."
    }
  }
}

resource "aws_lambda_function" "api" {
  for_each         = local.api_lambdas
  function_name    = "winterready-${var.environment}-${each.key}"
  role             = aws_iam_role.api_lambda.arn
  runtime          = "python3.12"
  handler          = each.value.handler
  s3_bucket        = aws_s3_object.lambda_bundle.bucket
  s3_key           = aws_s3_object.lambda_bundle.key
  source_code_hash = fileexists(local.lambda_bundle_path) ? filebase64sha256(local.lambda_bundle_path) : null
  timeout          = each.value.timeout
  memory_size      = each.value.memory

  tracing_config {
    mode = "Active" # AWS X-Ray — 100k traces/mo Always Free
  }

  environment {
    variables = local.lambda_env
  }
}

resource "aws_lambda_event_source_mapping" "dynamodb_streams" {
  event_source_arn               = aws_dynamodb_table.main.stream_arn
  function_name                  = aws_lambda_function.api["streams"].arn
  starting_position              = "LATEST"
  batch_size                     = 10
  bisect_batch_on_function_error = true
  maximum_retry_attempts         = 3
}

resource "aws_lambda_event_source_mapping" "notification_queue" {
  event_source_arn = aws_sqs_queue.notification_jobs.arn
  function_name    = aws_lambda_function.api["notifications"].arn
  batch_size       = 10
  enabled          = true
}

resource "aws_apigatewayv2_integration" "lambda" {
  for_each               = local.api_lambdas
  api_id                 = aws_apigatewayv2_api.http.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.api[each.key].invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "api" {
  for_each           = local.api_routes
  api_id             = aws_apigatewayv2_api.http.id
  route_key          = each.key
  target             = "integrations/${aws_apigatewayv2_integration.lambda[each.value].id}"
  authorization_type = "JWT"
  authorizer_id      = aws_apigatewayv2_authorizer.cognito.id
}

resource "aws_lambda_permission" "apigw" {
  for_each      = local.api_lambdas
  statement_id  = "AllowAPIGatewayInvoke-${each.key}"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.api[each.key].function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.http.execution_arn}/*/*"
}

# EventBridge Scheduler (Always Free: 14M invocations/mo) — disabled by default for demo safety
resource "aws_iam_role" "scheduler_invoke" {
  name = "winterready-${var.environment}-eb-scheduler-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "scheduler.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "scheduler_invoke" {
  name = "winterready-invoke-predictions"
  role = aws_iam_role.scheduler_invoke.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["lambda:InvokeFunction"]
      Resource = aws_lambda_function.api["predictions"].arn
    }]
  })
}

resource "aws_scheduler_schedule" "predictions_recompute" {
  count = var.enable_scheduled_recalculation ? 1 : 0
  name  = "winterready-${var.environment}-predictions-recompute"

  flexible_time_window {
    mode = "OFF"
  }

  schedule_expression = "rate(1 hour)"

  target {
    arn      = aws_lambda_function.api["predictions"].arn
    role_arn = aws_iam_role.scheduler_invoke.arn
  }
}

resource "aws_lambda_permission" "scheduler_predictions" {
  count         = var.enable_scheduled_recalculation ? 1 : 0
  statement_id  = "AllowEventBridgeSchedulerInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.api["predictions"].function_name
  principal     = "scheduler.amazonaws.com"
  source_arn    = aws_scheduler_schedule.predictions_recompute[0].arn
}
