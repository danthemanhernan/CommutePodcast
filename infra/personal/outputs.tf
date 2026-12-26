output "repository_url" {
  description = "Push the tested image here, then verify its registry digest matches the task definition."
  value       = aws_ecr_repository.worker.repository_url
}
output "cluster_arn" {
  value = aws_ecs_cluster.worker.arn
}
output "task_definition_arn" {
  value = try(aws_ecs_task_definition.worker[0].arn, null)
}
output "log_group" {
  value = aws_cloudwatch_log_group.worker.name
}
output "network_configuration" {
  description = "Input to ECS RunTask. A public IP lasts only while the task is running."
  value = {
    awsvpcConfiguration = {
      subnets        = [aws_subnet.worker.id]
      securityGroups = [aws_security_group.worker.id]
      assignPublicIp = "ENABLED"
    }
  }
}
output "podcast_bucket" {
  value = aws_s3_bucket.podcast.id
}
output "podcast_base_url" {
  description = "Private installation output: possession-based podcast URL. Do not publish in CI or public documentation."
  value       = "https://${aws_cloudfront_distribution.podcast.domain_name}/${var.delivery_prefix}"
  sensitive   = true
}
