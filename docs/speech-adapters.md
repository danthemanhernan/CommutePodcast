# Configurable speech adapters

The renderer uses the same `SpeechProvider.synthesize(text, destination, voice)` contract for each
backend. A small explicit registry selects the adapter from `voice.provider`; the CLI, approved-job
loader and durable checkpoint wrapper do not construct a vendor client themselves. Adding a provider
means adding its adapter and registry entry, not another service, container or orchestration path.

## Recommended replacement for fixed scripts

Use [the Polly example configuration](../examples/podcast.polly.toml): provider `polly`, model/engine
`neural`, voice `Matthew`, format `mp3`, instructions empty. `standard` is also supported for a lower
price. Neural / Matthew passed owner listening approval on the short sample and full episode. Polly does not support OpenAI-style free-form voice instructions; the adapter
rejects them rather than silently ignoring them. Pronunciation replacements remain shared pipeline
behavior. No automatic vendor/engine fallback is performed.

The original `openai` Speech API adapter remains for explicit legacy configurations/checkpoint
compatibility. It is not a long-term recommendation: the listed models retire January 6, 2027.
Do not replace only its model string with a Realtime model. A Realtime implementation would need a
different transport and is not part of the selected Polly migration.

Both providers write the same expected audio file and use the same S3 reservations, claims and
recovery path. Planning and generation share adapter-aware chunk limits. Polly caps text at 3,000
characters and uses plain text only. Oversized indivisible words fail before dispatch. Recording
profiles lock the effective chunk limits. Legacy OpenAI profiles keep their existing effective limits.
The AWS client is lazy; preflight/selection creates no credential request or speech call. The SDK
makes one total attempt, with 5-second connect and 45-second read timeouts. Streams close on failure.

## Price comparison for this project's scale

Published rates checked December 29, 2026; usage prices exclude free credits, taxes, subscriptions,
AWS compute/hosting and negotiated enterprise discounts. These are practical options reviewed,
not an exhaustive ranking of every commercial or self-hosted model.

| Option | Usage rate | Example at 15,000 characters | Installation tradeoff |
|---|---|---:|---|
| [Polly Standard](https://aws.amazon.com/polly/pricing/) | $4 / million characters | $0.06 | Lowest reviewed unit-price tier; existing AWS identity |
| [Google WaveNet](https://cloud.google.com/text-to-speech/pricing) | $4 / million characters | $0.06 | Same unit price; another cloud account/authentication path |
| [Deepgram Aura-1](https://deepgram.com/product/text-to-speech) | $15 / million characters | $0.225 | Another provider key/account |
| [Inworld TTS-2 Flash](https://inworld.ai/pricing) | $15 / million characters on demand | $0.225 | Another provider key/account; subscription discounts not assumed |
| [Polly Neural](https://aws.amazon.com/polly/pricing/) | $16 / million characters | $0.24 | Recommended balance to audition, existing SDK/IAM, no separate API key |
| [ElevenLabs Flash/Turbo](https://elevenlabs.io/pricing/api) | $40 / million characters | $0.60 | Another provider key/account |

OpenAI Realtime Mini is token-based rather than directly character-priced. Its listed output-audio
rate and audio accounting imply about $0.024 per minute, or $0.48 for 20 minutes before text and
runtime charges; 22 minutes is about $0.528 for output audio alone. It also requires a WebSocket
workflow and checking reading fidelity. Sources: [model rates](https://developers.openai.com/api/docs/models/gpt-realtime-2.1-mini),
[audio accounting](https://developers.openai.com/api/docs/guides/voice-latency-cost).

Polly Standard and Google WaveNet tie for the lowest reviewed unit price. Polly Neural is the
selected provider because it fits the episode target while reusing the AWS stack. Changing
from Neural to Standard later needs a reviewed configuration/policy change, not another adapter.

## Budget and permissions remain separate approvals

At the reviewed Neural rate, a 3,000-character request costs at most $0.048 for synthesis. A $0.05
reservation per request is conservative for that rate. A proposed nine-request episode allowance
of $0.45 accommodates up to 27,000 input characters and leaves some room below a $0.50 synthesis
target. Actual current script/chunk counts must be checked; a full plan that cannot fit the approved
allowance is rejected before new speech. Concurrent usage can still change daily availability after
that advisory check, so each request reserves and confirms separately. Do not truncate text to fit
a budget, automatically raise limits, refund uncertain claims, or equate allocations with an
account-wide invoice guarantee. Refresh pricing before approval. Runtime/hosting costs are separate.

Terraform prepares `enable_polly_speech = false`. After explicit later approval it may add only
`polly:SynthesizeSpeech` to the application task role, constrained to the installation's region,
alongside the separately reviewed private render writes. Built-in voice synthesis uses `Resource: *`;
it does not grant other Polly operations. This is paid-service access even though IAM classifies
the operation as Read. IAM does not constrain the engine: reviewed config, policy binding and adapter
validation do that. No Secrets Manager key/injection or execution-role secret grant is needed.

The migration was separately approved and deployed. One short sample and one six-request full
episode completed with Polly Neural / Matthew. The full episode reserved $0.30 of its $0.45
allowance; estimated synthesis was $0.229568. Actual invoice cost is unverified. Temporary synthesis
and render-write grants were removed afterward and the policy was paused. Publication reused
saved audio and did not re-enable these grants. See [current status](current-status.md).

## What to understand

Explain which code is the stable contract, which module owns provider-specific options/limits, why
AWS permissions can enable paid behavior without an API key, and why the app's budget is distinct
from account billing. Sample and full-episode acceptance passed. Isolated-feed device acceptance and AWS publish-only integration have passed; the current gate
is reviewed production writer cutover, with scheduling deferred.

## Verified deployed release

The narration-acceptance release `worker-v0.1.0-rc.3` packages source `95ae6b3f22d2ed9f5d1711b88746b237155750c2`.
[The hosted publication](https://github.com/danthemanhernan/CommutePodcast/actions/runs/52427565173)
passed source checks (162 passed, one paid integration skipped) and offline ARM64 container checks.
Terraform validate and 17 offline tests passed. An anonymous download of the exact digest passed
the same local offline container smoke check. The release is deployed. Subsequent explicitly approved acceptance made the paid calls described
above; runtime spending and writes are disabled again. Historical pre-activation evidence does not
describe current acceptance status.

A later publishing-only image retains this adapter unchanged. See [current status](current-status.md)
for the deployed digest; all speech permissions remain disabled.
