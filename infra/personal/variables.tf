variable "region" {
  type        = string
  description = "AWS region containing the existing private state bucket."
}
variable "account_id" {
  type        = string
  description = "Expected AWS account; provider refuses other accounts."
  validation {
    condition     = can(regex("^[0-9]{12}$", var.account_id))
    error_message = "Use a 12-digit AWS account ID."
  }
}
variable "name" {
  type        = string
  default     = "commute-podcast-worker"
  description = "Unique AWS installation name."
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,39}$", var.name))
    error_message = "Use 3–40 lowercase letters, digits and hyphens, starting with a letter."
  }
}
variable "availability_zone" {
  type        = string
  description = "One available AZ in the selected region; one finite job needs one subnet."
}
variable "vpc_cidr" {
  type        = string
  default     = "10.78.0.0/24"
  description = "Dedicated worker network; not peered with existing networks."
  validation {
    condition     = can(cidrnetmask(var.vpc_cidr)) && can(cidrsubnet(var.vpc_cidr, 1, 0))
    error_message = "Supply an IPv4 CIDR that can be split into two subnets."
  }
}
variable "image_repository" {
  type        = string
  default     = "ghcr.io/danthemanhernan/commute-podcast-worker"
  description = "Public GHCR repository, without a tag or digest. No registry credentials are injected."
  validation {
    condition     = can(regex("^ghcr[.]io/[a-z0-9][a-z0-9-]*/[a-z0-9][a-z0-9._-]*$", var.image_repository))
    error_message = "Use a public ghcr.io/owner/image repository without a tag or digest."
  }
}
variable "image_digest" {
  type        = string
  default     = null
  nullable    = true
  description = "Verified public GHCR release digest. Null creates the foundation without a runnable task."
  validation {
    condition     = var.image_digest == null || can(regex("^sha256:[0-9a-f]{64}$", var.image_digest))
    error_message = "Use an immutable sha256 image digest, not a mutable tag."
  }
}
variable "cpu_architecture" {
  type        = string
  default     = "ARM64"
  description = "Must match the pushed image; ARM64 is suitable for the tested laptop build."
  validation {
    condition     = contains(["ARM64", "X86_64"], var.cpu_architecture)
    error_message = "Use ARM64 or X86_64."
  }
}
variable "podcast_bucket" {
  type        = string
  description = "Podcast bucket shared by delivery and private-state prefixes. Imported for an existing installation; created for a new one."
  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$", var.podcast_bucket))
    error_message = "Use an S3 bucket name."
  }
}
variable "state_read_prefix" {
  type        = string
  description = "Existing private state prefix, without slashes at either end. Read-only access only."
  validation {
    condition     = length(var.state_read_prefix) > 0 && !startswith(var.state_read_prefix, "/") && !endswith(var.state_read_prefix, "/") && !can(regex("[?*]", var.state_read_prefix))
    error_message = "Use a nonempty literal prefix without leading/trailing slash or wildcards."
  }
}
variable "runtime_secret_arns" {
  type        = map(string)
  default     = {}
  description = "Optional ENV_NAME => existing Secrets Manager secret ARN. No secret values enter Terraform. Empty for acceptance; no speech key is needed."
  validation {
    condition = alltrue([for name, arn in var.runtime_secret_arns :
      can(regex("^[A-Z][A-Z0-9_]*$", name)) && can(regex("^arn:aws:secretsmanager:[a-z0-9-]+:[0-9]{12}:secret:.+$", arn))
    ])
    error_message = "Use uppercase environment names and complete Secrets Manager secret ARNs."
  }
}
variable "enable_render_writes" {
  type        = bool
  default     = false
  description = "Allow conditional writes to private narration artifacts and the existing speech ledger only. Does not enable speech or grant policy/publication writes."
}
variable "enable_polly_speech" {
  type        = bool
  default     = false
  description = "Explicitly allow paid Polly synthesis in this region; keep false until sample approval. No API key/secret required."
  validation {
    condition     = !var.enable_polly_speech || var.enable_render_writes
    error_message = "Polly activation requires the separately reviewed durable render write scope."
  }
}
variable "secret_kms_key_arns" {
  type        = set(string)
  default     = []
  description = "Optional customer-managed KMS keys for those secrets; omitted for AWS-managed encryption."
}
variable "state_kms_key_arn" {
  type        = string
  default     = null
  nullable    = true
  description = "Optional existing SSE-KMS key for state reads. Current installation uses SSE-S3."
}

variable "engine_revision" {
  type        = string
  default     = null
  nullable    = true
  description = "Verified image source commit; required by approved-input planning jobs."
  validation {
    condition     = var.engine_revision == null || can(regex("^[0-9a-f]{40}$", var.engine_revision))
    error_message = "Use the full engine commit SHA."
  }
}

variable "isolated_publish_id" {
  type        = string
  default     = null
  nullable    = true
  description = "Optional literal acceptance destination ID. Never selects the production feed."
  validation {
    condition     = var.isolated_publish_id == null || can(regex("^[a-z0-9]+(-[a-z0-9]+)*$", var.isolated_publish_id))
    error_message = "Use a literal lowercase acceptance ID without slashes or wildcards."
  }
}
variable "enable_isolated_publish_writes" {
  type        = bool
  default     = false
  description = "Allow conditional saved-audio publication only in the selected acceptance prefixes. No narration, ledger or production writes."
  validation {
    condition     = !var.enable_isolated_publish_writes || (var.isolated_publish_id != null && !var.enable_render_writes && !var.enable_polly_speech)
    error_message = "Isolated publishing requires an explicit acceptance ID and disabled speech/render-write flags."
  }
}
