locals {
  tags              = { Project = var.name, ManagedBy = "Terraform", Purpose = "personal-worker" }
  container_name    = "worker"
  isolated_delivery = var.isolated_publish_id == null ? null : "${var.delivery_prefix}/acceptance/${var.isolated_publish_id}"
  isolated_catalog  = var.isolated_publish_id == null ? null : "${var.state_read_prefix}/acceptance/${var.isolated_publish_id}"

  state_arn = "arn:aws:s3:::${var.podcast_bucket}"
  # Read-only S3 acceptance; logs emit booleans, never private keys or payloads.
  acceptance_entrypoint = ["timeout", "--signal=TERM", "--kill-after=10s", "600s", "commute-podcast", "--config", "/opt/commute/podcast.toml"]
}

# Existing installations retain their old ECR images for rollback. This removes
# Terraform ownership without deleting a repository; fresh installs create none.
removed {
  from = aws_ecr_repository.worker
  lifecycle {
    destroy = false
  }
}

resource "aws_cloudwatch_log_group" "worker" {
  tags              = local.tags
  name              = "/commute-podcast/${var.name}"
  retention_in_days = 14
}

resource "aws_ecs_cluster" "worker" {
  tags = local.tags
  name = var.name
  setting {
    name  = "containerInsights"
    value = "disabled"
  }
}

resource "aws_vpc" "worker" {
  tags                 = local.tags
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true
}
resource "aws_internet_gateway" "worker" {
  tags   = local.tags
  vpc_id = aws_vpc.worker.id
}
resource "aws_subnet" "worker" {
  tags                    = local.tags
  vpc_id                  = aws_vpc.worker.id
  cidr_block              = cidrsubnet(var.vpc_cidr, 1, 0)
  availability_zone       = var.availability_zone
  map_public_ip_on_launch = false
}
resource "aws_route_table" "worker" {
  tags   = local.tags
  vpc_id = aws_vpc.worker.id
}
resource "aws_route" "internet" {
  route_table_id         = aws_route_table.worker.id
  destination_cidr_block = "0.0.0.0/0"
  gateway_id             = aws_internet_gateway.worker.id
}
resource "aws_route_table_association" "worker" {
  subnet_id      = aws_subnet.worker.id
  route_table_id = aws_route_table.worker.id
}
resource "aws_security_group" "worker" {
  tags        = local.tags
  name_prefix = "${var.name}-"
  description = "Finite worker: no ingress; outbound HTTPS only. VPC DNS uses the resolver."
  vpc_id      = aws_vpc.worker.id
  # No inbound rules, even though each launched task receives a temporary public IP.
}
resource "aws_vpc_security_group_egress_rule" "https" {
  tags              = local.tags
  security_group_id = aws_security_group.worker.id
  description       = "Pull public images, send logs, read S3 and call approved HTTPS providers"
  cidr_ipv4         = "0.0.0.0/0"
  from_port         = 443
  to_port           = 443
  ip_protocol       = "tcp"
}

