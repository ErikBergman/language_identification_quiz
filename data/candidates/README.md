# FLEURS candidate output

`fleurs-da_dk-train.json` is the deterministic Increment 6 candidate set for Danish. It contains 20 unique training recordings whose durations fall between 4 and 20 seconds.

These records are candidates, not approved quiz clips. No audio-quality or language-label decision has been made. Increment 7 will add the review decision and rejection-reason workflow.

The canonical FLEURS TSV exposes gender but no stable speaker identifier. Each candidate therefore records the available gender metadata, sets `speakerKey` to `null`, and marks `speakerMetadataAvailable` as `false`.
