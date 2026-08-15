# Language Identification Quiz

The current proof of concept quizzes across Swedish, Danish, German, US English, and Finnish using three automatically qualified, speaker-distinct FLEURS clips per language. It prepares the 15-clip fixed sequence behind a startup progress bar and uses each clip once. Remote originals are checksum-verified on first use, transformed with a recorded linear gain to approximately -23 LUFS, verified against a second checksum, and cached locally. Each submitted answer receives deterministic feedback and is saved as a typed attempt event in local SQLite; a broken or unsuitable clip can instead be reported and durably quarantined without scoring. An on-page summary shows overall and per-language accuracy from all stored attempts, while the developer view can export attempts and reports as JSON. A validated 10-language inventory now fixes the stable product IDs and taxonomy records that later scope controls will use. Full source paths, speaker keys, transcripts, measurements, and integrity metadata stay server-side or in offline preparation data. Confusion analysis, random question selection, profiles, cloud sync, and cache eviction are intentionally not included yet.

## Requirements

- Node.js 18.14 or newer
- npm 9 or newer
- Python 3.10 or newer for candidate generation
- FFmpeg 8 for reproducible audio qualification
- FFmpeg 8 available to the local server for first-use normalization
- Internet access to `huggingface.co` on the first request for each clip

## Run locally

```sh
npm install
npm run dev -- --open
```

The terminal prints the local URL (normally <http://localhost:5173>).

### Developer tools

Development builds include a collapsed **Developer tools** panel. **Answer all correctly** creates a correct stored attempt for every available question; **Answer all randomly** does the same with an independently random language choice for each question. Both actions skip locally quarantined clips, use `dev-attempt-` IDs, and leave the quiz completed. The panel is excluded from production builds and is intended to hold more quick actions later.

## Local data

The app creates schema version 1 at `.data/language-identification-quiz.sqlite3`, relative to the directory where the server starts. Set `LANGUAGE_QUIZ_DB_PATH` to use a different file. SQLite migrations run transactionally and can be run repeatedly.

With the server running, use the developer link under **Stored attempt events** or export directly:

```sh
curl -o language-quiz-data.json http://localhost:5173/api/data-export
```

To inspect the database without the app, stop the server first or open it read-only:

```sh
sqlite3 -readonly .data/language-identification-quiz.sqlite3 '.tables'
sqlite3 -readonly .data/language-identification-quiz.sqlite3 \
  'SELECT occurred_at, clip_id, selected_language_id, was_correct FROM attempt_events ORDER BY occurred_at;'
sqlite3 -readonly .data/language-identification-quiz.sqlite3 \
  'SELECT occurred_at, clip_id, category, note FROM audio_reports ORDER BY occurred_at;'
```

To reset all local learning data, stop the server, export anything you want to keep, then remove the database and its SQLite sidecar files:

```sh
rm .data/language-identification-quiz.sqlite3
rm -f .data/language-identification-quiz.sqlite3-shm
rm -f .data/language-identification-quiz.sqlite3-wal
```

The five pinned records, mirror revision, checksums, source notes, attribution, and earlier delivery experiments are documented in [`AUDIO_PROVENANCE.md`](AUDIO_PROVENANCE.md).

## Canonical language inventory

The checked-in inventory at [`src/lib/server/data/language-inventory.json`](src/lib/server/data/language-inventory.json) contains the five live languages plus Norwegian Bokmål, Dutch, French, Spanish, and Russian. Its Glottocodes and ISO 639-3 codes are researched against pinned Glottolog 5.3 metadata. App IDs are permanent: display labels may be corrected later without changing saved identifiers.

Each entry records an editorial variety decision separately from its audio variety. In particular, English currently has US-only FLEURS audio; Norwegian Bokmål is retained as the ISO `nob` standard-specific entry and is a dialect-level languoid in Glottolog; and the future Dutch, French, Spanish, Russian, and Bokmål entries make no audio-locale claim yet. Server startup validation requires every live audio-manifest ID and display name to resolve to this inventory.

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

This was a one-time calibration exercise. Later language packs will not repeat individual human approval. The automated pipeline now trusts pinned dataset labels and verifies download/decode integrity, duration, silence, clipping, speaker balance, integrated loudness, and true peak. It retains the measurements, automatically qualifies ordinary clips, and flags only extreme tails or anomalous source/speaker subgroups for possible listening. The next quiz increment adds local reporting and quarantine for broken or unsuitable audio that passes these checks.

## Qualify Danish audio automatically

With the 20 prepared WAVs in `.cache/review/fleurs-da_dk-test/`, regenerate the machine-readable qualification report:

```sh
python3 scripts/qualify_fleurs_audio.py
```

The current report qualifies all 20 clips and deterministically selects 10 across the three anonymous speakers in a `4/3/3` distribution without consulting human decisions. It flags speaker groups 1 and 3 as the quietest and loudest sub-datasets: their median levels are -39.38 and -18.27 LUFS, versus -28.28 LUFS for group 2. The resulting 21.11 LU spread makes normalization advisable before live integration, but the target must be chosen with cross-language evidence rather than from Danish alone. See [`data/qualification/fleurs-da_dk-test.json`](data/qualification/fleurs-da_dk-test.json) and [`data/qualification/README.md`](data/qualification/README.md).

## Regenerate the five-language proof pack

The Increment 8 builder verifies pinned canonical metadata, joins checked-in SIB-FLEURS speaker maps, selects 20 candidates per language, downloads only those 100 mirror files, performs integrity and acoustic qualification, and exports three distinct speakers per language. It derives normalized copies at -23 LUFS without modifying the originals:

```sh
python3 scripts/prepare_five_language_pack.py
```

The candidate data, qualification report, and manifest fragment are generated under `data/candidates`, `data/qualification`, and `data/approved`. Copy the fragment to `src/lib/server/data/audio-manifest.json` only after reviewing the report and running the checks.
