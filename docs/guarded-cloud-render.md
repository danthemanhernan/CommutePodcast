# Step 4: guarded cloud rendering, with spending paused

The AWS worker now has one approved-input rendering command. Its default operation is a read-only
preflight. Private rendering is implemented and tested with fake speech; paid acceptance remains
a separate gate. No database, queue, new service or additional bucket is needed.

## Walk through one job

1. **Select approved input.** The operator prepares the existing versioned job from committed
   private files. Source hash, content commit, engine commit, profile/config hashes and image digest
   must match. The worker verifies the exact original again at the rendering boundary.
2. **Preflight without spending.** Run `render-job --job-key jobs/<job-id>.json`, using the same
   ECS task override mechanism as `plan-job`. No paid flag means no provider construction, no
   reservations and no writes. The result is `ready` or `blocked`. CLI exit 2 means an expected
   control denial; exit 1 means another validation/storage failure. Output excludes input text,
   profile bodies, private object names and SDK details.
3. **Keep owner approval separate.** The private policy must be enabled, unexpired, and specify
   positive request/character/allocation bounds for the chosen provider/model. The initial policy
   is disabled, expired and all-zero. The worker can read this policy but cannot modify it.
4. **Render only after later approval.** A future explicit `--allow-paid-tts` request also needs
   the reviewed write grant, provider credential and active spending policy. Each new chunk must
   reserve allowance and create a durable claim before dispatch. Timeouts and uncertain results
   retain those records. A later attempt reuses saved audio or stops for reconciliation.
5. **Save privately.** This cloud command saves its profile, chunk claims/audio, finished MP3 and
   transcript under `series/<series>/narration/<episode>/` in the private state prefix. It does not
   call `stage_series`, upload public media, write RSS, or schedule anything. Moving completed audio
   into the existing publication path belongs to the next acceptance step.

Preflight is advisory, not a reserved promise: another worker can consume the allowance afterward.
Every actual new request still performs conditional reservation and final confirmation. A preflight
may be blocked while a paid-opt-in recovery can reuse already saved audio without new speech.

## Prepare the smallest write grant

Terraform's `enable_render_writes` defaults to **false**. When separately enabled it adds only:

| Destination inside the private state prefix | Allowed action | Required condition |
|---|---|---|
| `series/*/narration/*` | `s3:PutObject` | `If-None-Match: *`, so an artifact cannot be replaced |
| `controls/speech-ledger.json` | `s3:PutObject` | `If-Match` must exist, so the worker cannot recreate a deleted ledger |

Existing prefix-scoped list/read permissions remain. There is no write grant for the policy, jobs,
original scripts, receipts, staged episode descriptors, delivery media or feed, and no delete grant.
If an installation already selects SSE-KMS, the same selected key gains `GenerateDataKey` for
private writes through S3; the current SSE-S3 installation needs no additional key/service.
These conditions are enforced by IAM as well as by the application.

Prepare/review a plan with `enable_render_writes = true` to inspect the future grant. Keep the live
installation's value false until paid acceptance is explicitly approved. Supplying a policy alone
does not grant access, and supplying IAM permission alone does not authorize spending.

## Initialize controls once

The operator setup helper is `scripts/initialize_speech_controls.py --first-install`, using
`PODCAST_CHECK_BUCKET` and `PODCAST_CHECK_PREFIX` from the private installation. It uses the
versioned [disabled policy](../examples/controls/speech-policy.disabled.json). Run it with the
engine environment and operator AWS session, never in public CI and never as a repair command.

It conditionally creates the empty ledger first, then the disabled policy. If both objects already
exist unchanged, it validates and preserves the ledger. A partial initialization, missing ledger,
changed policy or conflicting write stops for review. It never overwrites a policy or resets a
ledger. Do not use first-install setup to erase historical spending; reconcile damaged controls.
Keep the policy editor outside the worker's permissions.

The initial budget is **zero**. Before a later paid sample, review current provider pricing and
choose the provider/model, approval expiry, per-request character cap, per-request allocation and
job/day limits. Allocation units are millionths of a dollar: 1,000,000 means $1. These are conservative
authorization allocations, not a guaranteed provider invoice cap. Request/input-character caps
are enforced directly. Daily accounting uses UTC reservation dates; job totals never reset at midnight.

## Acceptance without paid speech

Offline tests prove default preflight is read-only even with an enabled test policy; disabled,
missing and expired controls cannot construct speech; changed originals are rejected; synthetic
private rendering writes no publication objects; fresh attempts never repeat uncertain requests;
and completed audio is reused while paused. Ordinary tests block network access.

Cloud acceptance uses a real approved job, the disabled policy and **no paid flag or provider key**.
Require `blocked` with a pause reason, task exit 2, unchanged policy/ledger and no new artifacts or
reservations. Keep writes disabled and confirm the task stopped. An expected policy denial is the
successful outcome of this test, not a failed narration attempt.

After this step, explain the four independent gates: approved input, explicit paid request,
owner-controlled allowance, and runtime permissions/credential. Next comes a separately budgeted
short paid sample; scheduling and publisher cutover remain later work.
