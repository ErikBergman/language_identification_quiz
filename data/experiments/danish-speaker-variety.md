# Danish speaker-variety source experiment

Date: 2026-08-03

## Question

Can the Danish candidate workflow start from at least 20 known-distinct, anonymous speakers so that a recurring voice cannot become a shortcut for the language label?

## Result

Common Voice is the only investigated source that passes the metadata feasibility gate. Its Scripted Speech TSV includes a `client_id`, described upstream as a hashed contributor UUID, along with clip, sentence, vote, locale, and optional demographic fields. The Danish Common Voice 25 datasheet reports 300 speakers, so it should have enough contributors for the 20-speaker experiment.

The repository now contains `scripts/select_common_voice_candidates.py`. It is pinned to Danish Common Voice 25, groups eligible clips by contributor, ranks contributors deterministically, selects at most one clip from each contributor, prevents duplicate sentences, and stops unless it can emit 20 candidates from 20 distinct speakers. It exports only a namespaced SHA-256 `speakerKey`; it never writes the upstream contributor key.

The selector has been proved against synthetic Common Voice-format fixtures, not against the real archive. Mozilla Data Collective requires a user account, agreement to the dataset terms, and an API key for programmatic download. The tool therefore does not download the corpus or agree to terms. A person must first obtain the pinned Danish release and provide its `validated.tsv` and `clip_durations.tsv` files. Their hashes are recorded in any generated candidate document.

Audio delivery is a separate unresolved gate. The Danish datasheet permits use under CC0 while also prohibiting attempts to identify speakers and re-hosting/re-sharing the dataset. Before adding clips to the quiz, confirm that the chosen local/on-demand delivery design complies with the terms that accompanied the actual download.

## Alternatives checked

| Source | Finding | Decision |
| --- | --- | --- |
| FLEURS | Official metadata includes gender but no stable speaker key; listening exposed repeated voices | May supplement a pack, but cannot be its sole pair-practice source |
| Common Voice 25 Danish | Datasheet reports 14,317 clips, 16.19 recorded hours, and 300 speakers; TSV schema exposes anonymous contributor grouping | Proceed with a user-authorized local metadata experiment |
| Lingua Libre Danish | Public Commons metadata check found 147 recordings from only 6 speakers, and none were 4–20 seconds | Reject for this first pack |
| VoxPopuli Danish | Danish is available as a large unlabelled collection, not a small transcribed speaker-keyed pack | Reject for this experiment |
| `datadriven-company/TTS-Danish` | Dataset Viewer exposes 8 speaker IDs despite the card claiming 27, and the collection is heavily concentrated in one audiobook source | Reject as the diversity foundation |

## Sources

- [Common Voice Scripted Speech schema](https://github.com/common-voice/cv-dataset/tree/main/datasets/scripted-speech)
- [Danish Common Voice 25 datasheet](https://mozilladatacollective.com/datasets/cmn2cptsh01hymm07mulngxv0)
- [Mozilla Data Collective Python download documentation](https://mozilla-data-collective.github.io/datacollective-python/)
- [FLEURS dataset card](https://huggingface.co/datasets/google/fleurs/blob/main/README.md)
- [Lingua Libre query documentation](https://commons.wikimedia.org/wiki/Help:Lingua_Libre/Querying_Lingua_Libre)
- [VoxPopuli repository](https://github.com/facebookresearch/voxpopuli)
- [TTS-Danish dataset card and viewer](https://huggingface.co/datasets/datadriven-company/TTS-Danish)

## Exit criteria for the real-data run

- The inputs come from `cv-corpus-25.0-2026-03-09`, Danish locale `da`.
- The selector emits exactly 20 candidates and 20 distinct `speakerKey` values.
- No raw `client_id` appears in the output.
- Candidate sentences are unique and durations are 4–20 seconds.
- The review exporter accepts only 10 approvals from 10 distinct speaker keys.
- No clip is moved into the live quiz manifest until delivery terms are resolved and a person has reviewed the audio.
