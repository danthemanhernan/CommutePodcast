# 0024: Default cloud rendering to read-only preflight

Accepted. Add `render-job` alongside `plan-job`, sharing verified committed-input loading. Default
to read-only readiness checks. Require explicit paid opt-in plus durable speech controls for new
speech. Recheck the approved original at dispatch's rendering boundary.

Reuse the existing renderer's checkpoints with a private-output mode. Save finished audio and a
transcript privately; leave public staging and RSS to a later acceptance step. Prepare optional
conditional writes to narration artifacts and the existing ledger only. Keep the live flag false,
policy disabled and provider key absent for paused cloud acceptance.

This avoids granting feed/media/policy/input writes to a narration worker and adds no services.
Preflight is advisory; admission at each actual request remains authoritative. Uncertain claims
still require reconciliation rather than automatic retries. Operator-only first initialization
must preserve existing controls and cannot serve as a missing-ledger reset.

See [the walkthrough](../guarded-cloud-render.md).
