# Audio provenance

## Increment 2b current delivery: verified three-clip cache

The local SvelteKit server fetches three individual WAV files from the public `FluidInference/fleurs-full` file mirror, pinned to revision `1cca811bb8ea4d370345f108f00518167040282c`. The files are derived from Google FLEURS and retain its CC BY 4.0 license. Each upstream URL, byte length, and SHA-256 digest is pinned in the server manifest.

| Clip ID | Mirror file | Duration | Bytes | SHA-256 |
| --- | --- | ---: | ---: | --- |
| `fleurs-sv-se-0000` | `sv_se_0000.wav` | 5.76 s | 184,364 | `4ce51fa5d46e06a5f5ceecf5305342c523abae26b99f829f8aab3643a0d90c10` |
| `fleurs-sv-se-0001` | `sv_se_0001.wav` | 12.78 s | 409,004 | `dab4b0df4f875b9ea865b630acd0872d009a7c0031c7a15bdeabe521dd283494` |
| `fleurs-sv-se-0002` | `sv_se_0002.wav` | 8.28 s | 265,004 | `5f34554080ae51d81fd1a634591a76579b60d2f770ca5f3bc9656d84aa21ef95` |

The first browser request downloads and atomically stores a verified file under `.cache/audio`. Later requests are disk hits. The player starts with clip 1 and prefetches clips 2 and 3 concurrently after playback begins. The local endpoint supports byte ranges and reports `x-audio-cache: miss`, `shared`, or `hit` for diagnostics.

The transcripts are retained for review but are not included in the browser manifest or UI:

- `sv_se_0000`: Månens yta utgörs av stenar och stoft. Månens yttre lager kallas skorpan.
- `sv_se_0001`: Många tyska bakverk har också mandlar, hasselnötter och andra nötter. Populära kakor passar ofta särskilt bra med en kopp starkt kaffe.
- `sv_se_0002`: Enligt guvernörsstaben var nitton av de skadade poliser.

Cold verification on 2026-08-02 measured 2.19 seconds for clip 1. The next identical range request was served from disk in 8 ms. Concurrent cold requests for clips 2 and 3 completed in 1.27 and 1.36 seconds, giving approximately 1.36 seconds of combined wall time.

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
