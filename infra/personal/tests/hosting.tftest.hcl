# Use the real provider's local IAM renderer; no AWS calls/authentication.
provider "aws" {
  region                      = "us-west-2"
  access_key                  = "offline-test"
  secret_key                  = "offline-test"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
  endpoints {
    s3         = "http://127.0.0.1:9"
    cloudfront = "http://127.0.0.1:9"
  }
}
variables {
  region            = "us-west-2"
  account_id        = "123456789012"
  availability_zone = "us-west-2a"
  podcast_bucket    = "example-private-state"
  state_read_prefix = "private-state"
  delivery_prefix   = "delivery"
  image_digest      = null
}
override_resource {
  target          = aws_s3_bucket.podcast
  override_during = plan
  values = {
    id                          = "example-private-state"
    arn                         = "arn:aws:s3:::example-private-state"
    bucket_regional_domain_name = "example-private-state.s3.us-west-2.amazonaws.com"
  }
}
override_resource {
  target          = aws_cloudfront_distribution.podcast
  override_during = plan
  values = {
    arn         = "arn:aws:cloudfront::123456789012:distribution/EXAMPLE123"
    domain_name = "example.cloudfront.net"
  }
}
run "private_by_default_delivery_scoped" {
  command = plan
  assert {
    condition     = aws_s3_bucket_public_access_block.podcast.block_public_acls && aws_s3_bucket_public_access_block.podcast.ignore_public_acls && aws_s3_bucket_public_access_block.podcast.block_public_policy && aws_s3_bucket_public_access_block.podcast.restrict_public_buckets
    error_message = "New installations must block anonymous S3 access."
  }
  assert {
    condition     = !aws_s3_bucket.podcast.force_destroy && aws_s3_bucket_versioning.podcast.versioning_configuration[0].status == "Enabled"
    error_message = "Do not empty recordings during destruction; retain versioned state by default."
  }
  assert {
    condition     = jsondecode(aws_s3_bucket_policy.delivery.policy).Statement[0].Resource == "arn:aws:s3:::example-private-state/delivery/*" && jsondecode(aws_s3_bucket_policy.delivery.policy).Statement[0].Action == "s3:GetObject"
    error_message = "CloudFront may read only the delivery prefix, never private state."
  }
  assert {
    condition     = jsondecode(aws_s3_bucket_policy.delivery.policy).Statement[0].Principal.Service == "cloudfront.amazonaws.com" && jsondecode(aws_s3_bucket_policy.delivery.policy).Statement[0].Condition.ArnLike["AWS:SourceArn"] == "arn:aws:cloudfront::123456789012:distribution/EXAMPLE123"
    error_message = "The delivery grant must be bound to this distribution."
  }
  assert {
    condition     = length(jsondecode(aws_s3_bucket_policy.delivery.policy).Statement) == 1 && aws_cloudfront_origin_access_control.podcast.signing_behavior == "always"
    error_message = "Use one signed CloudFront origin grant, without a public bucket grant."
  }
}
run "preserve_observed_adoption_settings" {
  command = plan
  variables {
    hosting = {
      block_public_access = false
      versioning_status   = "Disabled"
      price_class         = "PriceClass_All"
      bucket_tags         = { Existing = "keep" }
      policy_version      = "2008-10-17"
    }
  }
  assert {
    condition     = !aws_s3_bucket_public_access_block.podcast.block_public_acls && aws_s3_bucket_versioning.podcast.versioning_configuration[0].status == "Disabled" && aws_cloudfront_distribution.podcast.price_class == "PriceClass_All" && aws_s3_bucket.podcast.tags == tomap({ Existing = "keep" }) && jsondecode(aws_s3_bucket_policy.delivery.policy).Version == "2008-10-17"
    error_message = "Explicit observed settings/tags must not be silently changed by new-install defaults."
  }
}
run "reject_delivery_that_contains_private_state" {
  command = plan
  variables {
    delivery_prefix = "private-state"
  }
  expect_failures = [var.delivery_prefix]
}
run "reject_private_state_nested_in_delivery" {
  command = plan
  variables {
    delivery_prefix   = "podcasts"
    state_read_prefix = "podcasts/private"
  }
  expect_failures = [var.delivery_prefix]
}
run "reject_delivery_nested_in_private_state" {
  command = plan
  variables {
    delivery_prefix = "private-state/feed"
  }
  expect_failures = [var.delivery_prefix]
}
run "adoption_requires_existing_ids" {
  command = plan
  variables {
    adopt_existing_hosting = true
  }
  expect_failures = [var.existing_distribution_id, var.existing_oac_id]
}
