variable "delivery_prefix" {
  type        = string
  description = "CloudFront-readable delivery prefix, distinct from private state; no slashes at either end."
  default     = "delivery"
  validation {
    condition = (
      length(var.delivery_prefix) > 0 &&
      !startswith(var.delivery_prefix, "/") && !endswith(var.delivery_prefix, "/") &&
      !can(regex("[?*]", var.delivery_prefix)) &&
      var.delivery_prefix != var.state_read_prefix &&
      !startswith(var.state_read_prefix, "${var.delivery_prefix}/") &&
      !startswith(var.delivery_prefix, "${var.state_read_prefix}/")
    )
    error_message = "Use literal, separate delivery/private prefixes; neither may contain the other."
  }
}
variable "hosting" {
  description = "Small hosting configuration. Existing installations pass their exact observed settings privately; defaults are for a new installation."
  type = object({
    versioning_status    = optional(string, "Enabled")
    block_public_access  = optional(bool, true)
    object_ownership     = optional(string, "BucketOwnerEnforced")
    bucket_key_enabled   = optional(bool, false)
    bucket_tags          = optional(map(string), {})
    distribution_tags    = optional(map(string), {})
    oac_name             = optional(string, "commute-podcast-s3")
    oac_description      = optional(string, "Podcast delivery origin")
    distribution_comment = optional(string, "Personal podcast delivery")
    origin_id            = optional(string, "podcast-s3")
    cache_policy_id      = optional(string, "658327ea-f89d-4fab-a63d-7e88639e58f6")
    price_class          = optional(string, "PriceClass_100")
    web_acl_id           = optional(string, "")
    policy_version       = optional(string, "2012-10-17")
    policy_id            = optional(string, "PodcastDelivery")
    policy_sid           = optional(string, "AllowCloudFrontDelivery")
  })
  default = {}
  validation {
    condition     = contains(["Enabled", "Suspended", "Disabled"], var.hosting.versioning_status) && contains(["BucketOwnerEnforced", "BucketOwnerPreferred", "ObjectWriter"], var.hosting.object_ownership) && contains(["PriceClass_100", "PriceClass_200", "PriceClass_All"], var.hosting.price_class)
    error_message = "Use supported S3 versioning/ownership and CloudFront price-class settings."
  }
}
variable "adopt_existing_hosting" {
  type        = bool
  default     = false
  description = "Plan native imports for all eight existing hosting resources. No import happens until apply."
}
variable "existing_distribution_id" {
  type        = string
  default     = null
  nullable    = true
  description = "Existing CloudFront distribution ID; required only for adoption."
  validation {
    condition     = !var.adopt_existing_hosting || can(regex("^[A-Z0-9]+$", var.existing_distribution_id))
    error_message = "Adoption requires the existing distribution ID."
  }
}
variable "existing_oac_id" {
  type        = string
  default     = null
  nullable    = true
  description = "Existing CloudFront Origin Access Control ID; required only for adoption."
  validation {
    condition     = !var.adopt_existing_hosting || can(regex("^[A-Z0-9]+$", var.existing_oac_id))
    error_message = "Adoption requires the existing origin access control ID."
  }
}
