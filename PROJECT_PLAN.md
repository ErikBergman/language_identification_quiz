# Language Identification Quiz — Project Plan

Status: planning
Primary audience: humans and LLM coding agents
Initial deployment: one user, running locally
Product priority: educational identification guides and adaptive practice

## 1. Purpose

Build a language-identification quiz that plays short recordings and asks the user to identify the spoken language. The app should teach reliable, concrete listening cues and adapt future questions to the user's mistakes.

The first target is approximately 100 of the world's most-spoken languages, with approximately 10 curated recordings per language. The initial app runs locally, stores one user's progress locally, and does not call an LLM at runtime.

This document is the implementation source of truth. If code and this document disagree, stop and resolve the disagreement before adding another feature.

## 2. Non-negotiable development rule

**Implement only one major feature at a time.**

A major feature is any user-visible capability or independently meaningful system behavior, including:

- Playing remote dataset audio.
- Answering a quiz question.
- Saving progress.
- Selecting languages by family, branch, country, or free selection.
- Searchable answer mode.
- Showing educational guides.
- Tracking confusion pairs.
- Adapting question selection.
- Creating profiles or synchronization.

An increment may include small supporting work required for its one feature, such as a type definition, one endpoint, a fixture, or focused tests. It must not introduce a second user-visible capability "because it is convenient."

For every increment:

1. State the single primary capability.
2. State explicit non-goals.
3. Build the smallest proof of concept.
4. Demonstrate it manually.
5. Run its automated checks.
6. Record new decisions or discoveries.
7. Stop before starting the next increment.

If an increment becomes difficult to review in one sitting, split it.

## 3. Product principles

1. **Teaching comes before scoring.** A wrong answer should produce a useful, evidence-based lesson.
2. **Concrete cues beat impressions.** Prefer phonemes, phonotactics, recurring function words, morphology, and identifiable loanword patterns. Avoid vague claims such as "more melodic" unless converted into something objectively listenable.
3. **Specific help when valuable, general help otherwise.** Do not generate every possible language pair.
4. **User mistakes shape practice.** Repeated confusions should lead to targeted review without eliminating variety.
5. **Audio must be predictable.** Curate a small manifest instead of choosing arbitrary dataset records during a quiz.
6. **Research happens before release.** Guide generation is an offline editorial workflow, not a runtime API call.
7. **Sources and caveats are part of the content.** A guide should distinguish documented linguistic facts from native-speaker observations.
8. **Stable identifiers are mandatory.** Display names may change; internal language identity should not.
9. **Voice identity must not reveal the language.** Pair-focused practice must vary speakers within each language and balance broad recording characteristics across the pair so users learn linguistic cues rather than memorizing who speaks which language.
10. **Automate routine audio qualification.** Trust the labels in pinned source datasets, apply reproducible integrity and acoustic checks to every selected clip, and direct human attention only to flagged distributions or outliers instead of approving clips one by one.
11. **Users can report exceptions.** A broken, silent, mislabeled, or badly leveled clip that passes automation must be easy to report and exclude from subsequent local selection.

## 4. Initial technology decisions

These are defaults, not irreversible commitments.

| Area | Initial choice | Reason |
| --- | --- | --- |
| App | SvelteKit + TypeScript | Fast local web UI, server routes when needed, path toward a PWA |
| Styling | Plain CSS with design tokens initially | Avoid a UI-system decision before the interaction is known |
| Local database | SQLite | Single portable file, reliable writes, easy inspection and migration |
| Data preparation | Small Python scripts | Strong ecosystem for datasets, audio, CSV, and linguistic data |
| Language taxonomy | Pinned Glottolog release | Stable Glottocodes and genealogical classification |
| Broad-coverage audio candidate | FLEURS | Consistent read speech, 102 languages, streaming support, and transcripts; the current canonical TSV omits speaker IDs, but a pinned partial derivative preserves the older anonymous FLEURS speaker grouping by filename |
| Speaker-aware metadata bridge | SIB-FLEURS | Preserves original FLEURS filenames and anonymous `speaker_id` values for a cleaned, aligned subset; sufficient for intentional variety when coverage is measured before selection |
| Additional speaker-aware audio candidate | Mozilla Common Voice | Anonymous contributor keys can expand variety where access, quality, and delivery terms allow; it is no longer a prerequisite for the first Danish pack |
| Guide storage | Versioned JSON or YAML validated by a schema | Reviewable, static, and usable without runtime LLM calls |
| Initial deployment | Local SvelteKit server | Minimal operational overhead |

Relevant upstream resources:

- FLEURS dataset: <https://huggingface.co/datasets/google/fleurs>
- SIB-FLEURS dataset: <https://huggingface.co/datasets/WueNLP/sib-fleurs>
- Mozilla Common Voice datasets: <https://commonvoice.mozilla.org/en/datasets>
- Glottolog downloads: <https://glottolog.org/download>
- SvelteKit documentation: <https://svelte.dev/docs/kit>

Do not add a native macOS implementation in the MVP. If desktop packaging later becomes useful, evaluate a thin Tauri wrapper around the web app as its own proof of concept.

## 5. Decisions that must be explicit

### 5.1 Language inventory

The working definition is "top 100 by total speakers," not only native speakers. Before populating the full inventory:

- Choose and record a speaker-count source and edition.
- Freeze the list in the repository; do not calculate it live.
- Document whether counts combine first- and second-language speakers.
- Map each entry to a Glottocode and, where available, ISO 639-3.
- Record macrolanguage, dialect, and standardized-variety decisions.
- Record the audio variety actually represented. For example, a dataset's locale may be narrower than the language label shown to the user.

Potentially contentious cases such as Arabic varieties, Chinese varieties, Malay/Indonesian, Persian varieties, and Norwegian standards require explicit editorial decisions.

### 5.2 Country-based scope

The country mode means:

> Include languages associated with the selected country, plus languages associated with every country sharing a land border with it.

This requires two pinned datasets:

1. Country-to-language relationships.
2. Country-to-bordering-country relationships.

Glottolog provides language classification, identifiers, and geographic information, but the app should use a small reviewed country mapping for the supported inventory. Define policies for overseas territories, disputed borders, sign languages, immigrant languages, and languages with very small in-country populations before shipping this mode.

### 5.3 Audio delivery

"Fetch recordings" should mean the app downloads only the current selected clip, not an entire corpus. The app should use a deterministic manifest of automatically qualified records from a pinned, trusted dataset. Whether the audio bytes come directly from an upstream host, a proxy/cache, or later static hosting is an implementation detail behind the manifest.

Never depend on unstable URLs without testing them. Preserve dataset name, release, license, record identifier, and attribution with every clip.

Routine qualification must verify download integrity, successful decoding, duration bounds, silence and clipping indicators, speaker-diversity gates, duplicate protection, integrated loudness, and true peak. Persist the measurements and qualification rules with the generated manifest so selection can be reproduced. Source labels are accepted as given; the pipeline does not require a person to confirm the language of each clip.

Evaluate loudness and related metrics both per clip and as distributions grouped by dataset release, locale, split, and available speaker/source keys. Human listening is reserved for statistically extreme tails or a subgroup whose distribution is systematically abnormal. The qualification experiment must define robust flagging rules before scaling; it must not silently turn one Danish level profile into a universal threshold.

### 5.4 Speaker diversity and pair-practice confounds

