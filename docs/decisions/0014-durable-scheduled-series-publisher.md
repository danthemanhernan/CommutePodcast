# ADR 0014: Publish a durable series catalog without generating speech

- Status: Accepted
- Date: 2026-12-15
- Stage: early distribution slice / v0.9

## Context

A fresh GitHub runner lacks the local MP3s and catalog that the existing feed builder requires.
The user permits losing older feed entries but requires retaining the new series and avoiding
repeat charges for already-generated recordings. The immediate scope is a publisher PR, followed
by isolated acceptance, a reviewed live publish, then daily activation.

## Decision

Stage existing validated audio once into content-addressed S3 media. Save an immutable descriptor
per stable series/episode ID in a separate private S3 prefix, committing the descriptor after media.
Publish due descriptors at 6 a.m. Pacific with GitHub Actions OIDC from main, bound to the existing
`podcast-production` environment and its `AWS_ROLE_ARN` secret. The role's OIDC subject identifies
the environment, while environment branch policy and the workflow guard restrict use to main.
Preserve the environment's reviewer gate until reviewed live acceptance; unattended activation
requires explicitly removing that gate. Derive GUIDs from
stable IDs, retain all due series entries, reject conflicting imports, skip identical RSS, back up
previous feeds and conditionally replace RSS using its ETag. Default the CLI and manual workflow
to read-only checking. Keep scheduled writes gated by an explicit repository variable.

The publisher never calls a speech provider. Newly recorded episodes must be staged before their
release date. Do not add automatic generation or a cache-based resume scheme to this slice.

## Consequences

Daily publication works without the laptop or local cache after staging. Existing paid audio is
reused, and retrying publication cannot create a speech charge. There is a one-time import/setup
step and a durable catalog to protect. Staging uploads future media before its release, but does
not add it to RSS early. An unguessable subscriber directory is link privacy, not per-user access
control. Older local publishing commands must stop writing this feed after migration.

## Revisit when

The series requires automatic first-time generation from reviewed scripts. That needs its own
persisted job/chunk state and a policy for uncertain paid-request outcomes before enabling retries.

### Operational diagnostic refinement

Expose only allowlisted S3 operation names and AWS error codes, with fixed remediation text.
Keep arbitrary SDK messages, storage locations, XML/JSON content and tracebacks out of output.
Role authentication success must not be presented as evidence that S3 permissions passed.
