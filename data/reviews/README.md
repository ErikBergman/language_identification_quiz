# Manual FLEURS review

`fleurs-da_dk-test.json` is the Increment 7 decision file. Its 20 entries map the deterministic Danish candidates to verified local review WAVs. Audio is downloaded to `.cache/review/fleurs-da_dk-test/` and is intentionally not committed.

The review completed on 2026-08-04 for a candidate pool deliberately balanced across three anonymous FLEURS speaker keys. The grouping comes from the pinned SIB-FLEURS filename mapping; do not try to infer contributor identity from either the key or audio.

Every candidate must be listened to and changed from `pending` to either `accepted` or `rejected`. A rejection must retain one of the allowed reasons in the file. The workflow refuses to export unless all 20 candidates have decisions, the reviewer and ISO review date are recorded, exactly 10 clips are accepted, all three anonymous speakers are represented, and no speaker supplies more than four approvals.

All 20 candidates passed the human quality check. The final 10 use a `3/4/3` speaker distribution; the other 10 are retained as quality-approved reserves with explicit pack-selection notes. The exported file is a quiz-manifest-compatible fragment, not an automatic modification of the live quiz manifest.

Reviewer comments about volume were confirmed objectively. The pool averages approximately -18.4, -29.5, and -39.6 dBFS for speaker groups 3, 2, and 1 respectively. Because level strongly reinforces speaker identity, the original-audio export is blocked from live use until a reproducible normalization experiment and listening re-check are complete.