In a fixed language pair, a recurring voice can become a shortcut for the answer. The target is not merely many voices in aggregate; voice identity, declared demographics, accent, source, recording conditions, and duration should be as uninformative about the language label as practical.

- Select speakers before selecting clips. Random clip selection can overrepresent prolific contributors.
- Require a stable anonymous `speakerKey` for clips selected for pair-focused practice. Never use it to determine or expose a person's identity.
- For each 10-clip language pack, require at least 3 distinct speaker keys and allow no speaker to supply more than 4 selected clips.
- Start from at least 20 mapped candidate clips spanning at least 3 speakers, with a near-even speaker distribution and no duplicate sentence.
- Balance broad available characteristics across both sides of a pair rather than allowing one language to correlate with gender, accent, source, duration, or recording quality.
- In a balanced 10-question pair session with 5 questions per language, use all 3 speakers where available and target a `2/2/1` distribution for each language.
- Do not place the same speaker in consecutive questions, and do not reuse a speaker until the available speaker pool for that language has cycled.
- Automated export must fail when required speaker keys are absent, fewer than 3 speakers are represented, one speaker exceeds the 4-of-10 cap, or any selected clip fails qualification.
- Namespace anonymous keys by source and language, for example `fleurs:da_dk:2`; never assume that the same numeric ID denotes the same person across languages or datasets.
- A partial mapping is acceptable only when selection is restricted to mapped clips and the mapped subset is large enough to satisfy these gates. Unknown-speaker clips cannot count toward pair-practice diversity.

## 6. MVP user journey

The complete journey is a destination, not one implementation increment:

1. The user chooses an eligible-language scope.
2. The app chooses a language and a qualified clip that has not been locally reported.
3. The app downloads and plays the clip without revealing its transcript.
   - If the audio is broken or unsuitable, the user can report it and continue without answering.
4. The user answers by multiple choice or searchable language list.
5. The app marks the answer and records the attempt.
6. The app presents the best available teaching material:
   - a pair-specific confusion note, if one exists;
   - otherwise a relevant contrast-group guide;
   - otherwise the general profiles of the correct and selected languages.
7. The scheduler uses performance history to influence later questions.

Each step must be introduced separately according to the roadmap below.

## 7. Core data concepts

The exact syntax can change during schema proofs of concept, but these concepts should remain separate.

### Language

```json
{
  "id": "swe",
  "name": "Swedish",
  "glottocode": "swed1254",
  "iso639_3": "swe",
  "audioLocale": "sv-SE",
  "familyPath": ["Indo-European", "Germanic", "North Germanic"],
  "countries": ["SE", "FI"],
  "inventoryRank": 0,
  "enabled": true
}
```

Notes:

- `id` is an app-level immutable identifier.
- `name` is presentation text, not identity.
- `familyPath` is derived from a pinned Glottolog release.
- `countries` is a reviewed product mapping, not an unexamined import.
- The example values are illustrative until the inventory is researched.

### Audio clip

```json
{
  "id": "fleurs-sv-se-validation-123",
  "languageId": "swe",
  "source": "fleurs",
  "sourceRelease": "pinned-version-or-commit",
  "sourceRecordId": "123",
  "url": "resolved-or-proxied-url",
  "durationMs": 8400,
  "speakerKey": "dataset-specific-anonymous-key",
  "transcript": "stored for review but hidden during quiz",
  "license": "CC-BY-4.0",
  "attribution": "required attribution text",
  "qualification": {
    "rulesVersion": "audio-qualification-v1",
    "decodePassed": true,
    "durationPassed": true,
    "silencePassed": true,
    "clippingPassed": true,
    "integratedLufs": -23.1,
    "truePeakDbtp": -1.4,
    "outlierFlags": []
  }
}
```

### Audio report

```json
{
  "id": "generated-id",
  "occurredAt": "2026-08-04T12:00:00Z",
  "clipId": "fleurs-sv-se-validation-123",
  "category": "broken | silent | too-quiet | too-loud | wrong-audio | other",
  "note": "optional local note"
}
```

A report is local product feedback, not proof that the upstream dataset is wrong. Once reported, a clip is quarantined from future local selection until the report is cleared or the pack is replaced. The MVP sends no report or audio to a remote service.

### Attempt

```json
{
  "id": "generated-id",
  "occurredAt": "2026-08-02T12:00:00Z",
  "clipId": "fleurs-sv-se-validation-123",
  "correctLanguageId": "swe",
  "selectedLanguageId": "nor",
  "answerMode": "multiple-choice",
  "scopeId": "north-germanic",
  "responseTimeMs": 5100,
  "replayCount": 1,
  "wasCorrect": false
}
```

### General guide

```json
{
  "id": "profile-swe-v1",
  "kind": "language-profile",
  "languageIds": ["swe"],
  "title": "How to identify Swedish",
  "cues": [],
  "sources": [],
  "reviewStatus": "draft"
}
```

### Contrast guide

```json
{
  "id": "contrast-north-germanic-v1",
  "kind": "contrast-group",
  "languageIds": ["swe", "dan", "nor"],
  "title": "Swedish, Danish, and Norwegian",
  "cues": [],
  "sources": [],
  "reviewStatus": "draft"
}
```

### Pair note

```json
{
  "id": "pair-spa-tgl-v1",
  "kind": "pair-note",
  "languageIds": ["spa", "tgl"],
  "title": "Spanish and Tagalog",
  "cues": [],
  "sources": [],
  "reviewStatus": "draft"
}
```

### Guide cue

Each cue should answer "what can I actually listen for?"

```json
{
  "label": "cue name",
  "category": "phoneme | phonotactics | function-word | morphology | loanword | prosody",
  "claim": "A precise, testable statement",
  "howToHearIt": "A listener-facing explanation",
  "distinguishesFrom": ["other-language-id"],
  "examples": ["short example"],
  "caveat": "Dialect, register, speaker, or frequency limitation",
  "evidenceType": "reference | dictionary | corpus | native-speaker-observation",
  "sourceIds": ["source-id"],
  "confidence": "high | medium | exploratory"
}
```

## 8. Guide research and editorial policy

Guides may be drafted with an LLM, but they are repository content and must pass review before being shown as trusted guidance.

### Preferred evidence order

1. Linguistic grammars, phonology references, peer-reviewed sources, and reputable reference works.
2. Dictionaries and Wiktionary for word forms, pronunciation, and etymology, checked carefully.
3. Wikipedia for orientation and references, not as the only support for subtle claims.
4. Corpus evidence for claims about frequency or recurrence.
5. Reddit, Quora, and similar sources for clearly labeled native-speaker experience and candidate cues.

Community observations can suggest what to investigate. They should not be silently converted into universal linguistic facts.

### Required guide review questions

- Is the cue audible in ordinary speech?
- Is it frequent enough to help in a short clip?
- Does it distinguish the claimed languages?
- Could dialect or speaker variation invalidate it?
- Is the example correct and safe to reproduce?
- Does the source support the exact claim?
- Is a "feel" claim expressed as an observable feature?
- Is the cue useful without seeing the transcript?

### Prohibited content patterns

- Unsupported stereotypes about speakers or cultures.
- Claims that all speakers use a feature when it is regional or optional.
- Long copied passages from sources.
- Unattributed examples.
- Circular advice such as "it sounds Swedish."
- Pair-specific prose that adds nothing beyond the two general profiles.

## 9. Incremental proof-of-concept roadmap

Every numbered increment has exactly one primary capability. Do not combine adjacent increments.

### Increment 0 — Development shell

