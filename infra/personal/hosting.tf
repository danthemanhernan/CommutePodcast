# One bucket, one distribution, no per-episode Terraform resources.
# Keep recordings and live delivery protected during worker deployment/teardown.
resource "aws_s3_bucket" "podcast" {
  bucket        = var.podcast_bucket
  force_destroy = false
  tags          = var.hosting.bucket_tags
  lifecycle {
    prevent_destroy = true
  }
}
resource "aws_s3_bucket_versioning" "podcast" {
  bucket = aws_s3_bucket.podcast.id
  versioning_configuration {
    status = var.hosting.versioning_status
  }
  lifecycle {
    prevent_destroy = true
  }
}
resource "aws_s3_bucket_server_side_encryption_configuration" "podcast" {
  bucket = aws_s3_bucket.podcast.id
  rule {
    bucket_key_enabled = var.hosting.bucket_key_enabled
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
  lifecycle {
    prevent_destroy = true
  }
}
resource "aws_s3_bucket_public_access_block" "podcast" {
  bucket                  = aws_s3_bucket.podcast.id
  block_public_acls       = var.hosting.block_public_access
  ignore_public_acls      = var.hosting.block_public_access
  block_public_policy     = var.hosting.block_public_access
  restrict_public_buckets = var.hosting.block_public_access
  lifecycle {
    prevent_destroy = true
  }
}
resource "aws_s3_bucket_ownership_controls" "podcast" {
  bucket = aws_s3_bucket.podcast.id
  rule {
    object_ownership = var.hosting.object_ownership
  }
  lifecycle {
    prevent_destroy = true
  }
}
resource "aws_cloudfront_origin_access_control" "podcast" {
  name                              = var.hosting.oac_name
  description                       = var.hosting.oac_description
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
  lifecycle {
    prevent_destroy = true
  }
}
resource "aws_cloudfront_distribution" "podcast" {
  enabled             = true
  comment             = var.hosting.distribution_comment
  price_class         = var.hosting.price_class
  http_version        = "http2"
  web_acl_id          = var.hosting.web_acl_id
  is_ipv6_enabled     = true
  wait_for_deployment = true
  tags                = var.hosting.distribution_tags

  origin {
    domain_name              = aws_s3_bucket.podcast.bucket_regional_domain_name
    origin_id                = var.hosting.origin_id
    origin_path              = ""
    origin_access_control_id = aws_cloudfront_origin_access_control.podcast.id
    connection_attempts      = 3
    connection_timeout       = 10
  }
  default_cache_behavior {
    target_origin_id       = var.hosting.origin_id
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD"]
    cached_methods         = ["GET", "HEAD"]
    compress               = true
    cache_policy_id        = var.hosting.cache_policy_id
  }
  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }
  viewer_certificate {
    cloudfront_default_certificate = true
    minimum_protocol_version       = "TLSv1"
  }
  lifecycle {
    prevent_destroy = true
  }
}
locals {
  delivery_policy = jsonencode({
    Version = var.hosting.policy_version
    Id      = var.hosting.policy_id
    Statement = [{
      Sid       = var.hosting.policy_sid
      Effect    = "Allow"
      Principal = { Service = "cloudfront.amazonaws.com" }
      Action    = "s3:GetObject"
      Resource  = "${aws_s3_bucket.podcast.arn}/${var.delivery_prefix}/*"
      Condition = { ArnLike = { "AWS:SourceArn" = aws_cloudfront_distribution.podcast.arn } }
    }]
  })
}
resource "aws_s3_bucket_policy" "delivery" {
  bucket = aws_s3_bucket.podcast.id
  policy = local.delivery_policy
  lifecycle {
    prevent_destroy = true
  }
}
