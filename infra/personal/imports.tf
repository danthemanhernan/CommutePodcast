# These read existing objects during plan. Apply records their identity in state.
locals {
  import_hosting = var.adopt_existing_hosting && can(regex("^[A-Z0-9]+$", var.existing_distribution_id)) && can(regex("^[A-Z0-9]+$", var.existing_oac_id))
}
# An adoption plan is acceptable only when every imported resource is a no-op.
import {
  for_each = local.import_hosting ? { podcast = var.podcast_bucket } : {}
  to       = aws_s3_bucket.podcast
  id       = each.value
}
import {
  for_each = local.import_hosting ? { podcast = var.podcast_bucket } : {}
  to       = aws_s3_bucket_versioning.podcast
  id       = each.value
}
import {
  for_each = local.import_hosting ? { podcast = var.podcast_bucket } : {}
  to       = aws_s3_bucket_server_side_encryption_configuration.podcast
  id       = each.value
}
import {
  for_each = local.import_hosting ? { podcast = var.podcast_bucket } : {}
  to       = aws_s3_bucket_public_access_block.podcast
  id       = each.value
}
import {
  for_each = local.import_hosting ? { podcast = var.podcast_bucket } : {}
  to       = aws_s3_bucket_ownership_controls.podcast
  id       = each.value
}
import {
  for_each = local.import_hosting ? { delivery = var.podcast_bucket } : {}
  to       = aws_s3_bucket_policy.delivery
  id       = each.value
}
import {
  for_each = local.import_hosting ? { podcast = var.existing_oac_id } : {}
  to       = aws_cloudfront_origin_access_control.podcast
  id       = each.value
}
import {
  for_each = local.import_hosting ? { podcast = var.existing_distribution_id } : {}
  to       = aws_cloudfront_distribution.podcast
  id       = each.value
}