**Progress (2026-08-02):** Implemented the SvelteKit + TypeScript development shell with a static project page, build identifier, documented local command, type checking, and a minimal render test. Verification completed locally; no Increment 1 audio work was started.

**Primary capability:** The SvelteKit app starts locally and renders one static page.

**Proof of concept:** A page displaying the project name and a build identifier.

**Non-goals:** Audio, questions, answers, persistence, imported data, polished design.

**Acceptance checks:**

- A documented command starts the app.
- Type checking and one minimal automated test pass.
- The page renders without console errors.

**Stop point:** Demonstrate the static page and commit before adding audio.

### Increment 1 — One known audio fixture

**Progress (2026-08-02):** Implemented play and replay for one checked-in Swedish FLEURS fixture, with visible loading, ready, playing, ended, and useful error states. The fixture's pinned source identity, license, transcript, duration, and checksum are documented; no remote runtime fetching or quiz behavior was added.

**Primary capability:** Play and replay one short local audio fixture.

**Proof of concept:** A single play button and a visible loading/error state.

**Non-goals:** Remote fetching, random clips, language choices, scoring.

**Acceptance checks:**

- Playback works in the target browser.
- Replay works.
- A missing fixture produces a useful error rather than a broken page.

### Increment 2 — One remote FLEURS sample

**Progress (2026-08-02):** Implemented on-demand browser delivery of the same pinned Swedish FLEURS validation record used in Increment 1. The app requests fresh Dataset Viewer metadata, validates the record identity and revision before accepting its temporary signed audio URL, and exposes separate retryable timeout and general failure alerts. Direct browser playback, replay, timeout, failure, recovery, console, and network behavior were verified; no Increment 3 question behavior was added.

**Decisions and discoveries:**

- The original pinned repository stores validation audio inside a 186 MB archive, so it does not provide a practical stable per-record browser URL.
- The official Dataset Viewer row endpoint returns a temporary signed per-record asset URL whose path contains the pinned dataset revision. The app fetches fresh metadata instead of storing the expiring signature.
- Direct cross-origin delivery required no authentication in the tested browser. The metadata request returned HTTP 200 and the WAV media request returned HTTP 206, so browser range delivery works.
- One cold metadata request took approximately 16.8 seconds and the following audio response approximately 0.2 seconds. A warm fresh-page fetch began playback in approximately 1.3 seconds. The app currently bounds the complete audio-startup operation at 20 seconds; cold-start latency should be monitored before relying on this endpoint for a multi-question experience.
- A local proxy was not introduced because direct delivery succeeded. If latency or availability proves unreliable in later testing, the plan's proxy fallback remains a separate sub-increment.
- A later scaling check returned HTTP 401 for one-, two-, and three-row Dataset Viewer requests even though the public dataset API remained available. Increment 2b superseded this live delivery route.

**Primary capability:** Fetch and play one pinned remote FLEURS record.

**Proof of concept:** Replace the local fixture with one known dataset record while keeping the same player UI.

**Non-goals:** Random selection, multiple languages, caching, question flow.

**Questions this POC must answer:**

- Can the record be fetched reliably from the local app?
- Are CORS, authentication, range requests, or URL expiry problems present?
- Is startup latency acceptable?
- What attribution data must be retained?

**Acceptance checks:**

- The record plays after a fresh app start.
- Failure and timeout states are visible.
- Source, release, license, and record identity are documented.

**Fallback experiment:** If direct browser delivery is unreliable, test one minimal local proxy endpoint in a separate sub-increment before proceeding.

### Increment 2b — Verified three-clip local delivery cache

**Progress (2026-08-02):** Implemented a manifest-backed SvelteKit audio endpoint for three pinned Swedish FLEURS mirror files. The server downloads each clip once, validates byte length and SHA-256, stores it atomically under `.cache/audio`, shares concurrent requests, and serves browser byte ranges. The player prefetches clips 2 and 3 concurrently after clip 1 begins; no question or clip-selection flow was added.

**Primary capability:** Fetch three pinned clips once and serve them from a verified local cache.

**Proof of concept:** Play clip 1 through the local endpoint and prefetch clips 2 and 3 in parallel.

**Non-goals:** Answering questions, selecting clips, randomization, cache eviction, multiple languages, or a general manifest schema.

**Acceptance checks:**

- A cold request validates and stores the upstream bytes.
- Concurrent requests for one uncached clip share one download.
- Browser range requests receive HTTP 206.
- Clips 2 and 3 prefetch concurrently after clip 1 starts.
- A later request is served from disk without contacting upstream.

**Measured result:** Clip 1 took 2.19 seconds on a cold local range request and 8 ms on the following disk hit. Clips 2 and 3 completed concurrent cold downloads in 1.27 and 1.36 seconds, so their combined wall time was approximately 1.36 seconds rather than their 2.63-second sequential sum.

### Increment 2c — Benchmark-based startup progress

**Progress (2026-08-02):** Added a small startup progress bar that immediately prepares the current clip manifest in parallel. Its time-based estimate advances toward 95% using the measured cold-cache timings, then completes from the real fetch result. Playback becomes available when preparation settles; failed clips remain retryable on demand.

**Estimate:** Downloads use six concurrent requests. The first batch is budgeted at 2.2 seconds from the measured one-clip cold request; each additional batch adds 0.88 seconds, fitted to the measured 4.83-second wall time for 20 clips. This gives the current three-clip manifest one 2.2-second batch and a 20-clip manifest approximately 4.84 seconds.

**Primary capability:** Give the user visible, evidence-based feedback while initial quiz audio is prepared.

**Non-goals:** Exact byte-level progress, cache eviction, adaptive timing, question flow, or background loading beyond the current manifest.

### Increment 3 — Static two-language question

**Progress (2026-08-03):** Implemented one hard-coded Swedish-or-Norwegian question around the first prepared clip. The answer form uses native radio controls and a submit button, accepts one submission, focuses deterministic correct/incorrect feedback, and locks afterward. Public audio endpoints now use language-neutral clip IDs so the requested filename does not reveal the answer; pinned FLEURS source identity and transcripts remain documented outside the quiz UI. Playback, both feedback paths, focus behavior, locked controls, console state, type checking, tests, and the production build were verified; no Increment 4 question advancement was added.

**Primary capability:** Answer one hard-coded two-option question.

**Proof of concept:** Play one clip, choose Swedish or Norwegian, and see correct/incorrect feedback.

**Non-goals:** Next question, statistics, guides, remote manifests, adaptation.

**Acceptance checks:**

- The transcript and filename do not reveal the answer.
- Exactly one answer can be submitted.
- Feedback is deterministic and accessible by keyboard.

### Increment 4 — Advance through a fixed question list

**Progress (2026-08-03):** Implemented a fixed three-question sequence that uses each prepared clip once in order. Advancing pauses and clears the previous audio, resets the selected answer and feedback, focuses the next play button, and exposes the next clip only when played. A submitted answer is required before advancing, so a deliberate double-click cannot skip a question. The third submitted answer shows an explicit completion state without a next button. All three clip endpoints, correct and incorrect feedback, state reset, double-click protection, final behavior, console state, type checking, tests, and the production build were verified; no Increment 5 manifest contract was added.

**Primary capability:** Move from a completed question to the next question.

**Proof of concept:** A fixed sequence of three fixture questions.

**Non-goals:** Randomization, persistence, sophisticated scheduling.

**Acceptance checks:**

