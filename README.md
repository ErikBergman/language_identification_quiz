# Language Identification Quiz

The current proof of concept validates a checked-in audio manifest containing three Swedish and two Danish FLEURS clips, prepares all five behind a small startup progress bar, and moves through one question per clip. Each answer can be submitted once and receives deterministic correct/incorrect feedback before the next question becomes available. Full source paths and integrity metadata stay server-side; the browser receives language-neutral clip IDs and the fields required for the quiz. Public clip IDs remain permanently bound to their original source records, and audio responses bypass the browser cache so stale bytes cannot conflict with manifest metadata. Statistics, random selection, persistence, and cache eviction are intentionally not included yet.

## Requirements

- Node.js 18.14 or newer
- npm 9 or newer
- Python 3.10 or newer for candidate generation
- Internet access to `huggingface.co` on the first request for each clip

## Run locally

```sh
npm install
npm run dev -- --open
```

The terminal prints the local URL (normally <http://localhost:5173>).

The five pinned records, mirror revision, checksums, source notes, attribution, and earlier delivery experiments are documented in [`AUDIO_PROVENANCE.md`](AUDIO_PROVENANCE.md).

## Checks

```sh
npm run check
npm test
npm run build
```

## Generate Danish review candidates

The Danish selector downloads only the pinned FLEURS test metadata and joins it by original filename to a checked-in, speaker-only SIB-FLEURS derivative. Both inputs are pinned and checksum-verified. Refresh the small mapping while its upstream revision is still current, then deterministically select 20 candidates:

```sh
python3 scripts/fetch_sib_fleurs_speaker_map.py
python3 scripts/select_fleurs_candidates.py
```

The output is [`data/candidates/fleurs-da_dk-test.json`](data/candidates/fleurs-da_dk-test.json). It contains 20 mapped clips distributed `7/6/7` across three anonymous speakers, with no duplicate sentence. The FLEURS and SIB-FLEURS releases, input checksums, language, split, seed, bounds, attribution, and mapping join key are fixed in the script and repeated in the output. To reproduce selection without another FLEURS download, pass the verified TSV with `--input path/to/test.tsv`.

The canonical FLEURS TSV itself still contains only gender. SIB-FLEURS revision `cca3194c3b179faec8b67a05d1a8d4ab47390e7a` restores anonymous grouping for 465 Danish test clips. The repository stores only filename and numeric grouping in the derived mapping, namespaces each resulting key by source and language, and never attempts to identify a contributor.

## Optional Common Voice expansion

The bounded speaker-variety experiment uses the anonymous contributor grouping in Danish Common Voice 25. Common Voice download requires a user account and agreement to its terms, so the repository does not fetch it automatically. After you personally obtain and extract `cv-corpus-25.0-2026-03-09`, run:

```sh
python3 scripts/select_common_voice_candidates.py \
  --validated-tsv /path/to/cv-corpus-25.0-2026-03-09/da/validated.tsv \
  --durations-tsv /path/to/cv-corpus-25.0-2026-03-09/da/clip_durations.tsv
```

The script chooses contributors before clips, exports no raw contributor IDs, and fails unless it can produce 20 candidates from 20 distinct speakers. It remains a fallback if the three mapped FLEURS test speakers become too recognizable across sessions. Generation does not approve clips or add them to the live manifest. See [`data/experiments/danish-speaker-variety.md`](data/experiments/danish-speaker-variety.md) for the source comparison and privacy boundary.

## One-time Danish review calibration

Prepare only the 20 selected WAVs and create the pending decision file:

```sh
python3 scripts/review_fleurs_candidates.py prepare
python3 scripts/review_fleurs_candidates.py list
```

Listen to each listed file, then record a decision. Rejections require one of the reasons listed by `--help`:

```sh
python3 scripts/review_fleurs_candidates.py decide <candidate-id> accepted
python3 scripts/review_fleurs_candidates.py decide <candidate-id> rejected --reason excessive-silence-or-noise
```

Record the reviewer, check progress, and export only after all 20 decisions produce exactly 10 approvals spanning all three anonymous speakers, with no speaker supplying more than four clips:

```sh
python3 scripts/review_fleurs_candidates.py metadata --reviewer "Reviewer name" --reviewed-at YYYY-MM-DD
python3 scripts/review_fleurs_candidates.py status
python3 scripts/review_fleurs_candidates.py export
```

The validator retains every rejection reason and writes a quiz-manifest-compatible fragment to `data/approved/fleurs-da_dk-test.manifest.json`. The workflow does not modify the live quiz manifest automatically.

The first Danish review completed on 2026-08-04. All 20 candidates passed human quality review; 10 were retained in the fixed pack with a `3/4/3` anonymous-speaker distribution and the rest remain documented reserves. Review measurements found a stable speaker-correlated level difference of roughly 21 dB.

This was a one-time calibration exercise. Later language packs will not repeat individual human approval. The next data-preparation increment will trust pinned dataset labels and automatically verify download/decode integrity, duration, silence, clipping, speaker balance, integrated loudness, and true peak. It will retain the measurements, automatically qualify ordinary clips, and flag only extreme tails or anomalous source/speaker subgroups for possible listening. The quiz roadmap also includes local reporting and quarantine for broken or unsuitable audio that passes these checks.
