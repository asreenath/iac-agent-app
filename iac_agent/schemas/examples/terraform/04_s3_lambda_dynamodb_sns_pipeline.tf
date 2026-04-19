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

variable "notification_email" {
  type        = string
  description = "Email address for completion notifications."
}

variable "lambda_memory" {
  type        = number
  description = "Memory allocation for processor Lambda (MB)."
  default     = 512
}

# --- S3 Bucket ---

resource "aws_s3_bucket" "input" {
  bucket = "acme-file-input-prod"

  tags = {
    team = "data-platform"
    env  = "production"
  }
}

resource "aws_s3_bucket_versioning" "input" {
  bucket = aws_s3_bucket.input.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "input" {
  bucket = aws_s3_bucket.input.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "input" {
  bucket = aws_s3_bucket.input.id

  rule {
    id     = "cleanup-processed"
    status = "Enabled"

    expiration {
      days = 30
    }

    filter {
      prefix = "processed/"
    }
  }
}

# --- DynamoDB Table ---

resource "aws_dynamodb_table" "results" {
  name         = "file-processing-results"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "file_id"
  range_key    = "processed_at"

  attribute {
    name = "file_id"
    type = "S"
  }

  attribute {
    name = "processed_at"
    type = "N"
  }

  attribute {
    name = "status"
    type = "S"
  }

  global_secondary_index {
    name            = "status-index"
    hash_key        = "status"
    range_key       = "processed_at"
    projection_type = "KEYS_ONLY"
  }

  point_in_time_recovery {
    enabled = true
  }

  tags = {
    team = "data-platform"
    env  = "production"
  }
}

# --- SNS Topic ---

resource "aws_sns_topic" "completion" {
  name         = "file-processing-complete"
  display_name = "File Processing Complete"
}

resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.completion.arn
  protocol  = "email"
  endpoint  = var.notification_email
}

# --- IAM Role and Policy ---

resource "aws_iam_role" "processor" {
  name = "file-processor-role"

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
    team = "data-platform"
    env  = "production"
  }
}

resource "aws_iam_role_policy" "processor" {
  name = "file-processor-policy"
  role = aws_iam_role.processor.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:PutObject"]
        Resource = "${aws_s3_bucket.input.arn}/*"
      },
      {
        Effect   = "Allow"
        Action   = ["dynamodb:PutItem", "dynamodb:UpdateItem"]
        Resource = aws_dynamodb_table.results.arn
      },
      {
        Effect   = "Allow"
        Action   = ["sns:Publish"]
        Resource = aws_sns_topic.completion.arn
      }
    ]
  })
}

# --- Lambda Function ---

resource "aws_lambda_function" "processor" {
  function_name = "file-processor"
  runtime       = "python3.12"
  handler       = "handler.process_file"
  role          = aws_iam_role.processor.arn
  memory_size   = var.lambda_memory
  timeout       = 300

  s3_bucket = "acme-deploy-artifacts"
  s3_key    = "lambdas/file-processor/latest.zip"

  environment {
    variables = {
      TABLE_NAME    = aws_dynamodb_table.results.name
      TOPIC_ARN     = aws_sns_topic.completion.arn
      OUTPUT_PREFIX = "processed/"
    }
  }

  depends_on = [aws_iam_role_policy.processor]

  tags = {
    team = "data-platform"
    env  = "production"
  }
}

# --- S3 -> Lambda Trigger ---

resource "aws_lambda_permission" "s3_invoke" {
  statement_id  = "AllowS3Invoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.processor.function_name
  principal     = "s3.amazonaws.com"
  source_arn    = aws_s3_bucket.input.arn
}

resource "aws_s3_bucket_notification" "input" {
  bucket = aws_s3_bucket.input.id

  lambda_function {
    lambda_function_arn = aws_lambda_function.processor.arn
    events             = ["s3:ObjectCreated:*"]
    filter_prefix      = "incoming/"
    filter_suffix      = ".csv"
  }

  depends_on = [aws_lambda_permission.s3_invoke]
}

# --- Outputs ---

output "input_bucket_name" {
  description = "Bucket name to upload files to."
  value       = aws_s3_bucket.input.id
}

output "results_table_name" {
  description = "DynamoDB table with processing results."
  value       = aws_dynamodb_table.results.name
}

output "notification_topic_arn" {
  description = "SNS topic ARN for completion events."
  value       = aws_sns_topic.completion.arn
}

output "processor_function_arn" {
  description = "ARN of the file processor Lambda."
  value       = aws_lambda_function.processor.arn
}