- State resets correctly between questions.
- Double-clicking cannot skip a question.
- End-of-sequence behavior is explicit.

### Increment 5 — Audio manifest contract

**Progress (2026-08-03):** Implemented a checked-in, server-only JSON manifest with two Swedish and two Danish FLEURS clips. Runtime validation requires language and clip identity, a pinned source release, safe source path, duration, byte length, SHA-256, license, and attribution; it rejects duplicate IDs, unknown language references, and missing required fields. Server delivery and quiz question creation now derive from the validated manifest, while the browser receives only neutral clip IDs and the fields needed for the quiz. The pinned mirror contains Danish but not Norwegian, so Danish is the second language for this contract proof; both Danish records were downloaded and their format, duration, byte length, and checksum were verified before inclusion. All four endpoints and answer mappings, the server-only bundle boundary, console state, type checking, tests, and the production build were verified; no Increment 6 selection script was added.

**Correction (2026-08-03):** The first Increment 5 manifest revision accidentally rebound the already-issued `quiz-clip-002` and `quiz-clip-003` IDs to different source records. That violated the stable-ID rule and could pair browser-cached audio with new labels. The original Swedish bindings for clips 1–3 are restored, the Danish records now use new IDs 4 and 5, an explicit regression test locks every issued ID to its source record, and audio responses use `private, no-store` so the server's verified disk cache remains authoritative. The current proof pack therefore contains three Swedish and two Danish clips.

**Primary capability:** Load quiz clips from a validated manifest.

**Proof of concept:** Represent two languages and two clips per language in a checked-in manifest.

**Non-goals:** Dataset harvesting, 100 languages, quality-review tooling.

**Acceptance checks:**

- Invalid or duplicate clip IDs fail validation.
- Every clip maps to a known language.
- Attribution and license fields are required.
- Quiz code no longer contains hard-coded clip metadata.

### Increment 6 — FLEURS selection script for one language

**Progress (2026-08-03):** Implemented a standard-library Python selector for the Danish `da_dk` training metadata pinned to canonical `google/fleurs` release `70bb2e84b976b7e960aa89f1c648e09c59f894dd`, metadata SHA-256 `770ba4a3e6a528f6b783d3f17c9f504f1c4f85d3c391da70c36b7092474a24b1`, and selection seed `20260803`. The script downloads metadata only, verifies its checksum, derives duration from the 16 kHz sample count, filters to 4–20 seconds, ranks rows deterministically, keeps at most one recording per source sentence, and writes exactly 20 candidates with transcripts, normalized transcripts, gender, and stable source identities. The canonical TSV does not expose a stable speaker identifier, so `speakerKey` is explicitly `null` and speaker metadata is marked unavailable rather than inferred. Online and offline runs reproduced byte-for-byte output with SHA-256 `3771a77972bdc662400de3ca3ab99a7a67d693933091ec0d00f786b7a646c950`; automated checks cover parsing, bounds, deduplication, metadata, checked-in output, and deterministic serialization. No candidate was automatically accepted and no Increment 7 review workflow was added.

**Correction (2026-08-03):** The candidate source moved from the training split to the pinned Danish test metadata (SHA-256 `84f731c8393f1ea0bcabee26ba6a9a797ec331b8ab4144054a2722955df803b6`) because the individual-file mirror exposes those records without downloading a multi-gigabyte archive. Selection now excludes any transcript/sample-count combination that cannot map one-to-one to a canonical record, includes exact sample counts, and produces deterministic output SHA-256 `8322fd1ddbf4bf6655039450e93ec959ed5043e6dcba647a0e683ba9809a08e2`.

**Primary capability:** Produce candidate manifest entries for one language from FLEURS.

**Proof of concept:** A repeatable script selects approximately 20 candidates for one target language for human review.

**Non-goals:** Automatic acceptance, all languages, Common Voice, audio normalization.

**Acceptance checks:**

- The source release and selection seed are pinned.
- Re-running with the same inputs is reproducible.
- Candidate metadata includes duration, transcript, speaker information when available, and stable source identity.

### Increment 7 — One-time Danish review calibration (completed)

**Original blocker (2026-08-03, superseded below):** The prepared FLEURS clips revealed repeated voices across apparently continuous recording sessions. In pair-focused practice this lets a user memorize the person instead of distinguishing the languages. The file-based review workflow was paused at 20 pending decisions because the canonical FLEURS TSV exposes no stable per-utterance speaker key. The resulting source experiment is recorded below. Do not infer or attempt to identify real people from their voices.

**Initial speaker-aware source experiment (2026-08-03, retained as fallback):** Common Voice was the viable path among the Danish sources first checked. Its official Scripted Speech schema exposes a hashed contributor key, and the Danish Common Voice 25 datasheet reports 300 speakers. A local selector is pinned to `cv-corpus-25.0-2026-03-09`, selects speakers before clips, emits at most one clip per contributor, hashes contributor IDs again into namespaced app-only `speakerKey` values, prevents duplicate sentences, and refuses to produce fewer than 20 candidates from 20 speakers. The current review exporter also implements the original 10-distinct-speaker gate. Synthetic Common Voice-format fixtures prove those original rules, but a real-data run requires a user account, explicit agreement to Mozilla Data Collective terms, and an API key; the app must not accept those terms for a user. Lingua Libre had only 6 Danish speakers and no 4–20-second clips in the public check, Danish VoxPopuli lacks a suitable small transcribed speaker-keyed pack, and the inspected TTS-Danish viewer exposed only 8 speaker IDs with strong source concentration. The 2026-08-04 recovery below replaces Common Voice as the immediate path and requires the exporter gate to be updated. Full evidence and links are recorded in `data/experiments/danish-speaker-variety.md`.

**Speaker-mapping recovery (2026-08-04):** The assumption that FLEURS speaker grouping was unavailable was too strong. Historical official FLEURS schema and loader revisions exposed an anonymous `speaker_id`, although FLEURS 2.0 removed it from the current public schema. SIB-FLEURS revision `cca3194c3b179faec8b67a05d1a8d4ab47390e7a` preserves original filename-to-`speaker_id` metadata under CC BY-SA 4.0 for a cleaned, FLORES-aligned subset. Its Danish test subset maps 465 of the canonical 930 test clips across three speakers, distributed 171, 150, and 144 clips. Exact filename joins covered 12 of the 20 then-current candidates: 3 from speaker 1, 5 from speaker 2, and 4 from speaker 3. This was sufficient evidence to resume Increment 7 without downloading the multi-gigabyte FLEURS archive or accepting Common Voice terms. The implementation needed to reselect from the 465 mapped records to create a balanced 20-candidate pool, pin and attribute the mapping revision, namespace the anonymous keys, and exclude unmapped records from diversity guarantees. Common Voice remains a later option if three FLEURS test speakers prove too recognizable across repeated sessions.

**Speaker-map implementation (2026-08-04):** Implemented the metadata-only recovery. A bounded fetcher verifies that SIB-FLEURS is still at the pinned revision before extracting the 465 Danish filename/grouping pairs into an attributed checked-in derivative with SHA-256 `c37917f3bd09c63ef5dbbc350ff0ca3a5a64e2861fbee90510eba120b3f8490b`. The FLEURS selector verifies both metadata inputs, excludes unmapped clips, namespaces speaker keys, prevents duplicate sentences, and deterministically emits 20 candidates interleaved across speakers with a `7/6/7` distribution. Candidate output SHA-256 is `845b47054c17d2c5e325fe94e8bf0b06ae97d60d11d2099fabc5fbdfa855a3c2`. The pending review file and verified local WAVs were regenerated for this exact pool. Export validation now requires all three speakers and caps each at four of the ten approvals. Focused tests cover pinned mapping extraction, missing/insufficient speaker mappings, namespaced keys, balanced selection, minimum approved diversity, and overrepresentation. No clip was approved or added to the live manifest.

