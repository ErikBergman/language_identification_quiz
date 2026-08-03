# Manual FLEURS review

`fleurs-da_dk-test.json` is the Increment 7 decision file. Its 20 entries map the deterministic Danish candidates to verified local review WAVs. Audio is downloaded to `.cache/review/fleurs-da_dk-test/` and is intentionally not committed.

The FLEURS review is paused at 20 pending decisions because listening exposed repeated voices and the source has no stable speaker key. Do not try to infer contributor identity from the audio.

For a speaker-aware candidate file, every candidate must be listened to and changed from `pending` to either `accepted` or `rejected`. A rejection must retain one of the allowed reasons in the file. The workflow refuses to export unless all 20 candidates have decisions, the reviewer and ISO review date are recorded, exactly 10 clips are accepted, and those approvals have 10 distinct anonymous `speakerKey` values.

The exported file is a quiz-manifest-compatible fragment, not an automatic modification of the live quiz manifest.
