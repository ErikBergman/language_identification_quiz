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

The Increment 6 selector downloads only the pinned Danish FLEURS test metadata, verifies its SHA-256 digest, and deterministically writes 20 candidates for later human review:

```sh
python3 scripts/select_fleurs_candidates.py
```

The output is [`data/candidates/fleurs-da_dk-test.json`](data/candidates/fleurs-da_dk-test.json). The dataset release, metadata URL and checksum, language, split, selection seed, duration bounds, and candidate count are fixed in the script and repeated in the output. To reproduce the selection without another download, pass the verified TSV with `--input path/to/test.tsv`.

FLEURS provides gender in this TSV but no stable speaker identifier. The output preserves gender and explicitly records speaker identity as unavailable. Listening exposed repeated voices, so this pool is paused and cannot by itself become a pair-practice pack.

## Select speaker-aware Danish candidates

The bounded speaker-variety experiment uses the anonymous contributor grouping in Danish Common Voice 25. Common Voice download requires a user account and agreement to its terms, so the repository does not fetch it automatically. After you personally obtain and extract `cv-corpus-25.0-2026-03-09`, run:

```sh
python3 scripts/select_common_voice_candidates.py \
  --validated-tsv /path/to/cv-corpus-25.0-2026-03-09/da/validated.tsv \
  --durations-tsv /path/to/cv-corpus-25.0-2026-03-09/da/clip_durations.tsv
```

The script chooses contributors before clips, exports no raw contributor IDs, and fails unless it can produce 20 candidates from 20 distinct speakers. It records both input hashes in `data/candidates/common-voice-da-v25.json`. Generation does not approve clips or add them to the live manifest. See [`data/experiments/danish-speaker-variety.md`](data/experiments/danish-speaker-variety.md) for the source comparison, privacy boundary, and remaining delivery question.

## Review Danish candidates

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

Record the reviewer, check progress, and export only after all 20 decisions produce exactly 10 approvals with 10 distinct anonymous speaker keys:

```sh
python3 scripts/review_fleurs_candidates.py metadata --reviewer "Reviewer name" --reviewed-at YYYY-MM-DD
python3 scripts/review_fleurs_candidates.py status
python3 scripts/review_fleurs_candidates.py export
```

The validator retains every rejection reason and writes a quiz-manifest-compatible fragment to `data/approved/fleurs-da_dk-test.manifest.json`. The current FLEURS candidates have no speaker keys, so they deliberately cannot pass export. The workflow does not modify the live quiz manifest automatically.
