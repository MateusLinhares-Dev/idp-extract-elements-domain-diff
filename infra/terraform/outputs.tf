output "api_url" {
  value = aws_apigatewayv2_stage.default.invoke_url
}

output "secret_name" {
  description = "Preencha com aws secretsmanager put-secret-value (veja secrets.tf)"
  value       = aws_secretsmanager_secret.app.name
}

output "jobs_topic_arn" {
  value = aws_sns_topic.jobs.arn
}

output "jobs_dlq_url" {
  value = aws_sqs_queue.jobs_dlq.url
}

output "redis_endpoint" {
  value = aws_elasticache_replication_group.jobs.primary_endpoint_address
}

output "log_groups" {
  value = {
    api    = aws_cloudwatch_log_group.api.name
    worker = aws_cloudwatch_log_group.worker.name
    access = aws_cloudwatch_log_group.api_access.name
  }
}
