# FLEURS candidate output

`fleurs-da_dk-test.json` is the deterministic Increment 6 candidate set for Danish. It contains 20 unique test recordings whose durations fall between 4 and 20 seconds. The test split is used because the pinned individual-file mirror exposes those records for manual listening without downloading the multi-gigabyte training archive.

These records were prepared for the completed, one-time Danish review calibration. Future candidate sets trust the labels in their pinned source datasets and proceed through automated integrity, speaker-diversity, and acoustic qualification instead of individual human approval.

The canonical FLEURS TSV exposes gender but no stable speaker identifier. The selector joins it by original `.wav` filename to `data/source-metadata/sib-fleurs-dan_Latn-test-speakers.json`, a normalized metadata-only derivative pinned to SIB-FLEURS revision `cca3194c3b179faec8b67a05d1a8d4ab47390e7a` under CC BY-SA 4.0. The mapping covers 465 canonical Danish test clips across three anonymous speaker IDs.

Selection is restricted to mapped records and produces 20 unique sentences distributed `7/6/7` across namespaced keys `fleurs:da_dk:1` through `fleurs:da_dk:3`. Pair-focused export requires 10 qualified selections spanning all three speakers and caps each speaker at four clips. `scripts/select_common_voice_candidates.py` remains an optional expansion path if more voices are needed later.

`five-language-fleurs-test.json` is the Increment 8 offline candidate pool for Swedish, Danish, German, US English, and Finnish. It contains 20 mapped, sentence-distinct records per language selected speaker-first from pinned canonical metadata. Transcripts remain here for preparation and are excluded from the live manifest and browser payload.
