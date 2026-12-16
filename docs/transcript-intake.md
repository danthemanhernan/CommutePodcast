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
3. Under **Publish morning podcast**, run **check** with episode `day-001` to verify the private
   receipt and exact Markdown from a read-only AWS session. Compare its SHA-256 to the archived
   attachment. After authorizing the paid test, choose **render** with the same episode ID. This mode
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
   due recordings. If a later lesson arrives before the next unstaged numbered lesson, the scheduler
   stops at the gap and reports the missing ID rather than spending on the later recording.
   Dispatch **publish** alone to retry RSS without narration.

Run summaries report episode ID, decoded duration, completed audio/chunk reuse, successful speech
request count and RSS update status, not subscriber URLs or API credentials. A green run with
zero staged recordings does not prove playback or publication.
