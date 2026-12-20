output "dynamodb_table_name" {
  value = aws_dynamodb_table.main.name
}

output "s3_data_bucket" {
  value = aws_s3_bucket.data.id
}

output "cognito_user_pool_id" {
  value = aws_cognito_user_pool.main.id
}

output "cognito_app_client_id" {
  value = aws_cognito_user_pool_client.web.id
}

output "cognito_hosted_ui_url" {
  value = "https://${aws_cognito_user_pool_domain.managed.domain}.auth.${var.aws_region}.amazoncognito.com"
}

output "api_gateway_url" {
  value = aws_apigatewayv2_stage.v1.invoke_url
}

output "prediction_queue_url" {
  value = aws_sqs_queue.prediction_jobs.id
}

output "simulation_queue_url" {
  value = aws_sqs_queue.simulation_jobs.id
}

output "storm_workflow_arn" {
  value = aws_sfn_state_machine.storm_workflow.arn
}

output "sns_system_events_arn" {
  value = aws_sns_topic.system_events.arn
}

output "notification_queue_url" {
  value = aws_sqs_queue.notification_jobs.id
}

output "cloudwatch_dashboard_name" {
  value = aws_cloudwatch_dashboard.ops.dashboard_name
}

output "cloudtrail_trail_arn" {
  value = var.enable_cloudtrail ? aws_cloudtrail.management[0].arn : null
}

output "frontend_bucket_name" {
  value = var.enable_cloudfront_frontend ? aws_s3_bucket.frontend[0].id : null
}

output "cloudfront_domain_name" {
  value = var.enable_cloudfront_frontend ? aws_cloudfront_distribution.frontend[0].domain_name : null
}

output "eventbridge_custom_bus_name" {
  value = var.enable_eventbridge_custom_bus ? aws_cloudwatch_event_bus.custom[0].name : null
}

output "iot_endpoint" {
  value = var.enable_iot_sensor_ingest ? data.aws_iot_endpoint.sensor[0].endpoint_address : null
}

output "iot_sensor_certificate_pem" {
  value     = var.enable_iot_sensor_ingest ? aws_iot_certificate.sensor[0].certificate_pem : null
  sensitive = true
}

output "iot_sensor_private_key" {
  value     = var.enable_iot_sensor_ingest ? aws_iot_certificate.sensor[0].private_key : null
  sensitive = true
}
