# 0021 — Connect approved private inputs through existing S3

Status: accepted implementation direction; AWS acceptance pending.

Keep editorial Git separate from worker execution. The trusted operator submits a bounded immutable JSON job with profile/config/source-note content and a reference to the existing exact original/receipt. Bind content and engine commits, image digest and input hashes to the job ID. Require committed approved inputs; examples cannot be submitted.

Reuse current S3 state prefix and intake receipts. No worker PutObject grant, GitHub token, queue, database, remote API or additional hosted service is needed. Keep the existing task role read-only and use CLI command overrides on the existing task definition for planning. Inject the verified engine/image identity in the task definition and compare it with the job. Keep errors and results sanitized.

Use existing configuration, original parsing, pronunciation and chunking code. Do not call a speech provider, alter staged recordings or change publisher authority. Stable input identity and conditional writes support repeatable submission; do not claim permanent exactly-once execution or paid recovery controls from this slice.

See [the walkthrough](../approved-input-worker.md). The AWS acceptance original must be real previously approved material, per the owner's instruction, rather than the starter fixture.
