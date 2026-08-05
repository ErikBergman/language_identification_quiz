# Audio provenance

## Increment 8 current delivery: qualified five-language manifest

The live server manifest contains 15 FLEURS test clips: three speaker-distinct selections each for Swedish, Danish, German, US English, and Finnish. Canonical metadata is pinned to Google FLEURS revision `70bb2e84b976b7e960aa89f1c648e09c59f894dd`; anonymous speaker grouping is joined from SIB-FLEURS revision `cca3194c3b179faec8b67a05d1a8d4ab47390e7a`; individual source WAVs come from `FluidInference/fleurs-full` revision `1cca811bb8ea4d370345f108f00518167040282c`. FLEURS/mirror audio is CC BY 4.0, while the checked-in metadata-only SIB-FLEURS derivatives retain CC BY-SA 4.0 attribution.

The complete 100-candidate source identities and transcripts are in `data/candidates/five-language-fleurs-test.json`. The qualification report at `data/qualification/five-language-fleurs-test.json` records original byte integrity, decoding, PCM structure, duration, silence, clipping, integrated loudness, true peak, per-speaker distributions, flags, and selection. Transcripts and speaker keys never enter the browser payload.

On a cold request, the server downloads one original WAV, verifies its pinned byte length and SHA-256, applies the manifest's FFmpeg linear-gain recipe, verifies the derived byte length and SHA-256, and atomically caches only the normalized response under `.cache/audio`. Originals remain unchanged at the pinned upstream source. The cross-language target is -23 LUFS with a -1 dBTP ceiling; the 15 checked derivatives measure from -23.15 to -22.99 LUFS and peak from -7.62 to -1.59 dBTP.

Public IDs `quiz-clip-006` through `quiz-clip-020` are bound to this pack. The superseded IDs 1-5 were retired, never rebound, and remain locked to their original records in `data/retired-audio-clips.json`.

## Increment 5 retired delivery: validated two-language manifest

The Increment 5 server loaded five individual WAV files from the public `FluidInference/fleurs-full` file mirror pinned to revision `1cca811bb8ea4d370345f108f00518167040282c`. The files are derived from Google FLEURS and retain its CC BY 4.0 license. That manifest contained three Swedish and two Danish records with source identity, release, attribution, license, duration, byte length, and SHA-256 digest. Only language-neutral clip IDs and quiz fields were sent to the browser.

| Clip ID | Language | Mirror file | Duration | Bytes | SHA-256 |
| --- | --- | --- | ---: | ---: | --- |
| `quiz-clip-001` | Swedish | `sv_se_0000.wav` | 5.76 s | 184,364 | `4ce51fa5d46e06a5f5ceecf5305342c523abae26b99f829f8aab3643a0d90c10` |
| `quiz-clip-002` | Swedish | `sv_se_0001.wav` | 12.78 s | 409,004 | `dab4b0df4f875b9ea865b630acd0872d009a7c0031c7a15bdeabe521dd283494` |
| `quiz-clip-003` | Swedish | `sv_se_0002.wav` | 8.28 s | 265,004 | `5f34554080ae51d81fd1a634591a76579b60d2f770ca5f3bc9656d84aa21ef95` |
| `quiz-clip-004` | Danish | `da_dk_0001.wav` | 18.24 s | 583,724 | `266d8f430b8b379629abd87a1c4e78f5017cf2f86bacaa3c8197349786ce8611` |
| `quiz-clip-005` | Danish | `da_dk_0000.wav` | 5.10 s | 163,244 | `05e5e021501884b9e98fd0b74b0f040e3c1283b1079fb77c0c6745e12e1bfed6` |

The first request downloads and atomically stores a verified file under `.cache/audio`. Later server requests are disk hits. The app prepares all five clips concurrently and serves each through a language-neutral local endpoint. Public IDs are never reassigned to different source records. The endpoint supports byte ranges, disables browser caching to prevent stale audio/metadata mismatches, and reports `x-audio-cache: miss`, `shared`, or `hit` for diagnostics.

The available Swedish transcripts are retained for review but are not included in the browser data or UI. Danish transcripts have not been added during this contract proof:

- `sv_se_0000`: Månens yta utgörs av stenar och stoft. Månens yttre lager kallas skorpan.
- `sv_se_0001`: Många tyska bakverk har också mandlar, hasselnötter och andra nötter. Populära kakor passar ofta särskilt bra med en kopp starkt kaffe.
- `sv_se_0002`: Enligt guvernörsstaben var nitton av de skadade poliser.

The earlier Increment 2b cache benchmark on 2026-08-02 measured 2.19 seconds for the first Swedish clip. The next identical range request was served from disk in 8 ms. Concurrent cold requests for the then-current second and third Swedish clips completed in 1.27 and 1.36 seconds, giving approximately 1.36 seconds of combined wall time. Those timings remain the basis of the startup estimate; they are historical rather than a fresh benchmark of the four-clip pack.

## Increment 2 direct Dataset Viewer delivery (superseded)

The app requests one row from the Hugging Face Dataset Viewer API at playback time:

`https://datasets-server.huggingface.co/rows?dataset=google%2Fleurs&config=sv_se&split=validation&offset=0&length=1`

The returned row must match record ID `1557`, source filename `10092490857974171934.wav`, language `Swedish`, and dataset revision `70bb2e84b976b7e960aa89f1c648e09c59f894dd`. The API supplies a temporary signed `audio/wav` URL under that pinned revision. The app validates those fields and the asset host/path before playback, so a changed row or revision fails visibly instead of silently playing different audio.

The signed asset URL was intentionally not stored because it expires. A later repeat test returned HTTP 401 for one-, two-, and three-row requests while the public dataset API remained available. Increment 2b therefore replaced this runtime dependency with the verified local cache described above.

The browser UI hides the transcript and source filename. The source metadata below is retained for review and attribution.

## Increment 1 retained local fixture: `fleurs-sv-se-validation-1557.wav`

- Dataset: Google FLEURS
- Dataset revision: `70bb2e84b976b7e960aa89f1c648e09c59f894dd`
- Configuration: `sv_se`
- Split and row: `validation`, row 0
- Source record ID: `1557`
- Source filename identifier: `10092490857974171934.wav`
- Language label: Swedish
- Duration: 10.86 seconds
- Format: mono WAV, 16 kHz, IEEE float
- SHA-256: `5029d6cb66d356378ba496644679034fbcffec704bc90acce859be743bfeb830`
- License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/)
- Dataset page: <https://huggingface.co/datasets/google/fleurs>

The transcript is retained here for fixture review but is intentionally not used by the player UI:

> Efter att ha sett krigens skräck och grymheter under första världskriget ville länder undvika att en sådan situation upprepades i framtiden.

FLEURS citation:

> Alexis Conneau, Min Ma, Simran Khanuja, Yu Zhang, Vera Axelrod, Siddharth Dalmia, Jason Riesa, Clara Rivera, and Ankur Bapna. “FLEURS: Few-shot Learning Evaluation of Universal Representations of Speech.” arXiv:2205.12446, 2022.
