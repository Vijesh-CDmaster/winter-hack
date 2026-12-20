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
