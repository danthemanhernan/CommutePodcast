# Real provider, local policy-document data sources only. Fake credentials and
# skipped credential/account/metadata checks ensure no AWS authentication calls.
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
  image_digest      = null
}
run "read_only_prefix_permissions" {
  command = plan
  assert {
    condition     = jsondecode(data.aws_iam_policy_document.task.json).Statement[0].Action == "s3:ListBucket" && jsondecode(data.aws_iam_policy_document.task.json).Statement[0].Condition.StringLike["s3:prefix"] == "private-state/*"
    error_message = "Bucket listing must be restricted to the installation's private prefix."
  }
  assert {
    condition     = jsondecode(data.aws_iam_policy_document.task.json).Statement[1].Action == "s3:GetObject" && jsondecode(data.aws_iam_policy_document.task.json).Statement[1].Resource == "arn:aws:s3:::example-private-state/private-state/*" && length(jsondecode(data.aws_iam_policy_document.task.json).Statement) == 2
    error_message = "Task must have only list/read access; no publication, deletion or unrelated prefix."
  }
  assert {
    condition     = jsondecode(data.aws_iam_policy_document.task_trust.json).Statement[0].Principal.Service == "ecs-tasks.amazonaws.com" && jsondecode(data.aws_iam_policy_document.task_trust.json).Statement[0].Condition.StringEquals["aws:SourceAccount"] == "123456789012"
    error_message = "Trust must stay restricted to ECS tasks in the expected account."
  }
}
run "selected_state_kms_key" {
  command = plan
  variables {
    state_kms_key_arn = "arn:aws:kms:us-west-2:123456789012:key/00000000-0000-0000-0000-000000000001"
  }
  assert {
    condition     = jsondecode(data.aws_iam_policy_document.task.json).Statement[2].Action == "kms:Decrypt" && jsondecode(data.aws_iam_policy_document.task.json).Statement[2].Condition.StringEquals["kms:ViaService"] == "s3.us-west-2.amazonaws.com"
    error_message = "Optional state decryption must go through S3."
  }
}

run "public_image_needs_no_registry_credentials" {
  command = plan
  assert {
    condition     = length(data.aws_iam_policy_document.execution.statement) == 1 && one(data.aws_iam_policy_document.execution.statement).sid == "WriteOwnLogs"
    error_message = "Public GHCR pulls need neither ECR permissions nor registry-secret permissions."
  }
}

run "private_render_writes_are_conditional_and_scoped" {
  command = plan
  variables {
    enable_render_writes = true
  }
  assert {
    condition = length(data.aws_iam_policy_document.task.statement) == 4 && alltrue([
      for statement in data.aws_iam_policy_document.task.statement :
      statement.sid == "CreatePrivateNarrationArtifacts" ? (
        statement.actions == toset(["s3:PutObject"]) &&
        statement.resources == toset(["arn:aws:s3:::example-private-state/private-state/series/*/narration/*"]) &&
        one(statement.condition).variable == "s3:if-none-match" &&
        one(one(statement.condition).values) == "*" &&
        one(statement.condition).test == "StringEquals"
        ) : statement.sid == "ReserveExistingSpeechLedger" ? (
        statement.actions == toset(["s3:PutObject"]) &&
        statement.resources == toset(["arn:aws:s3:::example-private-state/private-state/controls/speech-ledger.json"]) &&
        one(statement.condition).variable == "s3:if-match" &&
        one(statement.condition).test == "Null" &&
        one(one(statement.condition).values) == "false"
      ) : contains(["ListPrivatePrefix", "ReadPrivatePrefix"], statement.sid)
    ])
    error_message = "Only conditional private artifact/ledger writes may be added; never policy, input, media, feed or delete permissions."
  }
}

