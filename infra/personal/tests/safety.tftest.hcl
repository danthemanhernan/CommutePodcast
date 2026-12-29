# Only local mock values are used: no credentials, AWS reads, or resource creation.
mock_provider "aws" {
  override_during = plan
  mock_data "aws_iam_policy_document" {
    defaults = {
      json = "{\"Version\":\"2012-10-17\",\"Statement\":[]}"
    }
  }
  mock_resource "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::123456789012:role/mock-worker" }
  }
  mock_resource "aws_cloudwatch_log_group" {
    defaults = { arn = "arn:aws:logs:us-west-2:123456789012:log-group:mock-worker" }
  }
  mock_resource "aws_cloudfront_distribution" {
    defaults = { domain_name = "example.cloudfront.net" }
  }
  mock_resource "aws_security_group" {
    defaults = { ingress = [], egress = [] }
  }
}

variables {
  region            = "us-west-2"
  account_id        = "123456789012"
  availability_zone = "us-west-2a"
  podcast_bucket    = "example-private-state"
  state_read_prefix = "private-state"
  image_digest      = "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
}

run "acceptance_task_boundaries" {
  command = plan
  assert {
    condition     = aws_ecs_task_definition.worker[0].requires_compatibilities == toset(["FARGATE"]) && aws_ecs_task_definition.worker[0].network_mode == "awsvpc"
    error_message = "Use a standalone Fargate-compatible task."
  }
  assert {
    condition     = jsondecode(aws_ecs_task_definition.worker[0].container_definitions)[0].entryPoint == ["timeout", "--signal=TERM", "--kill-after=10s", "600s", "commute-podcast", "--config", "/opt/commute/podcast.toml"]
    error_message = "Default task must only run the finite read-only deployment acceptance."
  }
  assert {
    condition     = jsondecode(aws_ecs_task_definition.worker[0].container_definitions)[0].readonlyRootFilesystem && jsondecode(aws_ecs_task_definition.worker[0].container_definitions)[0].user == "10001:10001"
    error_message = "The worker must remain non-root with a read-only root."
  }
  assert {
    condition     = length(jsondecode(aws_ecs_task_definition.worker[0].container_definitions)[0].secrets) == 0
    error_message = "Acceptance must not inject a speech key by default."
  }
  assert {
    condition     = jsondecode(aws_ecs_task_definition.worker[0].container_definitions)[0].image == "ghcr.io/danthemanhernan/commute-podcast-worker@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    error_message = "Task deployment must pin the release digest."
  }
  assert {
    condition     = length(aws_security_group.worker.ingress) == 0 && aws_vpc_security_group_egress_rule.https.to_port == 443 && aws_vpc_security_group_egress_rule.https.from_port == 443
    error_message = "Worker must expose no inbound ports and allow HTTPS egress only."
  }
  assert {
    condition     = aws_cloudwatch_log_group.worker.retention_in_days == 14
    error_message = "Keep bounded logs."
  }
}

run "reject_unbounded_state_scope" {
  command = plan
  variables {
    state_read_prefix = "*"
  }
  expect_failures = [var.state_read_prefix]
}
run "reject_mutable_image" {
  command = plan
  variables {
    image_digest = "latest"
  }
  expect_failures = [var.image_digest]
}

run "foundation_cannot_launch" {
  command = plan
  variables {
    image_digest = null
  }
  assert {
    condition     = length(aws_ecs_task_definition.worker) == 0
    error_message = "No task definition should exist until an actual public GHCR digest is provided."
  }
}

run "reject_repository_with_tag" {
  command = plan
  variables {
    image_repository = "ghcr.io/example/worker:latest"
  }
  expect_failures = [var.image_repository]
}

run "isolated_destination_is_explicit_in_task" {
  command = plan
  variables {
    isolated_publish_id = "publish-test"
    delivery_prefix     = "delivery"
  }
  assert {
    condition = contains(
      jsondecode(aws_ecs_task_definition.worker[0].container_definitions)[0].environment,
      { name = "PODCAST_PUBLISH_S3_URI", value = "s3://example-private-state/delivery/acceptance/publish-test" }
    )
    error_message = "The command must receive only the explicit isolated destination, never production defaults."
  }
}
