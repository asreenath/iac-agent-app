terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "us-east-1"
}

variable "retention_days" {
  type        = number
  description = "SQS message retention in days."
  default     = 7
}

# --- S3 Bucket ---

resource "aws_s3_bucket" "uploads" {
  bucket = "acme-uploads-prod"

  tags = {
    team = "data-engineering"
    env  = "production"
  }
}

resource "aws_s3_bucket_versioning" "uploads" {
  bucket = aws_s3_bucket.uploads.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "uploads" {
  bucket = aws_s3_bucket.uploads.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# --- SNS Topic ---

resource "aws_sns_topic" "upload_notifications" {
  name         = "upload-notifications"
  display_name = "Upload Notifications"
}

# --- SQS Queues ---

resource "aws_sqs_queue" "processing_dlq" {
  name                      = "file-processing-dlq"
  message_retention_seconds = 1209600
}

resource "aws_sqs_queue" "processing" {
  name                       = "file-processing"
  visibility_timeout_seconds = 300
  message_retention_seconds  = var.retention_days * 86400

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.processing_dlq.arn
    maxReceiveCount     = 3
  })
}

resource "aws_sqs_queue" "analytics" {
  name                       = "file-analytics"
  visibility_timeout_seconds = 120
  message_retention_seconds  = 604800
}

# --- SNS Subscriptions ---

resource "aws_sns_topic_subscription" "to_processing" {
  topic_arn            = aws_sns_topic.upload_notifications.arn
  protocol             = "sqs"
  endpoint             = aws_sqs_queue.processing.arn
  raw_message_delivery = true
}

resource "aws_sns_topic_subscription" "to_analytics" {
  topic_arn            = aws_sns_topic.upload_notifications.arn
  protocol             = "sqs"
  endpoint             = aws_sqs_queue.analytics.arn
  raw_message_delivery = true

  filter_policy = jsonencode({
    file_type = ["csv", "parquet"]
  })
}

# --- SQS Policies (allow SNS to send) ---

resource "aws_sqs_queue_policy" "processing_policy" {
  queue_url = aws_sqs_queue.processing.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "sns.amazonaws.com" }
      Action    = "sqs:SendMessage"
      Resource  = aws_sqs_queue.processing.arn
      Condition = {
        ArnEquals = {
          "aws:SourceArn" = aws_sns_topic.upload_notifications.arn
        }
      }
    }]
  })
}

resource "aws_sqs_queue_policy" "analytics_policy" {
  queue_url = aws_sqs_queue.analytics.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "sns.amazonaws.com" }
      Action    = "sqs:SendMessage"
      Resource  = aws_sqs_queue.analytics.arn
      Condition = {
        ArnEquals = {
          "aws:SourceArn" = aws_sns_topic.upload_notifications.arn
        }
      }
    }]
  })
}

# --- S3 Notification to SNS ---

resource "aws_s3_bucket_notification" "uploads" {
  bucket = aws_s3_bucket.uploads.id

  topic {
    topic_arn     = aws_sns_topic.upload_notifications.arn
    events        = ["s3:ObjectCreated:*"]
    filter_prefix = "incoming/"
  }

  depends_on = [aws_sns_topic.upload_notifications]
}

# --- Outputs ---

output "processing_queue_url" {
  description = "URL of the processing queue."
  value       = aws_sqs_queue.processing.url
}

output "analytics_queue_url" {
  description = "URL of the analytics queue."
  value       = aws_sqs_queue.analytics.url
}

output "topic_arn" {
  description = "ARN of the notifications topic."
  value       = aws_sns_topic.upload_notifications.arn
}
