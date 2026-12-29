# Isolated publication using saved audio

The owner approved the full recording and authorized this publish-only test. It used the existing
`stage_series` / `publish_series` path and the exact saved MP3, verified by SHA-256. No narration
command ran, no provider was constructed, and no speech permission was enabled.

1. Capture the production RSS bytes and ETag and the paused speech policy/ledger.
2. Allocate a new delivery child prefix and a disjoint private catalog prefix. A scoped client
   rejects every read/write/list outside those test boundaries; production is read separately.
3. Copy the saved narration text to the MP3's `.transcript.txt` sidecar. It is the requested
   synthesis text, not an audio transcription or synchronized word timestamps.
4. Validate the recording with ffprobe and run staging dry-run. Conditionally upload hashed MP3,
   escaped transcript HTML and immutable private episode descriptor. Write RSS only after media checks.
5. Publish the one-episode test feed, then repeat: the second run reports `updated=false` with
   the same feed bytes, ETag and GUID. Conditional writes prevent conflicting concurrent updates.
6. Verify CloudFront RSS 200, transcript 200 and audio range 206 with the expected saved bytes.
7. Re-read production RSS, policy and ledger: all unchanged. The production feed still has 72 items.

This reuses existing hosting and operator access; no new AWS resource or role was needed. Test
objects remain for listening/review. Their possession-based URL is kept in ignored private evidence,
not public documentation. No scheduled writer, production cutover or cleanup of retained audio is
implied. Hosting requests/storage can incur ordinary AWS charges; there was no additional synthesis.

The first isolated publisher ran on the operator's computer using the same engine functions.
The cloud renderer already ran on Fargate; this original test did **not** claim publication had been wired
into the deployed worker allowlist or that one unattended cloud task completes the whole pipeline.

Next, follow the isolated URL in Apple Podcasts and check playback, seeking and transcript access.
Keep the existing subscription. After acceptance, implement/review the minimal AWS publish-only
entry point and single-authority cutover before touching the production destination.

See [current status](current-status.md) for roles, release identity and paused spending state.

The owner confirmed this feed works in Apple Podcasts. Continue with [the AWS publish-only command](cloud-publication.md); original local-test evidence above remains historical.
