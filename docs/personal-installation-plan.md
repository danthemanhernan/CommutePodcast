# Personal self-hosted installation — linear completion plan

This is a personal-use installation that others can reproduce. Assume one owner, one authoritative publisher and a few jobs per day. Reuse the existing Python engine and S3/CloudFront delivery. Keep additional speech providers, queues, databases, remote APIs, always-running services and multi-tenant operation deferred until a measured requirement justifies them.

Current evidence: [current status](current-status.md). Steps 1–4 passed; Step 5 has a successful
operator-run and AWS isolated publication using the saved full episode. Device checking passed;
single-writer production cutover remains. Paid synthesis is paused.

## Working rule

Finish the current step and record its evidence before starting the next. A later idea goes into the deferred list; it does not become a parallel project. The agent performs implementation and verification, explains major decisions and asks for real choices, account actions and explicit spending/deployment authorization when those become necessary.

## 0. Accept the delivery baseline — completed for the current installation

Existing-audio delivery has passed isolated retention, stable identity, duplicate-safe retries, transcript delivery, byte ranges and content verification. The owner confirmed the requested device checks worked in Apple Podcasts. Keep that baseline working during the worker migration. A successful feed does not establish paid generation or unattended operation.

## 1. Package and verify the local worker — completed; container PR merged

Build a non-root Python 3.12/ffmpeg image from the existing engine and locked application dependencies. Keep source input, installed configuration, credentials, runtime artifacts and private URLs outside the image. The public pilot is an intentional compatibility fixture, not personal content. Keep the same CLI and provider protocol.

**Gate:** an offline container with a read-only root filesystem passes help, planning, dry-run generation, external config/script mounts, the existing paid-render opt-in guard, synthetic audio assembly/normalization/validation and staging dry run. Run the normal engine checks and add container smoke coverage to CI. Record the tested architecture. No cloud job or paid API call is needed.

See [the worker-container walkthrough](worker-container.md).

## 2. Review and provision one minimal AWS worker — completed

See [the Terraform walkthrough](terraform-worker.md) for the prepared configuration, plan, cost review and learning exercise.

Inventory the current hosting and AWS/network configuration read-only. Use a public GHCR image and define a standalone ECS/Fargate task, separate execution/task roles, private logs and runtime secret injection with Terraform. Adopt the existing S3/CloudFront stack with native imports and an exact no-change hosting plan; use the same definitions to create hosting for a fresh installation. Preserve working URLs, media, access boundaries and the current publisher. Estimate compute, image storage, logs and network costs. Review the exact Terraform plan before applying it; do not add a NAT gateway or always-running compute by habit.

**Gate:** reviewed resource/permission/cost plan followed by one manually launched isolated job using existing audio or read-only storage checks. Record exit status and logs, and verify the worker stops. No production writer cutover yet. GitHub Actions builds/tests software; AWS runs production jobs, with an explicit deployment approval procedure independent of GitHub private-environment entitlements.

## 3. Connect approved private inputs and versioned job identity — completed

Adopt the reviewed private content formats. Bind each job to its profile/config revision, source commit, original-script digest and engine/image version. Preserve original intake receipts and stable episode IDs. Collect an agreed target duration without implementing a separate database. Map configuration into the existing engine rather than duplicating orchestration.

**Gate:** one approved private script reaches the AWS worker and resolves to the same job/input identity when submitted again. Credentials stay in runtime secret storage and private content stays out of public logs/artifacts. A dry run remains available. The existing speech interface is retained; general provider-selection wiring is a bounded integration task, not a requirement to implement a second vendor.

## 4. Prove bounded narration and recovery — completed for manual acceptance

Implement and verify job-level and daily paid-request limits, finite execution, pause behavior and safe ambiguous-request handling with deterministic fixtures first. Distinguish estimated prices from enforced limits. Prepare a short paid sample and obtain its explicit budget approval only after offline controls pass. Test a clean-worker restart, reuse of completed chunks, and a publication failure that does not regenerate audio.

**Gate:** the approved bounded sample and interruption/retry scenarios demonstrate durable recovery and spending controls. Do not interpret stored progress as an exactly-once guarantee across independent systems. Claims without saved results require reconciliation, as the existing renderer already enforces.

## 5. Complete end-to-end publication and writer cutover — local/device/AWS isolated acceptance passed; cutover pending

Run the tested path from approved original through the AWS worker to an isolated playable feed. Prove retention and retry behavior again from clean tasks. Prepare the live writer change, retain the current publishing path until replacement acceptance, and perform an explicit cutover to one authoritative publisher.

**Gate:** an approved episode appears in the subscribed production feed, with stable IDs, transcript access and validated audio. Old and new publishers cannot race as independent authorities. A publish-only retry uses the completed recording.

## 6. Enable scheduling and operations

Confirm the owner's actual timezone and ready-by time; do not inherit the old Pacific release policy. Reconcile scheduling and engine release timestamps. Add EventBridge Scheduler when manual tasks work, plus a deadline/failure notification, finite log retention, pause/resume and recovery/rollback instructions. Keep approval to spend on a job separate from approval to deploy software.

**Gate:** a bounded pilot completes without the laptop, failures are visible, the schedule and pause switch work, and the owner understands the recovery action. A successful scheduler submission alone is insufficient evidence of a completed episode.

## 7. Connect agent/editorial workflow through adapters

Verify the owner's installed agent transport first. Provide plan/submit/status/list/retry over the same job contract. Keep the agent/transport adapter separate from orchestration and speech adapters. Keep the existing editorial producer/curriculum unchanged unless the owner explicitly replaces it. Source-backed drafting can produce private reviewed files; begin with human approval before narration.

**Gate:** a topic/profile leads to a reviewed, traceable script, the agent submits work and can disconnect, and later retrieves the same job's outcome. A missing source or invalid draft fails before speech spending. No dedicated .dot-only service or second speech provider is needed for this gate.

## 8. Prove the installation another person will use

From a clean clone/template, configure a fictional profile, deploy the reviewed module, run the bounded end-to-end pilot, subscribe on a device, and perform an upgrade/recovery exercise. Supply a concise installation guide, actual measured cost example, pause instructions, private-access rotation and teardown that preserves recordings by default.

**Gate:** the documented installation succeeds without editing Python source or borrowing the original owner's secrets/resources. The owner can explain each component and reproduce deployment, a job, retry, pause and recovery.

## Deferred unless evidence changes the scope

SQS, DynamoDB, an always-running worker, load balancers, a custom public API, remote MCP, additional speech vendors, multi-user billing and hosted SaaS operation. Public source/template distribution does not imply shared production execution.