**Human review and pack selection (2026-08-04):** The reviewer listened to all 20 prepared Danish candidates and found every clip acceptable for language and speech quality. Ten were retained as quality-approved reserves rather than discarded. The final exported fragment contains exactly 10 clips with a `3/4/3` speaker distribution. Selection preferred tighter within-speaker levels, shorter useful durations, and fewer samples at digital full scale while satisfying the diversity cap. Reviewer identity, ISO review date, every decision, reserve rationale, and audio integrity metadata are recorded. The fragment remains offline and has not changed the live quiz manifest.

**Loudness discovery (2026-08-04):** Repeated reviewer observations exposed a strong recording-level confound. Simple full-file `volumedetect` measurements averaged approximately -18.4 dBFS for Danish speaker group 3, -29.5 dBFS for group 2, and -39.6 dBFS for group 1. The roughly 21 dB separation between groups 3 and 1 was stable across the pool; several group-3 candidates also reached digital full scale. This does not invalidate the anonymous grouping, but it means raw volume can reinforce speaker identity and potentially leak the language label in pair practice. Original source audio must remain unchanged.

**Policy change (2026-08-04):** This review is a one-time calibration exercise, not the production workflow for later languages. Future packs trust the labels in their pinned datasets and are accepted through automated integrity, diversity, and acoustic qualification. There is no routine clip-by-clip human approval. Humans may inspect a small flagged tail or an entire source/speaker subgroup when its volume distribution is extreme. Failures that escape automation are handled through the local audio-reporting workflow. The historical review command and decisions remain reproducible evidence for designing and testing the automated rules.

**Primary capability:** Mark candidate clips accepted or rejected.

**Proof of concept:** Review one language down to 10 approved clips using a simple file-based workflow or minimal internal page.

**Non-goals:** Reviewing multiple languages, using this manual process as a scaling requirement, user-facing admin UI.

**Suggested rejection reasons:**

- Clipped or corrupt audio.
- Excessive silence or noise.
- Incorrect or uncertain language.
- Too short to identify.
- Excessively long.
- Duplicate sentence or speaker overrepresentation.
- Transcript or metadata leaks the answer through the UI.

**Acceptance checks:**

- Every reviewed candidate has a decision.
- Rejections retain a reason.
- Exactly 10 approved clips can be exported into the quiz manifest.
- The 10 approved clips span at least 3 anonymous speaker keys, with no speaker represented more than 4 times.
- Pair-focused export rejects missing speaker keys, fewer than 3 represented speakers, or speaker overrepresentation.

### Increment 7a — Automated Danish audio qualification

**Progress (2026-08-04):** Implemented a standard-library qualification pipeline backed by FFmpeg 8 EBU R128 analysis. It uses the completed review document only as a pinned audio-path/checksum index and never reads its human decisions. All 20 mapped Danish candidates pass byte length, SHA-256, PCM structure, decode, duration, silence, and full-scale-sample gates. The deterministic automatic selection contains 10 clips across the three speakers in a `4/3/3` distribution. The checked-in report records every measurement, check, rule, input and script checksum, tool version, subgroup summary, flag, and selection ID.

**Result (2026-08-04):** Speaker medians are -39.38, -28.28, and -18.27 LUFS, producing a 21.11 LU subgroup spread. The pipeline flags the quietest and loudest speaker subgroups for optional targeted inspection; no within-speaker loudness outlier was found. Five clips in the loudest subgroup contain full-scale samples and have positive true peak, although all remain below the conservative heavy-clipping failure ratio. Normalization is therefore recommended before live integration, but a cross-language target must not be inferred from Danish alone. Routine clips need no individual human approval.

**Primary capability:** Automatically qualify an entire Danish candidate pool and identify its acoustic extremes.

**Proof of concept:** Produce a machine-readable report for every mapped Danish candidate covering integrity, decoding, duration, silence, clipping, integrated loudness, true peak, diversity, and robust outlier flags.

**Non-goals:** Another language, individual human approval, changing the live manifest, choosing universal loudness thresholds from Danish alone.

**Acceptance checks:**

- Re-running with the same audio, tool versions, and rules produces the same measurements and decisions.
- Ordinary clips qualify without a person listening to them.
- The report identifies extreme clips and any anomalous speaker/source subgroup for optional targeted listening.
- Any derived normalization preserves original audio and records its recipe, provenance, byte length, and checksum.
- Export fails on corrupt audio, failed rules, missing provenance, or speaker-diversity violations.

### Increment 7b — Local audio reporting

**Progress (2026-08-04):** Implemented an in-browser report action for the current clip with the six planned categories and an optional note. Each report retains the stable clip ID, timestamp, category, and trimmed note in memory; the reported clip is quarantined from later questions in the session, and the quiz advances or completes without submitting an answer. A focused pure-state test proves that later duplicate uses of a quarantined clip are skipped. Reports are not sent to a server and intentionally disappear on reload; persistence remains Increment 10.

**Primary capability:** Report the current clip as unusable and continue the quiz.

**Proof of concept:** A report action offers broken, silent, too quiet, too loud, wrong audio, and other categories, then advances without scoring an answer.

**Non-goals:** Remote telemetry, a moderation dashboard, changing the upstream dataset, automatic global deletion.

**Acceptance checks:**

- The report records the stable clip ID, category, timestamp, and optional note without exposing the transcript.
- The reported question does not create a scored attempt.
- The clip is quarantined from subsequent selection for the current local installation.
- The user receives confirmation and can continue immediately.
- No report, note, or audio leaves the computer.

### Increment 8 — First five-language audio pack

**In-progress source decision (2026-08-04):** The example Norwegian path is not usable with the current delivery contract: the pinned individual-file mirror omits `nb_no`, while the official pinned FLEURS test audio is a roughly 233 MB archive rather than stable per-clip URLs. Dutch is also excluded from this proof because the pinned SIB-FLEURS Dutch test subset contains only two anonymous speakers, below the three-speaker gate. The bounded cluster is therefore Swedish, Danish, German, US English, and Finnish. All five exist in the pinned mirror and have at least three mapped speakers in SIB-FLEURS. Checked-in derived maps now record 372 Swedish, 465 Danish, 442 German, 320 English, and 461 Finnish mapped test clips.

**Progress (2026-08-04):** Completed the 15-clip five-language proof pack. A generalized builder verifies pinned FLEURS metadata and SIB-FLEURS maps, selects speakers before 20 candidates per language, excludes duplicate sentences and ambiguous transcript/byte-length identities, downloads only the 100-candidate pool, and records integrity, PCM, silence, clipping, integrated-loudness, true-peak, within-speaker, and subgroup results. Eighty-seven candidates pass all hard checks; the live export uses 15 passing clips with three distinct speakers per language. The fixed manifest interleaves the five languages across three rounds, so every clip is used once before completion.

