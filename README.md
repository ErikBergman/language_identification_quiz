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

The Increment 6 selector downloads only the pinned Danish FLEURS training metadata, verifies its SHA-256 digest, and deterministically writes 20 candidates for later human review:

```sh
python3 scripts/select_fleurs_candidates.py
```

The output is [`data/candidates/fleurs-da_dk-train.json`](data/candidates/fleurs-da_dk-train.json). The dataset release, metadata URL and checksum, language, split, selection seed, duration bounds, and candidate count are fixed in the script and repeated in the output. To reproduce the selection without another download, pass the verified TSV with `--input path/to/train.tsv`.

FLEURS provides gender in this TSV but no stable speaker identifier. The output preserves gender and explicitly records speaker identity as unavailable. It does not approve or reject any clip; that remains Increment 7.