run "polly_is_optional_region_scoped_and_needs_no_secret" {
  command = plan
  variables {
    enable_render_writes = true
    enable_polly_speech  = true
  }
  assert {
    condition = length(data.aws_iam_policy_document.task.statement) == 5 && alltrue([
      for statement in data.aws_iam_policy_document.task.statement :
      statement.sid != "SynthesizeWithPolly" || (
        statement.actions == toset(["polly:SynthesizeSpeech"]) &&
        statement.resources == toset(["*"]) &&
        one(statement.condition).test == "StringEquals" &&
        one(statement.condition).variable == "aws:RequestedRegion" &&
        one(one(statement.condition).values) == "us-west-2"
      )
    ])
    error_message = "Polly may only add the single synthesis action restricted to this region."
  }
  assert {
    condition     = length(data.aws_iam_policy_document.execution.statement) == 1
    error_message = "Polly must not require an API key or secret-reading execution grant."
  }
}
run "reject_polly_without_durable_writes" {
  command = plan
  variables {
    enable_polly_speech = true
  }
  expect_failures = [var.enable_polly_speech]
}

run "isolated_publication_cannot_write_production_or_speech_state" {
  command = plan
  variables {
    isolated_publish_id            = "publish-test"
    enable_isolated_publish_writes = true
    delivery_prefix                = "delivery"
  }
  assert {
    condition = length(data.aws_iam_policy_document.task.statement) == 7 && alltrue([
      for s in data.aws_iam_policy_document.task.statement :
      s.sid == "ListIsolatedDelivery" ? (
        s.actions == toset(["s3:ListBucket"]) &&
        one(s.condition).variable == "s3:prefix" &&
        one(one(s.condition).values) == "delivery/acceptance/publish-test/*"
        ) : s.sid == "ReadIsolatedDelivery" ? (
        s.actions == toset(["s3:GetObject"]) &&
        s.resources == toset(["arn:aws:s3:::example-private-state/delivery/acceptance/publish-test/*"])
        ) : s.sid == "CreateIsolatedPublicationArtifacts" ? (
        s.actions == toset(["s3:PutObject"]) &&
        s.resources == toset([
          "arn:aws:s3:::example-private-state/delivery/acceptance/publish-test/media/*",
          "arn:aws:s3:::example-private-state/private-state/acceptance/publish-test/series/*/episodes/*",
          "arn:aws:s3:::example-private-state/private-state/acceptance/publish-test/backups/*",
        ]) && one(s.condition).variable == "s3:if-none-match" &&
        one(one(s.condition).values) == "*"
        ) : contains(["CreateIsolatedFeed", "UpdateIsolatedFeed"], s.sid) ? (
        s.actions == toset(["s3:PutObject"]) &&
        s.resources == toset(["arn:aws:s3:::example-private-state/delivery/acceptance/publish-test/feed.xml"]) &&
        (s.sid == "CreateIsolatedFeed" ? (
          one(s.condition).variable == "s3:if-none-match" && one(one(s.condition).values) == "*"
          ) : (
          one(s.condition).variable == "s3:if-match" && one(s.condition).test == "Null" &&
          one(one(s.condition).values) == "false"
        ))
      ) : contains(["ListPrivatePrefix", "ReadPrivatePrefix"], s.sid)
    ])
    error_message = "Publication grants must be conditional and acceptance-only; no production, speech, ledger, policy or DeleteObject actions."
  }
}
run "reject_publication_without_destination" {
  command = plan
  variables {
    enable_isolated_publish_writes = true
  }
  expect_failures = [var.enable_isolated_publish_writes]
}
run "reject_publication_destination_escape" {
  command = plan
  variables {
    isolated_publish_id = "../production"
  }
  expect_failures = [var.isolated_publish_id]
}

run "reject_combined_publish_and_narration_grants" {
  command = plan
  variables {
    isolated_publish_id            = "publish-test"
    enable_isolated_publish_writes = true
    enable_render_writes           = true
    enable_polly_speech            = true
  }
  expect_failures = [var.enable_isolated_publish_writes]
}
