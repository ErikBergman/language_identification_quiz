# Language Identification Quiz

The current proof of concept plays and replays one local audio fixture sourced from the open FLEURS spoken-language dataset. It includes visible loading and error states; quiz behavior is intentionally not included yet.

## Requirements

- Node.js 18.14 or newer
- npm 9 or newer

## Run locally

```sh
npm install
npm run dev -- --open
```

The terminal prints the local URL (normally <http://localhost:5173>).

The checked-in fixture and its attribution are documented in [`static/audio/README.md`](static/audio/README.md).

## Checks

```sh
npm run check
npm test
npm run build
```
