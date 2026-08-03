# Language Identification Quiz

The current proof of concept prepares three pinned FLEURS clips in parallel behind a small startup progress bar, then plays the first through a verified local server cache. The time-based progress estimate uses the measured cold-cache benchmark and scales in six-request batches. The cache validates byte length and SHA-256 before storing audio, supports browser range requests, and persists under `.cache/audio`. Random selection, cache eviction, and quiz behavior are intentionally not included yet.

## Requirements

- Node.js 18.14 or newer
- npm 9 or newer
- Internet access to `huggingface.co` on the first request for each clip

## Run locally

```sh
npm install
npm run dev -- --open
```

The terminal prints the local URL (normally <http://localhost:5173>).

The three pinned records, mirror revision, checksums, transcripts, attribution, and earlier delivery experiments are documented in [`static/audio/README.md`](static/audio/README.md).

## Checks

```sh
npm run check
npm test
npm run build
```
