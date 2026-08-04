# Danish speaker-variety source experiment

Date: 2026-08-04

## Question

Can the Danish candidate workflow use trustworthy anonymous speaker grouping to ensure intentional voice variety, without requiring a different person for every clip?

## Result

Yes. A partial derivative of FLEURS provides enough anonymous grouping to continue with the existing source. Historical official FLEURS revisions exposed a numeric `speaker_id`, although FLEURS 2.0 removed that field from the current public schema. SIB-FLEURS preserves original FLEURS filenames and those anonymous speaker IDs for a cleaned, FLORES-aligned subset.

At pinned SIB-FLEURS revision `cca3194c3b179faec8b67a05d1a8d4ab47390e7a`, the Danish test subset contains 465 uniquely named clips from the canonical 930-clip test split. It represents three speakers with 171, 150, and 144 clips. Joining on the original `.wav` filename maps 12 of the 20 current candidates: 3 to speaker 1, 5 to speaker 2, and 4 to speaker 3. The other 8 remain unknown and cannot count toward a diversity guarantee.

The implemented selector now chooses 20 clips only from the mapped subset, distributes them `7/6/7` across the three speakers, and namespaces keys such as `fleurs:da_dk:2`. The 10 selected clips must represent all three speakers, with no speaker supplying more than 4 clips. A balanced five-question sample for Danish should target `2/2/1`, avoid consecutive use of one speaker, and rotate which speaker receives the second clip across sessions.

Human review completed on 2026-08-04 as a one-time calibration. All 20 candidates passed quality review, and the final 10 use a `3/4/3` distribution. The review also found a stable speaker-correlated loudness pattern: approximately -18.4, -29.5, and -39.6 dBFS mean level for groups 3, 2, and 1. Future packs use automated qualification; human attention is limited to flagged volume tails or anomalous subgroups.

SIB-FLEURS is licensed CC BY-SA 4.0. Any checked-in mapping derivative must pin the revision and retain attribution. The mapping must never be used to identify a contributor, and numeric IDs must be treated as local to the source and language.

Common Voice remains a useful expansion path rather than a blocking dependency. Its Scripted Speech TSV includes a `client_id`, described upstream as a hashed contributor UUID, and the Danish Common Voice 25 datasheet reports 300 speakers.

The repository contains `scripts/select_common_voice_candidates.py` as a fallback experiment. It is pinned to Danish Common Voice 25, groups eligible clips by contributor, ranks contributors deterministically, selects at most one clip from each contributor, prevents duplicate sentences, and exports only a namespaced SHA-256 `speakerKey`; it never writes the upstream contributor key.

The selector has been proved against synthetic Common Voice-format fixtures, not against the real archive. Mozilla Data Collective requires a user account, agreement to the dataset terms, and an API key for programmatic download. The tool therefore does not download the corpus or agree to terms. A person must first obtain the pinned Danish release and provide its `validated.tsv` and `clip_durations.tsv` files. Their hashes are recorded in any generated candidate document.

Audio delivery is a separate unresolved gate. The Danish datasheet permits use under CC0 while also prohibiting attempts to identify speakers and re-hosting/re-sharing the dataset. Before adding clips to the quiz, confirm that the chosen local/on-demand delivery design complies with the terms that accompanied the actual download.

## Alternatives checked

| Source | Finding | Decision |
| --- | --- | --- |
| FLEURS + pinned SIB-FLEURS mapping | Historical official metadata included `speaker_id`; the partial derivative maps 465 Danish test clips across 3 speakers by exact filename | Proceed with a balanced, speaker-mapped FLEURS candidate pool |
| Common Voice 25 Danish | Datasheet reports 14,317 clips, 16.19 recorded hours, and 300 speakers; TSV schema exposes anonymous contributor grouping | Keep as an expansion path if three FLEURS speakers are insufficient over time |
| Lingua Libre Danish | Public Commons metadata check found 147 recordings from only 6 speakers, and none were 4–20 seconds | Reject for this first pack |
| VoxPopuli Danish | Danish is available as a large unlabelled collection, not a small transcribed speaker-keyed pack | Reject for this experiment |
| `datadriven-company/TTS-Danish` | Dataset Viewer exposes 8 speaker IDs despite the card claiming 27, and the collection is heavily concentrated in one audiobook source | Reject as the diversity foundation |

## Sources

- [Common Voice Scripted Speech schema](https://github.com/common-voice/cv-dataset/tree/main/datasets/scripted-speech)
- [Danish Common Voice 25 datasheet](https://mozilladatacollective.com/datasets/cmn2cptsh01hymm07mulngxv0)
- [Mozilla Data Collective Python download documentation](https://mozilla-data-collective.github.io/datacollective-python/)
- [FLEURS dataset card](https://huggingface.co/datasets/google/fleurs/blob/main/README.md)
- [Historical FLEURS schema with `speaker_id`](https://huggingface.co/datasets/google/fleurs/blob/523337d4e70fc2b73abd71cbd0972f48078c5f2a/README.md)
- [FLEURS 2.0 removal of `speaker_id`](https://huggingface.co/datasets/google/fleurs/commit/d829e9610ee0c9e8d5be11fb197228926a3b38ff)
- [Pinned SIB-FLEURS dataset](https://huggingface.co/datasets/WueNLP/sib-fleurs/tree/cca3194c3b179faec8b67a05d1a8d4ab47390e7a)
- [Lingua Libre query documentation](https://commons.wikimedia.org/wiki/Help:Lingua_Libre/Querying_Lingua_Libre)
- [VoxPopuli repository](https://github.com/facebookresearch/voxpopuli)
- [TTS-Danish dataset card and viewer](https://huggingface.co/datasets/datadriven-company/TTS-Danish)

## Exit criteria for the FLEURS mapping run

- The mapping source is pinned to SIB-FLEURS revision `cca3194c3b179faec8b67a05d1a8d4ab47390e7a` and attributed under CC BY-SA 4.0.
- Every selected filename joins exactly once to a Danish test record and an anonymous speaker ID.
- The selector emits exactly 20 candidates spanning all 3 speakers with a near-even distribution.
- Speaker keys are namespaced by source and language; no identity is inferred or exposed.
- Candidate sentences are unique and durations are 4–20 seconds.
- Automated export selects exactly 10 qualified clips only when all 3 speakers are represented and none supplies more than 4 clips.
- Dataset labels are trusted; routine clips pass reproducible integrity and acoustic rules without individual human approval.
- Human listening is limited to statistically extreme volume tails or anomalous source/speaker subgroups identified by the qualification report.