**Normalization result (2026-08-04):** Selected source clips ranged from -53.99 to -18.50 LUFS. Cross-language crest-factor evidence supports a common -23 LUFS target with a -1 dBTP ceiling, so the server applies a recorded per-clip linear gain only after verifying the remote original. The 15 derived outputs measure from -23.15 to -22.99 LUFS and peak from -7.62 to -1.59 dBTP. Their derived byte lengths and SHA-256 values are independently pinned; originals remain unchanged. A runtime proof reproduced the checked-in normalized SHA-256 for `quiz-clip-006`, loaded all 15 clips, played the first clip, scored it, advanced cleanly, and produced no browser warnings or errors. IDs 1-5 are retired rather than rebound and remain locked to their original sources in `data/retired-audio-clips.json`. No Increment 9 attempt events were added.

**Primary capability:** Quiz across five languages using automatically qualified remote clips.

**Proof of concept:** Choose one useful contrast cluster, such as Swedish, Danish, Norwegian, German, and Dutch.

**Non-goals:** Full inventory, family filters, guides, persistence.

**Acceptance checks:**

- Each language has multiple qualified clips selected from pinned source data without individual human approval.
- Qualification records decode, duration, silence, clipping, integrated-loudness, true-peak, and speaker-diversity results for every selected clip.
- Robust per-source and per-speaker volume distributions identify extreme clips or subgroups for optional human review.
- No clip repeats until the small pool has been cycled, unless unavoidable.
- Network errors do not corrupt quiz state.

### Increment 9 — Attempt event model

**Primary capability:** Represent each submitted answer as a typed attempt event in memory.

**Proof of concept:** Show a temporary developer view of the current session's attempt events.

**Non-goals:** Saving to disk, dashboards, scheduling changes.

**Acceptance checks:**

- Each submission produces exactly one event.
- Correct language, selected language, clip, timing, and replay count are captured.
- Reloading the page may still erase events at this stage.

**Progress (2026-08-04):** Implemented typed, session-only attempt events and a collapsible developer view. A submitted answer appends one event containing stable question and clip IDs, correct and selected language IDs, answer mode, correctness, ISO timestamp, elapsed response time, and replay count; replay count means successful plays after the first successful play for that question. Timing begins when the prepared question is presented and resets on advancement. The existing synchronous submission guard prevents duplicate events, and reporting a clip still advances without creating an attempt. Unit tests cover event construction, derived correctness, and invalid measurements. Browser proof double-clicked the first submission after one replay and produced exactly `attempt-001` with replay count 1, then submitted the second question and produced exactly `attempt-002` with replay count 0. Events intentionally remain in memory and disappear on reload; SQLite persistence remains Increment 10.

### Increment 10 — SQLite persistence

**Primary capability:** Save and reload attempts locally.

**Proof of concept:** Submit answers, restart the app, and verify that attempts remain.

**Non-goals:** Profiles, cloud sync, statistics UI, adaptation.

**Acceptance checks:**

- Database location is documented.
- Schema creation and migration are repeatable.
- Interrupted or duplicate submissions do not create corrupt state.
- The user can inspect or export their own data through a documented developer procedure.
- Audio reports and local clip quarantines survive an app restart.

**Progress (2026-08-04):** Implemented schema-versioned local SQLite persistence for attempt events and audio reports. The server creates version 1 transactionally in `.data/language-identification-quiz.sqlite3` by default, supports a `LANGUAGE_QUIZ_DB_PATH` override, enables WAL journaling, and safely reruns migration setup. Browser-generated UUID record IDs are primary keys; client retry state reuses the same ID and inserts use conflict-safe no-ops, so double submissions and interrupted responses are idempotent. Runtime API validation checks timestamps, measurements, report categories, and derived correctness before writes. Page loading now restores attempts and reports, and every question advance consults the restored quarantine set. A developer endpoint exports schema version, attempts, and reports as JSON; the README documents export, read-only SQLite inspection, override, and reset procedures. Unit tests reopen the same database, verify migration repeatability, reload both record types, and prove duplicate inserts do not multiply rows. Manual proof saved an answer and audio report, restarted the server against the same file, reloaded the attempt, skipped the quarantined clip during navigation, and exported both records. Profiles, statistics, sync, and adaptation remain excluded for Increment 11 and later.

### Increment 11 — Basic performance summary

**Progress (2026-08-05):** Implemented a visible overall and per-language accuracy summary derived from the stored attempt events already loaded by the page. Before the first answer it shows a dedicated empty state. Afterward it shows correct/attempt totals, one-decimal percentage accuracy, and a table covering every current manifest language; supported languages without attempts remain visible as `No attempts`, and historical attempts for a language no longer in the manifest are retained under their stable ID. Every event counts, including repeated attempts for the same question, and an incorrect selection is attributed to the correct/tested language. The summary updates immediately after ordinary submissions and developer auto-answer actions. Pure unit tests cover empty data, repeated attempts, incorrect selections, percentage rounding, and historical IDs; server-rendered page tests cover both UI states. A live-browser proof was unavailable because the execution sandbox could not open a localhost listening port. No confusion matrix, scheduling, or achievements were added.

**Primary capability:** Display overall and per-language accuracy from stored attempts.

**Proof of concept:** A simple text/table summary; no charting library yet.

**Non-goals:** Confusion matrix, adaptive scheduling, achievements.

**Acceptance checks:**

- Empty-state behavior is clear.
- Calculations are covered by unit tests.
- Repeated attempts and incorrect selections are counted consistently.

### Increment 12 — Language inventory schema

**Primary capability:** Validate a small canonical language inventory.

**Proof of concept:** Add 10 researched languages with app ID, names, Glottocode, ISO code, variety notes, and source metadata.

**Non-goals:** Full top 100, Glottolog import automation, family selection UI.

**Acceptance checks:**

- IDs are unique and immutable.
- Every audio manifest language exists in the inventory.
- Ambiguities are documented rather than hidden.

**Progress (2026-08-15):** Completed the 10-language schema proof with permanent ISO-based app IDs for Swedish, Danish, German, English, Finnish, Norwegian Bokmål, Dutch, French, Spanish, and Russian. Each entry records its display and Glottolog names, Glottocode, ISO 639-3 code, Glottolog level, canonical record URL, reviewed variety notes, and an audio variety only when clips are actually live. Taxonomy metadata is pinned to Glottolog 5.3, including its exact languoid CSV URL and SHA-256, access date, attribution, and CC BY 4.0 license. Exact fixture tests lock all 10 ID-to-taxonomy mappings, while schema validation rejects duplicate IDs, duplicate taxonomy identifiers, missing variety decisions, and malformed source records. Server startup now rejects any audio-manifest language that is absent from the inventory or has a mismatched display name. The ambiguity record explicitly preserves US-only evidence under the broader English label and treats Norwegian Bokmål as Glottolog's dialect-level `norw1259` / ISO `nob`, not generic Norwegian; future languages make no audio-variety claim until clips exist. No family paths, scope UI, or broader inventory were added.

### Increment 13 — Pinned Glottolog family import

**Primary capability:** Derive family paths for the small inventory from a pinned Glottolog release.

**Proof of concept:** Generate and inspect paths for the 10-language sample.

**Non-goals:** Full inventory, country geography, family filter UI.

**Acceptance checks:**

- The release version and attribution are recorded.
- Re-running the import is deterministic.
- Manual exceptions are explicit and preserved.

### Increment 14 — Free-selection scope

**Primary capability:** Let the user choose an arbitrary set of eligible languages.

**Proof of concept:** Checkboxes for the small inventory, with a minimum of two selected languages.

