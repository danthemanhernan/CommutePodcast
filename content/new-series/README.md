# New podcast series

> Public example/library material, separate from private approved job inputs. See
> [current installation](../../docs/current-status.md); do not batch-render this library as an
> installation step. Real narration requires explicit approval and the selected provider config.


Put reviewed scripts for this series here. Keep the stable series ID `new-series` and assign each
recording a stable episode ID (`day-001`, `day-002`, ...). The morning publisher accepts finished
MP3s; it never calls a speech API or regenerates paid recordings.

`releases.toml` is the release list. Add an entry for each finished recording with an explicit
release timestamp and timezone offset. Paths are relative to the release list. Audio stays in
ignored `episodes/finished/` or beside this file (MP3s here are ignored). For private local paths,
copy the list to `local-releases.toml`, which is also ignored. Do not commit private interview
material, subscriber URLs, or AWS settings.

Validate locally, then stage recordings once:

```bash
uv run commute-podcast stage-series --dry-run
uv run commute-podcast stage-series
```

Staging uploads audio and saved narration transcripts, then commits an immutable episode descriptor
in private S3 state. It does not update RSS. The daily workflow reads that catalog and publishes
all due entries. Adding a future episode does not require changing the workflow. An overdue entry
is picked up on the next successful run. An unchanged feed is not uploaded again.

See [the setup and recovery walkthrough](../../docs/daily-series-publishing.md). This folder starts
with an empty release list deliberately: no existing recording is guessed to belong to the series,
and no new generation is triggered by adding this folder. Register the already-staged Day 001's
actual finished audio before enabling the schedule.
