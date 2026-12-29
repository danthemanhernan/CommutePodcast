# 0025: Select speech adapters through configuration; prepare Polly

Accepted for implementation; paid runtime activation pending.

Keep `SpeechProvider` as the orchestration contract and move client selection into a small explicit
registry. Add one AWS Polly adapter supporting standard/neural plain-text MP3 synthesis. Reject
unsupported prompt instructions and expensive engines; never silently fall back. Share effective
input limits across planning, generation and recording identity. Keep the existing legacy OpenAI
adapter explicit for compatibility, rather than rewriting its API model string.

Polly Neural fits the reviewed character-based episode budget and reuses boto3 plus AWS IAM. It
avoids another provider key, secret storage and streaming conversation transport. Standard is the
lower-price option in the same adapter; voice quality remains an acceptance decision. Other vendors
can be added through the same boundary. No extra deployed service is introduced.

Check whole-plan job/day capacity before new speech as well as reserving each actual request.
Cached recovery remains possible while paused. Prepare the region-scoped synthesis grant behind
an off-by-default Terraform flag; do not enable speech, update live policy/configuration or make a
paid call in this implementation step.

See [adapters and current cost comparison](../speech-adapters.md).