# ECS obtains short-lived role credentials. Neither role can be assumed by GitHub.
data "aws_iam_policy_document" "task_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [var.account_id]
    }
    condition {
      test     = "ArnLike"
      variable = "aws:SourceArn"
      values   = ["arn:aws:ecs:${var.region}:${var.account_id}:*"]
    }
  }
}
resource "aws_iam_role" "execution" {
  tags               = local.tags
  name               = "${var.name}-execution"
  assume_role_policy = data.aws_iam_policy_document.task_trust.json
}
resource "aws_iam_role" "task" {
  tags               = local.tags
  name               = "${var.name}-task"
  assume_role_policy = data.aws_iam_policy_document.task_trust.json
}
data "aws_iam_policy_document" "execution" {
  statement {
    sid       = "WriteOwnLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.worker.arn}:*"]
  }
  dynamic "statement" {
    for_each = length(var.runtime_secret_arns) > 0 ? [1] : []
    content {
      sid       = "InjectSelectedSecrets"
      actions   = ["secretsmanager:GetSecretValue"]
      resources = values(var.runtime_secret_arns)
    }
  }
  dynamic "statement" {
    for_each = length(var.secret_kms_key_arns) > 0 ? [1] : []
    content {
      sid       = "DecryptSelectedSecrets"
      actions   = ["kms:Decrypt"]
      resources = var.secret_kms_key_arns
      condition {
        test     = "StringEquals"
        variable = "kms:ViaService"
        values   = ["secretsmanager.${var.region}.amazonaws.com"]
      }
    }
  }
}
resource "aws_iam_role_policy" "execution" {
  name   = "runtime-bootstrap"
  role   = aws_iam_role.execution.id
  policy = data.aws_iam_policy_document.execution.json
}
data "aws_iam_policy_document" "task" {
  dynamic "statement" {
    for_each = var.enable_polly_speech ? [1] : []
    content {
      sid       = "SynthesizeWithPolly"
      actions   = ["polly:SynthesizeSpeech"]
      resources = ["*"] # Built-in voices have no installation-owned resource ARN.
      condition {
        test     = "StringEquals"
        variable = "aws:RequestedRegion"
        values   = [var.region]
      }
    }
  }
  statement {
    sid       = "ListPrivatePrefix"
    actions   = ["s3:ListBucket"]
    resources = [local.state_arn]
    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = ["${var.state_read_prefix}/*"]
    }
  }
  statement {
    sid       = "ReadPrivatePrefix"
    actions   = ["s3:GetObject"]
    resources = ["${local.state_arn}/${var.state_read_prefix}/*"]
  }
  dynamic "statement" {
    for_each = var.state_kms_key_arn == null ? [] : [var.state_kms_key_arn]
    content {
      sid       = "DecryptPrivateState"
      actions   = (var.enable_render_writes || var.enable_isolated_publish_writes) ? ["kms:Decrypt", "kms:GenerateDataKey"] : ["kms:Decrypt"]
      resources = [statement.value]
      condition {
        test     = "StringEquals"
        variable = "kms:ViaService"
        values   = ["s3.${var.region}.amazonaws.com"]
      }
    }
  }
  dynamic "statement" {
    for_each = var.enable_render_writes ? [1] : []
    content {
      sid       = "CreatePrivateNarrationArtifacts"
      actions   = ["s3:PutObject"]
      resources = ["${local.state_arn}/${var.state_read_prefix}/series/*/narration/*"]
      condition {
        test     = "StringEquals"
        variable = "s3:if-none-match"
        values   = ["*"]
      }
    }
  }
  dynamic "statement" {
    for_each = var.enable_render_writes ? [1] : []
    content {
      sid       = "ReserveExistingSpeechLedger"
      actions   = ["s3:PutObject"]
      resources = ["${local.state_arn}/${var.state_read_prefix}/controls/speech-ledger.json"]
      condition {
        test     = "Null"
        variable = "s3:if-match"
        values   = ["false"]
      }
    }
  }
  dynamic "statement" {
    for_each = var.enable_isolated_publish_writes ? [1] : []
    content {
      sid       = "ListIsolatedDelivery"
      actions   = ["s3:ListBucket"]
      resources = [local.state_arn]
      condition {
        test     = "StringLike"
        variable = "s3:prefix"
        values   = ["${local.isolated_delivery}/*"]
      }
    }
  }
  dynamic "statement" {
    for_each = var.enable_isolated_publish_writes ? [1] : []
    content {
      sid       = "ReadIsolatedDelivery"
      actions   = ["s3:GetObject"]
      resources = ["${local.state_arn}/${local.isolated_delivery}/*"]
    }
  }
  dynamic "statement" {
    for_each = var.enable_isolated_publish_writes ? [1] : []
    content {
      sid     = "CreateIsolatedPublicationArtifacts"
      actions = ["s3:PutObject"]
      resources = [
        "${local.state_arn}/${local.isolated_delivery}/media/*",
        "${local.state_arn}/${local.isolated_catalog}/series/*/episodes/*",
        "${local.state_arn}/${local.isolated_catalog}/backups/*",
      ]
      condition {
        test     = "StringEquals"
        variable = "s3:if-none-match"
        values   = ["*"]
      }
    }
  }
  dynamic "statement" {
    for_each = var.enable_isolated_publish_writes ? [1] : []
    content {
      sid       = "CreateIsolatedFeed"
      actions   = ["s3:PutObject"]
      resources = ["${local.state_arn}/${local.isolated_delivery}/feed.xml"]
      condition {
        test     = "StringEquals"
        variable = "s3:if-none-match"
        values   = ["*"]
      }
    }
  }
  dynamic "statement" {
    for_each = var.enable_isolated_publish_writes ? [1] : []
    content {
      sid       = "UpdateIsolatedFeed"
      actions   = ["s3:PutObject"]
      resources = ["${local.state_arn}/${local.isolated_delivery}/feed.xml"]
      condition {
        test     = "Null"
        variable = "s3:if-match"
        values   = ["false"]
      }
    }
  }

}
resource "aws_iam_role_policy" "task" {
  name   = "private-state-read-only"
  role   = aws_iam_role.task.id
  policy = data.aws_iam_policy_document.task.json
}

resource "aws_ecs_task_definition" "worker" {
  tags                     = local.tags
  count                    = var.image_digest == null ? 0 : 1
  family                   = var.name
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = "512"
  memory                   = "1024"
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn
  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = var.cpu_architecture
  }
  volume {
    name                = "work"
    configure_at_launch = false
  }
  container_definitions = jsonencode([{
    name                   = local.container_name
    image                  = "${var.image_repository}@${var.image_digest}"
    essential              = true
    user                   = "10001:10001"
    readonlyRootFilesystem = true
    entryPoint             = local.acceptance_entrypoint
    command                = ["check-deployment"]
    stopTimeout            = 30
    # Match ECS API empty-list defaults so a post-apply plan stays unchanged.
    linuxParameters = { capabilities = { add = [], drop = ["ALL"] } }
    portMappings    = []
    systemControls  = []
    volumesFrom     = []
    mountPoints     = [{ sourceVolume = "work", containerPath = "/work", readOnly = false }]
    environment = concat([
      { name = "TMPDIR", value = "/work" },
      { name = "PODCAST_CHECK_BUCKET", value = var.podcast_bucket },
      { name = "PODCAST_CHECK_PREFIX", value = var.state_read_prefix },
      ], var.engine_revision == null ? [] : [
      { name = "PODCAST_ENGINE_REVISION", value = var.engine_revision },
      { name = "PODCAST_IMAGE_DIGEST", value = var.image_digest },
      ], var.isolated_publish_id == null ? [] : [
      { name = "PODCAST_PUBLISH_S3_URI", value = "s3://${var.podcast_bucket}/${local.isolated_delivery}" },
      { name = "PODCAST_PUBLISH_BASE_URL", value = "https://${aws_cloudfront_distribution.podcast.domain_name}/${local.isolated_delivery}" },
    ])
    secrets = [for name, arn in var.runtime_secret_arns : { name = name, valueFrom = arn }]
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.worker.name
        awslogs-region        = var.region
        awslogs-stream-prefix = "task"
        mode                  = "non-blocking"
        max-buffer-size       = "4m"
      }
    }
  }])
  depends_on = [aws_iam_role_policy.execution, aws_iam_role_policy.task]
}
