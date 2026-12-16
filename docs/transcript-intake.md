# Engineering Commute transcript intake and rendering

Leave the 6:30 a.m. ChatGPT producer and its 120-day curriculum unchanged. The original
Markdown materializes from private Library files; a summary or sandbox link is not an input.
Day 001–005 were verified as original bytes, archived privately with dates, stable episode
IDs and SHA-256 values. Do not put subsequent source files or URLs to the private feed in Git.

## Deliver a transcript to the existing private catalog

An intake identity with read/write access limited to `series/new-series/{sources,inbox}/*`
under the private state prefix can run:

```sh
uv run commute-podcast intake-script /path/to/2026-12-11-day-001-agent-anatomy.md
```

The object name stores the original bytes by SHA-256; a separate immutable receipt binds the
date, numbered ID, title and hash. Replaying the identical file makes no changes. Editing a
script under the same ID is rejected; recover the original before proceeding. Hosted GitHub
runners cannot read the user's ChatGPT Library directly. The intake command is the handoff
point for a trusted Library-to-S3 export; until that worker has a scoped AWS identity and
passes a real upload check, the handoff can be run from an authenticated machine. Do not put
Library tokens or AWS credentials in chat, workflow dispatch inputs, or workflow output.

## Render and publish

1. Keep the environment review gate. Apply the [render add-on](iam-series-render-addon.json)
   to the existing role only when ready for a paid test. Do not grant the runner write access
   to the intake source or inbox. Use a separate test state and feed for the first real
   render and publish exercise. Keep `PODCAST_DAILY_ENABLED` and `PODCAST_RENDER_ENABLED` off.
2. If the exact episode already has a finished paid recording, use the existing
   `stage-series` command to register it before rendering; a staged episode skips TTS.
3. Under **Publish morning podcast**, choose mode **render** and enter `day-001`. This mode
   stages the result but does not update RSS. Only the Narration section is passed to the
   existing speech provider with the repository voice settings. A private claim is written
   before each paid request, and a validated chunk is saved immediately after it succeeds.
   Completed chunks and the finished MP3 are read from private S3 across clean runs.
4. A claim without a saved chunk blocks automatic retry: the provider may have billed even
   if the result never reached S3. Recover the original response if possible or explicitly
   reconcile and clear only that claim as an operator before authorizing another attempt.
   This is intentionally fail-closed, not an exactly-once guarantee from the speech API.
5. Verify the staged recording plays and the old RSS survives one reviewed publish. Verify
   exactly one Day 001 and stable GUIDs on the second publish. The existing publisher still
   uploads the RSS last, takes a private backup, and uses a conditional write. Legacy items
   and channel metadata now survive migration; an episode already present under a different
   GUID with the same enclosure or exact title stops the update for review.
6. For unattended operation after the real tests, set repository variables
   `PODCAST_DAILY_ENABLED=true` and `PODCAST_RENDER_ENABLED=true` and review the environment gate.
   The 7:15 a.m. Pacific run processes at most one oldest due unstaged script, then publishes
   due recordings. It neither invents missing scripts nor skips ahead by renumbering.
   Dispatch **publish** alone to retry RSS without narration.

Run summaries report episode ID, decoded duration, completed audio/chunk reuse, successful speech
request count and RSS update status, not subscriber URLs or API credentials. A green run with
zero staged recordings does not prove playback or publication.

## Narrator migration before January 6, 2027

OpenAI is [retiring the configured `gpt-4o-mini-tts` speech model on January 6, 2027](https://developers.openai.com/api/docs/guides/text-to-speech).
The recommended `gpt-realtime-2.1-mini` uses the Realtime API. Do not switch just the
model string or enable unattended rendering before testing a separate adapter. The existing
Audio-only service-account permission does not grant Realtime access; test with a separate,
restricted credential and never put a key in workflow inputs or logs.

1. Verify exact-script intake and review the episode's existing private render state.
2. A finished, unstaged MP3 can be validated and staged from its matching original profile
   without calling either speech provider. Keep that profile and its pronunciation settings.
   For a partial recording or an unresolved claim, stop for operator review. Do not delete
   claims, mix voices, overwrite profiles, or automatically regenerate an existing episode.
3. Mock the new adapter first: require a completed response, verify the audio format, and
   retain an ambiguous request's claim without retrying. Then get approval for a short paid
   synthetic voice and script-fidelity test. A playable MP3 alone is not proof that the
   narration exactly follows the script. Only after that test should a full paid episode be
   considered. No changes to the transcript producer or curriculum are needed.