**Non-goals:** Searchable answers, family/branch/country shortcuts, saved presets.

**Acceptance checks:**

- The quiz draws only from selected languages.
- Invalid one-language scopes cannot start.
- Changing scope has defined effects on an active quiz.

### Increment 15 — Family scope

**Primary capability:** Select all supported languages under one top-level Glottolog family.

**Proof of concept:** One family selector populated from imported taxonomy.

**Non-goals:** Subbranch selection, country scope, arbitrary family-tree browsing.

**Acceptance checks:**

- The resulting language set is previewed before starting.
- Families with fewer than two supported languages are disabled or explained.
- Selection uses identifiers, not string matching on names.

### Increment 16 — Subbranch scope

**Primary capability:** Select all supported descendants of a Glottolog subbranch.

**Proof of concept:** A small branch picker supporting the contrast cluster used earlier.

**Non-goals:** Country scope, full interactive taxonomy visualization.

**Acceptance checks:**

- Descendant calculation is tested.
- The UI distinguishes family, branch, language, and dialect levels.
- Large branches remain usable.

### Increment 17 — Country-language mapping

**Primary capability:** Resolve one selected country to supported languages spoken there.

**Proof of concept:** Use Sweden with a small manually reviewed mapping.

**Non-goals:** Border expansion, every country, automatic geospatial inference.

**Acceptance checks:**

- Mapping sources and editorial inclusion rules are documented.
- Official, regional, minority, and immigrant-language policy is explicit.
- The resolved language set is visible to the user.

### Increment 18 — Bordering-country expansion

**Primary capability:** Add languages from land-bordering countries.

**Proof of concept:** Expand Sweden to its land neighbors using a pinned border table.

**Non-goals:** Maritime borders, disputed-border UI, global rollout.

**Acceptance checks:**

- Neighbor relationships are symmetric where intended.
- Duplicate languages are removed by ID.
- Border and territory policy is tested and documented.

### Increment 19 — Multiple-choice distractor policy

**Primary capability:** Generate useful answer options for each question.

**Proof of concept:** For the five-language pack, select distractors from the active scope without duplicates.

**Non-goals:** Search mode, adaptive distractors, guides.

**Acceptance checks:**

- The correct language is always present exactly once.
- Option order is unbiased.
- Distractors never fall outside the active scope.
- The number of options is defined when the scope is small.

### Increment 20 — Searchable answer mode

**Primary capability:** Answer from a searchable list of all languages in the active scope.

**Proof of concept:** Keyboard-accessible search and selection over the current inventory.

**Non-goals:** Fuzzy multilingual aliases, adaptation, changing multiple-choice behavior.

**Acceptance checks:**

- Search handles names and approved aliases.
- Keyboard-only submission works.
- The mode is captured in attempt events.
- Search text cannot leak the correct answer.

### Increment 21 — One general identification guide

**Primary capability:** Show a researched general guide for one language after answering.

**Proof of concept:** A Swedish profile with structured cues, citations, caveats, and review status.

**Non-goals:** Contrast groups, pair notes, automatic guide choice, LLM generation pipeline.

**Acceptance checks:**

- Content validates against the guide schema.
- Only approved content appears in the normal quiz UI.
- Every factual cue has supporting source metadata.
- The guide remains understandable without linguistic training.

### Increment 22 — One contrast-group guide

**Primary capability:** Teach distinctions within one curated group.

**Proof of concept:** A Swedish–Danish–Norwegian guide organized by audible contrasts.

**Non-goals:** Pair-specific notes, automatic group discovery, all language families.

**Acceptance checks:**

- Each cue states which languages it distinguishes.
- Claims include dialect and frequency caveats.
- The guide avoids duplicating general profiles without adding contrastive value.

### Increment 23 — One exceptional pair note

**Primary capability:** Add focused guidance for one worthwhile cross-family confusion.

**Proof of concept:** Spanish–Tagalog, including carefully qualified Spanish-loanword guidance.

**Non-goals:** Generating every pair, mining user data, automatic publication.

**Acceptance checks:**

- The note explains why the confusion is plausible.
- It adds information beyond both general profiles.
- Loanword claims have appropriate etymological or lexical support.

### Increment 24 — Guide fallback resolver

**Primary capability:** Select the most relevant available guide after a wrong answer.

**Proof of concept:** Resolve in this order: exact pair note, shared contrast group, two general profiles.

**Non-goals:** Generating content, adaptive scheduling, recommendations based on all history.

**Acceptance checks:**

- Resolution order has deterministic unit tests.
- Missing or draft guides fail gracefully.
- A correct answer still offers the correct language's general guide when available.

### Increment 25 — Confusion matrix

**Primary capability:** Aggregate wrong answers by correct/selected language pair.

**Proof of concept:** A simple table showing the user's most common directional confusions.

**Non-goals:** Changing question selection, charts, guide generation.

**Acceptance checks:**

- Swedish→Norwegian is distinct from Norwegian→Swedish in raw data.
- A combined symmetric view may be derived but does not replace directional counts.
- Aggregation is tested against fixture attempts.

### Increment 26 — Adaptive language weighting

**Primary capability:** Increase practice frequency for languages with weak performance.

**Proof of concept:** A documented, deterministic weighting formula using accuracy and recency.

**Non-goals:** Adaptive distractors, full spaced repetition, hidden machine learning.

**Safety constraints:**

- Preserve a configurable amount of broad review.
- Cap weights so one weak language cannot monopolize the session.
- Make the chosen language and weight inspectable in developer mode.

**Acceptance checks:**

- Simulations show weak languages appearing more often.
- New languages still appear.
- A fixed random seed produces a reproducible test sequence.

### Increment 27 — Adaptive confusion-pair practice

**Primary capability:** Prefer known confusion partners as multiple-choice distractors or targeted mini-sessions.

**Proof of concept:** Repeated Swedish/Norwegian confusion raises the probability of practicing that contrast.

**Non-goals:** Altering language weighting in the same increment, content generation, opaque personalization.

**Acceptance checks:**

- The existing language-weighting behavior remains covered by regression tests.
- Pair emphasis decays or relaxes after improvement.
- The user can start a normal non-adaptive session.

### Increment 28 — Ten-language vertical slice

**Primary capability:** Operate the complete researched workflow across 10 languages.

**Proof of concept:** Ten languages, 10 automatically qualified clips each, scopes relevant to them, stored progress, general guides, selected contrast groups, and adaptation.

This is an integration milestone rather than permission to build missing major features together. It may begin only after the required individual increments exist.

**Acceptance checks:**

- A new local installation can be set up from documentation.
- At least 100 clips are attributable and reviewed.
- A multi-session manual test completes without corrupt state.
- Guide coverage and fallback behavior are audited.
- Performance is acceptable on a normal local connection.

### Increment 29 — Expand inventory to 25 languages

**Primary capability:** Prove that content and audio workflows scale beyond the pilot.

**Non-goals:** Jumping directly to 100, accounts, deployment.

**Acceptance checks:**

- The import/review process does not require code edits per language.
- Missing FLEURS coverage has an explicit fallback decision.
- Time spent per language and guide is measured.

### Increment 30 — Expand inventory to 50 languages

**Primary capability:** Stress-test taxonomy, country mapping, search, and guide fallback coverage.

**Non-goals:** New quiz modes or account features.

**Acceptance checks:**

- Search remains responsive.
- Taxonomy exceptions are manageable and documented.
- Guide gaps produce useful general fallback rather than blank screens.

