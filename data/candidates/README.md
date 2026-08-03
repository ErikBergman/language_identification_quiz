# FLEURS candidate output

`fleurs-da_dk-test.json` is the deterministic Increment 6 candidate set for Danish. It contains 20 unique test recordings whose durations fall between 4 and 20 seconds. The test split is used because the pinned individual-file mirror exposes those records for manual listening without downloading the multi-gigabyte training archive.

These records are candidates, not approved quiz clips. No audio-quality or language-label decision has been made. The Increment 7 file-based review workflow exists, but this pool is paused after listening exposed repeated voices.

The canonical FLEURS TSV exposes gender but no stable speaker identifier. Each candidate therefore records the available gender metadata, sets `speakerKey` to `null`, and marks `speakerMetadataAvailable` as `false`.

Pair-focused export now requires 10 distinct anonymous speaker keys, so this FLEURS file cannot pass that gate by itself. `scripts/select_common_voice_candidates.py` is the speaker-aware alternative: given a user-obtained Danish Common Voice 25 `validated.tsv` and `clip_durations.tsv`, it selects exactly one clip per contributor and fails unless 20 distinct eligible speakers are available. No Common Voice output is checked in until the real, terms-authorized dataset run succeeds.
