# Step 4: control spending and recover safely

> Current state: [installation status](current-status.md). Offline control evidence and design below is historical.
> The rc.3 Polly sample/full run and isolated saved-audio publication have since passed; spending is paused again.


Status: source and container checks passed locally and in GitHub Actions. The deployed AWS worker
remains read-only; narration, writable S3 grants, provider credentials, scheduling and publication
have not been enabled.

## Follow one request

1. Read the approved source and recording configuration. Their identity fixes the job identity.
2. Reuse a valid saved audio chunk when one exists. Reusing audio does not need a new allowance.
3. If an earlier request has a claim but no usable audio, stop for reconciliation. A timeout does
   not prove that the provider did no work or charged nothing.
4. Read the operator's speech policy and durable ledger from private S3. Missing, paused,
   expired, malformed or unreadable controls stop new speech requests.
5. Reserve one request, its input characters (including instructions), and its allocation before
   calling the provider. Conditional S3 writes prevent two workers from spending the same balance.
6. Save a durable request claim. Recheck the controls and admission deadline immediately before
   dispatch. The SDK makes no automatic retries.
7. Validate and save the returned audio. A later attempt can reuse it without calling speech again.

This uses two small S3 objects, rather than a new database, queue or billing service:
`controls/speech-policy.json` and `controls/speech-ledger.json`, relative to the private state prefix.
The ledger has an 8 MB bound and stops new requests if exceeded; it never silently discards history.

## What the limits mean

The policy limits requests, input characters and authorization allocations per job and per UTC
reservation day. Job totals survive midnight. Reservations survive restarts, failures and uncertain
outcomes, and are never automatically refunded. A reused reservation cannot authorize a request on
a later UTC day. Recording settings and job caps cannot be changed underneath an existing job.

Allocation values use integer millionths of a dollar. They are a conservative authorization
budget, **not a guaranteed provider invoice ceiling**. Actual billing depends on the model and its
pricing. Request and input-character limits are enforced directly. Review current pricing and choose
an allocation before activation; the repository does not invent a price or approve a budget.

The example [disabled policy](../examples/controls/speech-policy.disabled.json) deliberately
authorizes nothing. An operator must initialize the ledger exactly once with
`{"schema_version":1,"reservations":{}}` before enabling speech. A missing ledger is an error,
not permission to start counting from zero. Never delete/reset the ledger to recover a failed job.

Setting `enabled` to `false` pauses new requests. It cannot cancel a request already in flight.
Cached audio and publication-only recovery can proceed without new narration while paused.
Uncertain claims require manual provider/checkpoint reconciliation; never blindly delete a claim.

## Bound the runtime

The container entrypoint uses GNU `timeout`: 600 seconds, then TERM, then KILL after a further
10 seconds. Admission also has a per-attempt monotonic deadline, at most 600 seconds. Each provider
HTTP operation uses a 45-second timeout and zero SDK retries. An HTTP timeout is not a whole-job
deadline and does not guarantee that provider-side processing stopped. Claims and reservations stay.

## Permissions and activation boundary

The worker will need reads of the policy and scoped writes to the ledger, claims and audio before
paid operation. It must **not** receive permission to change its own policy. Those grants remain disabled in the live installation. The deployed task still has read-only S3 access and no speech secret. Optional conditional private render writes are prepared in Terraform and remain disabled.

The durable intake renderer now uses these controls. The AWS CLI allowlist also admits guarded `render-job`, which defaults to read-only preflight and saves audio privately only after explicit paid opt-in and admission. See [the cloud walkthrough](guarded-cloud-render.md). Legacy local generation commands do not use this ledger and must not be used for unattended
operation. These controls do not cap every API key or every manual command in an account.

## Recovery evidence and next steps

Offline tests cover caps, pause/expiry, concurrent reservations, slow storage, midnight, lost
responses, invalid audio, saved-checkpoint recovery and publication failure. They use fake speech
and synthetic test tones, never paid narration. Normal tests disable dotenv loading, remove speech
credentials and block network connections. Paid integration tests require an explicit
`--run-paid` option as well as their existing environment opt-in.

The guarded cloud render command and optional private write scope are prepared. Next review one short real sample, the smallest secret/write activation changes, and an explicit
budget before enabling any paid call. Full end-to-end paid acceptance remains pending.

After this step you should be able to explain why a reservation precedes a provider call, why a
timeout cannot safely trigger a retry, and why a pause does not invalidate already saved audio.

## Registry versus runtime

GitHub Releases distributes files. Public GHCR provides the deployed reusable worker image;
ECS schedules a task and Fargate supplies compute. Private inputs remain in S3 at runtime. See
[public image publication](public-worker-image.md). The public GHCR release passed anonymous download and read-only AWS acceptance.