### Increment 31 — Expand inventory to 100 languages

**Primary capability:** Complete the frozen initial language inventory and approved clip pack.

**Non-goals:** Cloud profiles, social features, mobile-native apps.

**Acceptance checks:**

- Every language has a reviewed identity record and audio-variety note.
- Target clip counts and any exceptions are documented.
- Every clip has provenance and license metadata.
- Every language has at least an approved general guide or an explicit editorial exception.

## 10. Testing strategy

Testing should grow with behavior, not anticipate the entire future app.

### Unit tests

- Manifest and content schema validation.
- Quiz state transitions.
- Attempt aggregation.
- Taxonomy descendant resolution.
- Country and border expansion.
- Guide fallback resolution.
- Scheduling weights and caps.

### Integration tests

- Loading a manifest and producing a question.
- Submitting an answer and saving exactly one attempt.
- Restarting and reading SQLite state.
- Resolving a wrong answer to the appropriate guide.

### Browser tests

Add only after the relevant behavior exists:

- Audio loading, play, replay, and failure.
- Keyboard answer flow.
- Next-question state reset.
- Scope selection.
- Searchable answer mode.

### Content tests

- IDs and cross-references resolve.
- Approved guides contain sources and caveats.
- Draft guides do not appear in the normal UI.
- Audio transcripts never render in quiz mode.
- Licenses and required attribution are available.

### Manual editorial QA

Pinned source datasets are trusted for clip labels. Routine clips do not require individual human approval: automated qualification checks integrity and acoustic measurements, then flags statistically extreme clips or source/speaker subgroups for targeted listening. User reports provide the fallback for defects that escape the pipeline. Educational guides still require human editorial review because their claims and examples cannot be validated by audio integrity checks.

## 11. Observability for a local app

Keep debugging transparent and privacy-preserving.

- Log clip ID, source, fetch duration, and failure category; do not log audio bytes.
- Store local audio reports with clip ID, category, timestamp, and optional note; do not send them remotely.
- Expose aggregate qualification metrics and outlier flags by pinned source, locale, split, and speaker/source key in a developer report.
- Provide an opt-in developer view of question selection and scheduler weights.
- Record content and data schema versions with attempts where migrations may affect interpretation.
- Make the SQLite path and reset/export procedures explicit.
- Do not add analytics or remote telemetry to the MVP.

## 12. Performance targets for proofs of concept

Initial targets, subject to measurement:

- App shell interactive within 2 seconds on the development machine.
- Cached clip begins playback within 300 ms.
- Uncached clip normally begins playback within 2 seconds on a typical broadband connection.
- Search interaction feels immediate for 100 languages.
- Advancing to the next question does not wait for nonessential statistics work.

Preload at most the next selected clip after the current question is stable. Do not build sophisticated caching until measurements show a need.

## 13. Accessibility and privacy baseline

- Every quiz action must be keyboard accessible.
- Do not rely on color alone for correct/incorrect feedback.
- Respect reduced-motion preferences.
- Provide visible audio loading and failure states.
- Do not show transcripts before an answer.
- Store progress only on the user's computer during the MVP.
- Do not collect names, email addresses, or remote analytics.
- Document how to back up, export, and delete local progress when persistence is added.

## 14. Out of scope for the first local MVP

- User accounts and cloud synchronization.
- Runtime LLM calls.
- Multiplayer or leaderboards.
- Native mobile applications.
- A native macOS codebase.
- Speech recognition or automatic transcript grading.
- Automatically publishing unreviewed guide content.
- Exhaustive guides for every language pair.
- Arbitrary live sampling from entire speech corpora.
- Offline distribution of every upstream dataset.

## 15. Risks and early experiments

| Risk | Earliest experiment | Possible response |
| --- | --- | --- |
| Upstream audio URLs are slow or unstable | Increment 2 | Local proxy/cache or small hosted derivative pack, subject to license |
| FLEURS does not match the top-100 inventory | Inventory audit after Increment 12 | Supplement with Common Voice or document replacements |
| Read speech is too uniform | Five-language pack review | Mix in reviewed spontaneous/community recordings later |
| Voice identity leaks the language label | Speaker-aware Danish source experiment before completing Increment 7 | Select only speaker-mapped clips, require at least 3 speakers with a 4-of-10 cap, balance both sides of each pair, and rotate speakers during a session |
| Volume or recording conditions leak speaker/language identity | Automated qualification proof before Increment 8 | Measure loudness and true peak, compare robust distributions by source/speaker subgroup, normalize reproducibly where needed, and inspect only flagged tails or anomalous subgroups |
| A broken or unsuitable clip passes automation | Increment 7b | Let the user report and locally quarantine the clip, then retain the stable clip ID for later pack maintenance |
| Language labels hide dialect differences | Inventory schema POC | Show variety metadata and avoid unsupported broad claims |
| Country-language mapping becomes political or huge | Sweden-only POC | Publish a narrow inclusion policy and allow reviewed overrides |
| Guide claims are hard to verify | One-guide POC | Tighten schema, evidence labels, and editorial checklist |
| Adaptive practice becomes repetitive | Scheduler simulation | Add weight caps and guaranteed exploration |
| Ten clips cause memorization | Ten-language vertical slice | Increase clips only for affected languages after measurement |
| SQLite complicates early UI work | In-memory event POC first | Delay persistence until event semantics are stable |

## 16. Definition of done for the local MVP

The MVP is done when:

- The frozen supported inventory is available with explicit variety decisions.
- Each supported language has an automatically qualified set of clips from a pinned trusted dataset or a documented exception.
- Users can report an unusable clip, skip it without affecting their score, and prevent it from being selected again locally.
- The user can create free, family, subbranch, and country-plus-neighbor scopes.
- Both multiple-choice and searchable answer modes work.
- Attempts survive app restarts in a local SQLite database.
- The user can see performance summaries and major confusions.
- Approved general guides exist, with contrast and pair notes where editorially valuable.
- Wrong answers resolve to the best available educational material.
- Adaptive practice increases useful repetition without eliminating variety.
- Setup, data provenance, attribution, backup, export, and deletion are documented.
- Automated checks and a complete manual quiz run pass.

## 17. Instructions for future LLM agents

Before changing code:

1. Read this entire document.
2. Inspect the repository and current test status.
3. Identify the earliest incomplete increment.
4. Propose or implement only that increment unless the user explicitly chooses another.
5. Preserve unrelated user changes.

In every implementation handoff, report:

- The one primary capability implemented.
- Files changed.
- Tests and manual proof performed.
- Known limitations.
- The next single increment, without silently beginning it.

Do not:

- Combine adjacent roadmap increments into one change.
- Add packages for speculative future use.
- Populate large generated datasets before validating the small workflow.
- Treat an LLM-generated linguistic statement as verified.
- change stable language IDs casually.
- Fetch or expose a transcript in a way that reveals the answer.
- Begin the 100-language expansion before the 10-, 25-, and 50-language gates pass.

When blocked, record the precise failed assumption and build the smallest experiment that resolves it. Prefer evidence from a running proof of concept over architectural speculation.

## 18. Immediate next action

Implement Increment 13 only: derive deterministic family paths for the 10-language proof inventory from the already pinned Glottolog 5.3 release. Record attribution, preserve the reviewed language and variety decisions, and make any manual exception explicit and reproducible. Stop before adding country geography, family-selection UI, free-selection UI, or expanding the inventory.
