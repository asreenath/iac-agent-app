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

variable "batch_size" {
  type        = number
  description = "Number of SQS messages per Lambda invocation."
  default     = 10
}

variable "table_billing_mode" {
  type        = string
  description = "DynamoDB billing mode."
  default     = "PAY_PER_REQUEST"
}

# --- DynamoDB Table ---

resource "aws_dynamodb_table" "orders" {
  name         = "orders"
  billing_mode = var.table_billing_mode
  hash_key     = "order_id"
  range_key    = "created_at"

  attribute {
    name = "order_id"
    type = "S"
  }

  attribute {
    name = "created_at"
    type = "N"
  }

  attribute {
    name = "customer_id"
    type = "S"
  }

  global_secondary_index {
    name            = "customer-orders-index"
    hash_key        = "customer_id"
    range_key       = "created_at"
    projection_type = "ALL"
  }

  point_in_time_recovery {
    enabled = true
  }

  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }

  tags = {
    team = "commerce"
    env  = "production"
  }
}

# --- SQS Queues ---

resource "aws_sqs_queue" "orders_dlq" {
  name                      = "incoming-orders-dlq"
  message_retention_seconds = 1209600
}

resource "aws_sqs_queue" "orders" {
  name                       = "incoming-orders"
  visibility_timeout_seconds = 900
  message_retention_seconds  = 345600

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.orders_dlq.arn
    maxReceiveCount     = 5
  })
}

# --- IAM Role and Policy ---

resource "aws_iam_role" "processor" {
  name = "order-processor-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })

  managed_policy_arns = [
    "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
  ]

  tags = {
    team = "commerce"
    env  = "production"
  }
}

resource "aws_iam_role_policy" "processor" {
  name = "order-processor-policy"
  role = aws_iam_role.processor.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "sqs:ReceiveMessage",
          "sqs:DeleteMessage",
          "sqs:GetQueueAttributes"
        ]
        Resource = aws_sqs_queue.orders.arn
      },
      {
        Effect = "Allow"
        Action = [
          "dynamodb:PutItem",
          "dynamodb:UpdateItem",
          "dynamodb:GetItem"
        ]
        Resource = [
          aws_dynamodb_table.orders.arn,
          "${aws_dynamodb_table.orders.arn}/index/*"
        ]
      }
    ]
  })
}

# --- Lambda Function ---

resource "aws_lambda_function" "order_processor" {
  function_name = "order-processor"
  runtime       = "python3.12"
  handler       = "handler.process_order"
  role          = aws_iam_role.processor.arn
  memory_size   = 256
  timeout       = 60

  s3_bucket = "acme-deploy-artifacts"
  s3_key    = "lambdas/order-processor/latest.zip"

  environment {
    variables = {
      TABLE_NAME = aws_dynamodb_table.orders.name
      DLQ_URL    = aws_sqs_queue.orders_dlq.url
    }
  }

  depends_on = [aws_iam_role_policy.processor]

  tags = {
    team = "commerce"
    env  = "production"
  }
}

# --- SQS Event Source Mapping ---

resource "aws_lambda_event_source_mapping" "sqs_trigger" {
  event_source_arn                   = aws_sqs_queue.orders.arn
  function_name                      = aws_lambda_function.order_processor.arn
  batch_size                         = var.batch_size
  maximum_batching_window_in_seconds = 5

  function_response_types = ["ReportBatchItemFailures"]
}

# --- Outputs ---

output "queue_url" {
  description = "URL to send order events to."
  value       = aws_sqs_queue.orders.url
}

output "table_name" {
  description = "DynamoDB table name for orders."
  value       = aws_dynamodb_table.orders.name
}

output "function_arn" {
  description = "ARN of the processor Lambda."
  value       = aws_lambda_function.order_processor.arn
}
