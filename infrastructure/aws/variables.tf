variable "aws_region" {
  description = "Single AWS region for WinterReady deployment"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Deployment environment label"
  type        = string
  default     = "demo"
}

variable "alert_email" {
  description = "Optional email for AWS Budget alerts (NOT emergency contacts)"
  type        = string
  default     = ""
}

variable "allowed_origins" {
  description = "Allowed CORS frontend origins"
  type        = list(string)
  default     = ["http://localhost:3000"]
}

variable "enable_eventbridge_custom_bus" {
  description = "Disabled by default (no free tier for custom EventBridge events)"
  type        = bool
  default     = false
}

variable "enable_solver_container" {
  description = "Disabled by default (ECR 500MB free tier applies for 12 mo only)"
  type        = bool
  default     = false
}

variable "enable_cloudfront_frontend" {
  description = "Set true to deploy CloudFront + S3 static frontend hosting"
  type        = bool
  default     = false
}

variable "enable_cloudtrail" {
  description = "Deploy one CloudTrail management-event trail to S3 (one copy free)"
  type        = bool
  default     = true
}

variable "enable_scheduled_recalculation" {
  description = "Enable EventBridge Scheduler hourly prediction recalculation"
  type        = bool
  default     = true
}

variable "enable_iot_sensor_ingest" {
  description = "Enable AWS IoT Core thing/rule for the optional ESP32 sensor (12-month free tier only; default off)"
  type        = bool
  default     = false
}
