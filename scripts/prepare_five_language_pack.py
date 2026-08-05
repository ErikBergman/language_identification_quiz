#!/usr/bin/env python3
"""Build the first five-language pack from pinned FLEURS sources.

The script selects speakers before clips, downloads only the selected candidate
pool, applies the automated integrity/acoustic checks, and exports three
speaker-distinct live clips per language. Transcripts stay in the offline
candidate file and never enter the live manifest.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import statistics
import sys
import time
import urllib.error
import urllib.request
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import qualify_fleurs_audio as audio_quality

FLEURS_DATASET = "google/fleurs"
FLEURS_RELEASE = "70bb2e84b976b7e960aa89f1c648e09c59f894dd"
SIB_DATASET = "WueNLP/sib-fleurs"
SIB_RELEASE = "cca3194c3b179faec8b67a05d1a8d4ab47390e7a"
MIRROR_DATASET = "FluidInference/fleurs-full"
MIRROR_RELEASE = "1cca811bb8ea4d370345f108f00518167040282c"
SPLIT = "test"
SEED = 20_260_804
CANDIDATES_PER_LANGUAGE = 20
LIVE_CLIPS_PER_LANGUAGE = 3
MIN_SPEAKERS = 3
MAX_CANDIDATE_SPEAKERS = 5
MIN_DURATION_MS = 4_000
MAX_DURATION_MS = 20_000
SAMPLE_RATE_HZ = 16_000
RULES_VERSION = "five-language-audio-qualification-v1"
NORMALIZATION_TARGET_LUFS = -23.0
NORMALIZATION_MAX_TRUE_PEAK_DBTP = -1.0
USER_AGENT = "language-identification-quiz-five-language-pack/1"

DEFAULT_CANDIDATES = Path("data/candidates/five-language-fleurs-test.json")
DEFAULT_QUALIFICATION = Path("data/qualification/five-language-fleurs-test.json")
DEFAULT_MANIFEST = Path("data/approved/five-language-fleurs-test.manifest.json")
DEFAULT_AUDIO_DIR = Path(".cache/five-language-pack")
DEFAULT_NORMALIZED_AUDIO_DIR = Path(".cache/five-language-pack-normalized")
SCRIPT_PATH = Path("scripts/prepare_five_language_pack.py")


@dataclass(frozen=True)
class LanguageSpec:
    language_id: str
    name: str
    locale: str
    sib_config: str
    metadata_sha256: str
    transcript_index_sha256: str
    speaker_map_sha256: str

    @property
    def speaker_map_path(self) -> Path:
        return Path(
            f"data/source-metadata/sib-fleurs-{self.sib_config}-test-speakers.json"
        )


LANGUAGES = (
    LanguageSpec(
        "swe",
        "Swedish",
        "sv_se",
        "swe_Latn",
        "55f48c5385a6e5fb8a62ea90212c04b005e2f77d7bd8fcf20bc3a5bda223aae2",
        "a352468edef7d899d3ab8d902852931eca32be13549b782ccbafdb31702d7aa9",
        "128f73978f7de48d7689f276c2e57ecb863a4f8cd6038f551ab9421c088b5514",
    ),
    LanguageSpec(
        "dan",
        "Danish",
        "da_dk",
        "dan_Latn",
        "84f731c8393f1ea0bcabee26ba6a9a797ec331b8ab4144054a2722955df803b6",
        "9d0d556fa07f9d604db4617d600c7fe069e750b867f1cfdd32a08357c79f80c5",
        "c37917f3bd09c63ef5dbbc350ff0ca3a5a64e2861fbee90510eba120b3f8490b",
    ),
    LanguageSpec(
        "deu",
        "German",
        "de_de",
        "deu_Latn",
        "82fab72c58a347345675c238f2492bb997105a4ab45d69e2a2b34ed29082fa97",
        "989cf2fbf21d1066d63b47fa012ec72b21741e460adaa9f007a5347fe74c02e0",
        "05b081b540f8705f80e96fa56a10a069c125388eecd1faecd7526e22660bc922",
    ),
    LanguageSpec(
        "eng",
        "English",
        "en_us",
        "eng_Latn",
        "74c046239374deeb60fa63f258f907388093a32bcaa3140965f70ef05c79f7ca",
        "fcd41997fbec03a8f0c068bf8e914dbf89c31406cfed19af2f21d8dca5b78388",
        "1746beeddeb97d610d4afc0fd3cc3c803e73e197602e8dfdb0c2de46ad223220",
    ),
    LanguageSpec(
        "fin",
        "Finnish",
        "fi_fi",
        "fin_Latn",
        "7616a61077e705067b36fc43d9042943fc306bf6a62022c13b0ca45e926f6c9d",
        "91790883c86a59145432341792c9c86576e4b3749ed91551e234e124a46968c7",
        "51fed145308418ffa36bb538f8fff1051fade4e298ab734ebce339802fde3166",
    ),
)


class PackError(ValueError):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def request_bytes(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code not in (429, 502, 503) or attempt == 3:
                raise
            time.sleep(2 ** (attempt + 1))
    raise RuntimeError("unreachable")


def load_pinned_input(
    local_path: Path | None, url: str, expected_sha256: str, label: str
) -> bytes:
    data = local_path.read_bytes() if local_path and local_path.is_file() else request_bytes(url)
    actual = sha256_bytes(data)
    if actual != expected_sha256:
        raise PackError(f"{label} SHA-256 mismatch: expected {expected_sha256}, got {actual}")
    return data


def parse_metadata(data: bytes, spec: LanguageSpec) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    text = data.decode("utf-8")
    for index, fields in enumerate(
        csv.reader(text.splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE)
    ):
        if len(fields) != 7:
            raise PackError(f"{spec.locale} metadata row {index} has {len(fields)} fields")
        sentence_id, filename, transcript, normalized, _phonemes, samples, gender = fields
        try:
            num_samples = int(samples)
        except ValueError as error:
            raise PackError(f"{spec.locale} metadata row {index} has invalid samples") from error
        rows.append(
            {
                "rowIndex": index,
                "sentenceId": sentence_id,
                "sourceFilename": filename,
                "transcript": transcript,
                "normalizedTranscript": normalized,
                "numSamples": num_samples,
                "durationMs": round(num_samples / SAMPLE_RATE_HZ * 1_000),
                "gender": gender.lower(),
            }
        )
    if not rows:
        raise PackError(f"{spec.locale} metadata is empty")
    return rows


def load_speaker_map(spec: LanguageSpec) -> dict[str, int]:
    path = spec.speaker_map_path
    if sha256_file(path) != spec.speaker_map_sha256:
        raise PackError(f"{path} does not match its pinned SHA-256")
    document = json.loads(path.read_text(encoding="utf-8"))
    source = document.get("source") if isinstance(document, dict) else None
    expected = {
        "dataset": SIB_DATASET,
        "sourceRelease": SIB_RELEASE,
        "config": spec.sib_config,
        "split": SPLIT,
        "license": "CC-BY-SA-4.0",
    }
    if not isinstance(source, dict) or any(source.get(key) != value for key, value in expected.items()):
        raise PackError(f"{path} has unexpected provenance")
    records = document.get("records")
    if not isinstance(records, list):
        raise PackError(f"{path} has no records")
    mapping = {
        row["sourceFilename"]: row["speakerId"]
        for row in records
        if isinstance(row, dict)
        and isinstance(row.get("sourceFilename"), str)
        and isinstance(row.get("speakerId"), int)
    }
    if len(mapping) != len(records) or len(mapping) != source.get("recordCount"):
        raise PackError(f"{path} contains invalid or duplicate records")
    return mapping


def deterministic_rank(identity: str) -> str:
    return hashlib.sha256(f"{SEED}:{identity}".encode("utf-8")).hexdigest()


def select_candidates(
    rows: list[dict[str, object]], speaker_map: dict[str, int], spec: LanguageSpec
) -> list[dict[str, object]]:
    review_identity_counts = Counter(
        (str(row["normalizedTranscript"]), int(row["numSamples"])) for row in rows
    )
    eligible_by_speaker: dict[int, list[dict[str, object]]] = defaultdict(list)
    for row in rows:
        speaker_id = speaker_map.get(str(row["sourceFilename"]))
        duration = int(row["durationMs"])
        if (
            speaker_id is not None
            and MIN_DURATION_MS <= duration <= MAX_DURATION_MS
            and review_identity_counts[
                (str(row["normalizedTranscript"]), int(row["numSamples"]))
            ]
            == 1
        ):
            eligible_by_speaker[speaker_id].append(row)

    viable_speakers = [
        speaker for speaker, speaker_rows in eligible_by_speaker.items() if len(speaker_rows) >= 4
    ]
    viable_speakers.sort(key=lambda speaker: (deterministic_rank(f"{spec.locale}:speaker:{speaker}"), speaker))
    selected_speakers = viable_speakers[:MAX_CANDIDATE_SPEAKERS]
    if len(selected_speakers) < MIN_SPEAKERS:
        raise PackError(f"{spec.locale} has only {len(selected_speakers)} viable speakers")

    ranked_by_speaker = {
        speaker: sorted(
            eligible_by_speaker[speaker],
            key=lambda row: (
                deterministic_rank(
                    f"{spec.locale}:{row['sentenceId']}:{row['sourceFilename']}"
                ),
                str(row["sourceFilename"]),
            ),
        )
        for speaker in selected_speakers
    }
    positions = {speaker: 0 for speaker in selected_speakers}
    selected_by_speaker: Counter[int] = Counter()
    selected_sentence_ids: set[str] = set()
    selected: list[dict[str, object]] = []
    while len(selected) < CANDIDATES_PER_LANGUAGE:
        made_progress = False
        minimum_count = min(selected_by_speaker.values(), default=0)
        for speaker in selected_speakers:
            if selected_by_speaker[speaker] > minimum_count:
                continue
            ranked = ranked_by_speaker[speaker]
            while (
                positions[speaker] < len(ranked)
                and str(ranked[positions[speaker]]["sentenceId"]) in selected_sentence_ids
            ):
                positions[speaker] += 1
            if positions[speaker] >= len(ranked):
                continue
            row = dict(ranked[positions[speaker]])
            positions[speaker] += 1
            row["speakerId"] = speaker
            selected.append(row)
            selected_sentence_ids.add(str(row["sentenceId"]))
            selected_by_speaker[speaker] += 1
            made_progress = True
            if len(selected) == CANDIDATES_PER_LANGUAGE:
                break
        if not made_progress:
            # A depleted speaker must not prevent the remaining viable speakers
            # from completing the bounded pool.
            available = [
                speaker
                for speaker in selected_speakers
                if positions[speaker] < len(ranked_by_speaker[speaker])
            ]
            if not available:
                break
            speaker = min(
                available,
                key=lambda item: (selected_by_speaker[item], selected_speakers.index(item)),
            )
            row = dict(ranked_by_speaker[speaker][positions[speaker]])
            positions[speaker] += 1
            if str(row["sentenceId"]) in selected_sentence_ids:
                continue
            row["speakerId"] = speaker
            selected.append(row)
            selected_sentence_ids.add(str(row["sentenceId"]))
            selected_by_speaker[speaker] += 1

    if len(selected) != CANDIDATES_PER_LANGUAGE:
        raise PackError(
            f"{spec.locale} produced {len(selected)} candidates; "
            f"expected {CANDIDATES_PER_LANGUAGE}"
        )

    selected.sort(key=lambda row: deterministic_rank(f"{spec.locale}:{row['sourceFilename']}"))
    return selected


def parse_transcript_index(data: bytes, spec: LanguageSpec) -> dict[str, str]:
    entries: dict[str, str] = {}
    for line_number, line in enumerate(data.decode("utf-8").splitlines(), start=1):
        try:
            mirror_id, transcript = line.split(" ", 1)
        except ValueError as error:
            raise PackError(f"{spec.locale} mirror transcript line {line_number} is invalid") from error
        if mirror_id in entries:
            raise PackError(f"{spec.locale} mirror transcript duplicates {mirror_id}")
        entries[mirror_id] = transcript
    return entries


def fetch_mirror_file_sizes(spec: LanguageSpec) -> dict[str, int]:
    next_url: str | None = (
        f"https://huggingface.co/api/datasets/{MIRROR_DATASET}/tree/"
        f"{MIRROR_RELEASE}/{spec.locale}?recursive=true&expand=false&limit=100"
    )
    files: dict[str, int] = {}
    page_count = 0
    while next_url:
        request = urllib.request.Request(next_url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=90) as response:
            page = json.loads(response.read())
            link = response.headers.get("Link", "")
        if not isinstance(page, list):
            raise PackError(f"{spec.locale} mirror tree returned a non-list page")
        for item in page:
            path = item.get("path") if isinstance(item, dict) else None
            size = item.get("size") if isinstance(item, dict) else None
            if isinstance(path, str) and path.endswith(".wav") and isinstance(size, int):
                files[path] = size
        match = re.search(r'<([^>]+)>; rel="next"', link)
        next_url = match.group(1) if match else None
        page_count += 1
        if page_count > 20:
            raise PackError(f"{spec.locale} mirror tree exceeded its pagination bound")
    if not files:
        raise PackError(f"{spec.locale} mirror tree contains no WAV files")
    return files


def build_candidate_rows(
    selected: list[dict[str, object]],
    transcripts: dict[str, str],
    file_sizes: dict[str, int],
    spec: LanguageSpec,
) -> list[dict[str, object]]:
    mirror_ids_by_identity: dict[tuple[str, int], list[str]] = defaultdict(list)
    for mirror_id, transcript in transcripts.items():
        source_path = f"{spec.locale}/{mirror_id}.wav"
        size = file_sizes.get(source_path)
        if size is not None:
            mirror_ids_by_identity[(transcript, size)].append(mirror_id)
    output: list[dict[str, object]] = []
    for row in selected:
        expected_bytes = 44 + int(row["numSamples"]) * 2
        matches = mirror_ids_by_identity.get(
            (str(row["normalizedTranscript"]), expected_bytes), []
        )
        if len(matches) != 1:
            raise PackError(
                f"{spec.locale} canonical record {row['sourceFilename']} resolved to "
                f"{len(matches)} mirror records; expected 1"
            )
        mirror_id = matches[0]
        source_record_id = Path(str(row["sourceFilename"])).stem
        output.append(
            {
                "id": f"candidate-fleurs-{spec.locale}-test-{source_record_id}",
                "languageId": spec.language_id,
                "source": "fleurs",
                "sourceRelease": FLEURS_RELEASE,
                "sourceConfig": spec.locale,
                "sourceSplit": SPLIT,
                "sourceRecordId": source_record_id,
                "sourceSentenceId": row["sentenceId"],
                "sourceFilename": row["sourceFilename"],
                "mirrorSourcePath": f"{spec.locale}/{mirror_id}.wav",
                "numSamples": row["numSamples"],
                "durationMs": row["durationMs"],
                "transcript": row["transcript"],
                "normalizedTranscript": row["normalizedTranscript"],
                "speakerKey": f"fleurs:{spec.locale}:{row['speakerId']}",
                "gender": row["gender"],
            }
        )
    return output


def acquire_audio(candidate: dict[str, object], audio_dir: Path) -> Path:
    source_path = str(candidate["mirrorSourcePath"])
    destination = audio_dir / source_path
    expected_bytes = 44 + int(candidate["numSamples"]) * 2
    if not destination.is_file() or destination.stat().st_size != expected_bytes:
        url = (
            f"https://huggingface.co/datasets/{MIRROR_DATASET}/resolve/"
            f"{MIRROR_RELEASE}/{source_path}"
        )
        data = request_bytes(url)
        if len(data) != expected_bytes:
            raise PackError(
                f"{source_path} has {len(data)} bytes; expected {expected_bytes}"
            )
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
    return destination


def qualify_language(
    candidates: list[dict[str, object]], audio_dir: Path, ffmpeg: str
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    clips: list[dict[str, object]] = []
    by_speaker: dict[str, list[dict[str, object]]] = defaultdict(list)
    for candidate in candidates:
        path = acquire_audio(candidate, audio_dir)
        pcm = audio_quality.measure_pcm(path)
        loudness = audio_quality.measure_loudness(path, ffmpeg)
        expected_bytes = 44 + int(candidate["numSamples"]) * 2
        checks = {
            "decodePassed": True,
            "byteLengthMatches": path.stat().st_size == expected_bytes,
            "sampleRateMatches": pcm["sampleRateHz"] == SAMPLE_RATE_HZ,
            "channelCountMatches": pcm["channels"] == 1,
            "sampleWidthMatches": pcm["bitsPerSample"] == 16,
            "durationMatchesMetadata": pcm["durationMs"] == candidate["durationMs"],
            "durationWithinBounds": MIN_DURATION_MS <= int(pcm["durationMs"]) <= MAX_DURATION_MS,
            "notEffectivelySilent": float(pcm["silentWindowRatio"])
            < audio_quality.MAX_SILENCE_WINDOW_RATIO,
            "notHeavilyClipped": float(pcm["fullScaleSampleRatio"])
            <= audio_quality.MAX_FULL_SCALE_SAMPLE_RATIO,
        }
        flags: list[str] = []
        if loudness["truePeakDbtp"] > 0:
            flags.append("positive-true-peak")
        if int(pcm["fullScaleSampleCount"]) > 0:
            flags.append("full-scale-samples-present")
        clip = {
            "candidateId": candidate["id"],
            "languageId": candidate["languageId"],
            "sourceRecordId": candidate["sourceRecordId"],
            "speakerKey": candidate["speakerKey"],
            "audio": {
                "sourceDataset": MIRROR_DATASET,
                "sourceRelease": MIRROR_RELEASE,
                "sourcePath": candidate["mirrorSourcePath"],
                "byteLength": path.stat().st_size,
                "sha256": sha256_file(path),
            },
            "measurements": {**pcm, **loudness},
            "checks": checks,
            "qualified": all(checks.values()),
            "outlierFlags": flags,
            "reviewRecommended": False,
        }
        clips.append(clip)
        by_speaker[str(candidate["speakerKey"])].append(clip)

    subgroup_rows: list[dict[str, object]] = []
    medians: dict[str, float] = {}
    for speaker in sorted(by_speaker):
        speaker_clips = by_speaker[speaker]
        levels = [float(clip["measurements"]["integratedLufs"]) for clip in speaker_clips]
        scores = audio_quality.modified_z_scores(levels)
        for clip, score in zip(speaker_clips, scores, strict=True):
            clip["withinSpeakerLoudnessModifiedZ"] = round(score, 3)
            if abs(score) > audio_quality.WITHIN_SPEAKER_MODIFIED_Z_THRESHOLD:
                clip["outlierFlags"].append(
                    "within-speaker-loudness-high" if score > 0 else "within-speaker-loudness-low"
                )
        median = round(statistics.median(levels), 2)
        medians[speaker] = median
        for clip in speaker_clips:
            clip["speakerMedianIntegratedLufs"] = median
        subgroup_rows.append(
            {
                "speakerKey": speaker,
                "clipCount": len(speaker_clips),
                "medianIntegratedLufs": median,
                "minIntegratedLufs": round(min(levels), 2),
                "maxIntegratedLufs": round(max(levels), 2),
                "flags": [],
                "reviewRecommended": False,
            }
        )

    quietest = min(medians, key=lambda key: (medians[key], key))
    loudest = max(medians, key=lambda key: (medians[key], key))
    spread = medians[loudest] - medians[quietest]
    if spread >= audio_quality.SUBGROUP_LOUDNESS_SPREAD_THRESHOLD_LU:
        for row in subgroup_rows:
            speaker = str(row["speakerKey"])
            if speaker in (quietest, loudest):
                direction = "lowest" if speaker == quietest else "highest"
                flag = f"{direction}-median-loudness"
                row["flags"].append(flag)
                row["reviewRecommended"] = True
                for clip in by_speaker[speaker]:
                    clip["outlierFlags"].append(f"speaker-subgroup-{flag}")
    for clip in clips:
        clip["outlierFlags"].sort()
        clip["reviewRecommended"] = bool(clip["outlierFlags"])
    return clips, subgroup_rows


def select_live_clips(clips: list[dict[str, object]]) -> list[dict[str, object]]:
    qualified = [clip for clip in clips if clip["qualified"] is True]
    by_speaker: dict[str, list[dict[str, object]]] = defaultdict(list)
    for clip in qualified:
        by_speaker[str(clip["speakerKey"])].append(clip)
    if len(by_speaker) < LIVE_CLIPS_PER_LANGUAGE:
        raise PackError("not enough qualified speakers for the live proof pack")
    speaker_order = sorted(
        by_speaker,
        key=lambda speaker: (deterministic_rank(f"live-speaker:{speaker}"), speaker),
    )[:LIVE_CLIPS_PER_LANGUAGE]
    selected: list[dict[str, object]] = []
    for speaker in speaker_order:
        ranked = sorted(
            by_speaker[speaker],
            key=lambda clip: (
                any(flag.startswith("within-speaker-") for flag in clip["outlierFlags"]),
                max(float(clip["measurements"]["truePeakDbtp"]), 0.0),
                abs(
                    float(clip["measurements"]["integratedLufs"])
                    - float(clip["speakerMedianIntegratedLufs"])
                ),
                deterministic_rank(str(clip["candidateId"])),
            ),
        )
        selected.append(ranked[0])
    return selected


def normalize_live_clip(
    clip: dict[str, object],
    audio_dir: Path,
    normalized_audio_dir: Path,
    ffmpeg: str,
) -> dict[str, object]:
    source_path = str(clip["audio"]["sourcePath"])
    source = audio_dir / source_path
    destination = normalized_audio_dir / source_path
    input_lufs = float(clip["measurements"]["integratedLufs"])
    gain_db = round(NORMALIZATION_TARGET_LUFS - input_lufs, 2)
    predicted_peak = float(clip["measurements"]["truePeakDbtp"]) + gain_db
    if predicted_peak > NORMALIZATION_MAX_TRUE_PEAK_DBTP:
        raise PackError(
            f"{source_path} would peak at {predicted_peak:.2f} dBTP after normalization"
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(source),
        "-af",
        f"volume={gain_db:.2f}dB",
        "-ar",
        str(SAMPLE_RATE_HZ),
        "-ac",
        "1",
        "-c:a",
        "pcm_s16le",
        str(destination),
    ]
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError) as error:
        raise PackError(f"cannot normalize {source_path}: {error}") from error
    measurements = audio_quality.measure_loudness(destination, ffmpeg)
    if abs(measurements["integratedLufs"] - NORMALIZATION_TARGET_LUFS) > 0.25:
        raise PackError(
            f"{source_path} normalized to {measurements['integratedLufs']} LUFS; "
            f"expected {NORMALIZATION_TARGET_LUFS}"
        )
    if measurements["truePeakDbtp"] > NORMALIZATION_MAX_TRUE_PEAK_DBTP:
        raise PackError(
            f"{source_path} normalized true peak is {measurements['truePeakDbtp']} dBTP"
        )
    return {
        "method": "ffmpeg-linear-gain-v1",
        "targetIntegratedLufs": NORMALIZATION_TARGET_LUFS,
        "maximumTruePeakDbtp": NORMALIZATION_MAX_TRUE_PEAK_DBTP,
        "gainDb": gain_db,
        "outputSampleRateHz": SAMPLE_RATE_HZ,
        "outputChannels": 1,
        "outputCodec": "pcm_s16le",
        "byteLength": destination.stat().st_size,
        "sha256": sha256_file(destination),
        "measuredIntegratedLufs": measurements["integratedLufs"],
        "measuredTruePeakDbtp": measurements["truePeakDbtp"],
    }


def serialize(document: dict[str, object]) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"


def write_json(path: Path, document: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(serialize(document), encoding="utf-8")


def metadata_path(metadata_dir: Path | None, locale: str, suffix: str) -> Path | None:
    if metadata_dir is None:
        return None
    return metadata_dir / f"language-quiz-{locale}{suffix}"


def build_pack(args: argparse.Namespace) -> tuple[dict[str, object], dict[str, object], dict[str, object]]:
    all_candidates: list[dict[str, object]] = []
    qualification_languages: list[dict[str, object]] = []
    selected_by_language: dict[str, list[dict[str, object]]] = {}

    for spec in LANGUAGES:
        metadata_url = (
            f"https://huggingface.co/datasets/{FLEURS_DATASET}/resolve/"
            f"{FLEURS_RELEASE}/data/{spec.locale}/{SPLIT}.tsv"
        )
        transcript_url = (
            f"https://huggingface.co/datasets/{MIRROR_DATASET}/resolve/"
            f"{MIRROR_RELEASE}/{spec.locale}/{spec.locale}.trans.txt"
        )
        metadata = load_pinned_input(
            metadata_path(args.metadata_dir, spec.locale, "-test.tsv"),
            metadata_url,
            spec.metadata_sha256,
            f"{spec.locale} metadata",
        )
        transcript_data = load_pinned_input(
            metadata_path(args.metadata_dir, spec.locale, ".trans.txt"),
            transcript_url,
            spec.transcript_index_sha256,
            f"{spec.locale} transcript index",
        )
        selected_rows = select_candidates(
            parse_metadata(metadata, spec), load_speaker_map(spec), spec
        )
        candidates = build_candidate_rows(
            selected_rows,
            parse_transcript_index(transcript_data, spec),
            fetch_mirror_file_sizes(spec),
            spec,
        )
        all_candidates.extend(candidates)
        clips, subgroups = qualify_language(candidates, args.audio_dir, args.ffmpeg)
        selected = select_live_clips(clips)
        for clip in selected:
            clip["normalization"] = normalize_live_clip(
                clip, args.audio_dir, args.normalized_audio_dir, args.ffmpeg
            )
        selected_ids = {str(clip["candidateId"]) for clip in selected}
        for clip in clips:
            clip["selected"] = clip["candidateId"] in selected_ids
        selected_by_language[spec.language_id] = selected
        levels = [float(row["medianIntegratedLufs"]) for row in subgroups]
        qualification_languages.append(
            {
                "languageId": spec.language_id,
                "locale": spec.locale,
                "summary": {
                    "candidateCount": len(clips),
                    "qualifiedCount": sum(clip["qualified"] is True for clip in clips),
                    "selectedCount": len(selected),
                    "selectedSpeakerCounts": dict(
                        sorted(Counter(str(clip["speakerKey"]) for clip in selected).items())
                    ),
                    "reviewRecommendedCandidateIds": [
                        clip["candidateId"] for clip in clips if clip["reviewRecommended"]
                    ],
                    "speakerMedianLoudnessSpreadLu": round(max(levels) - min(levels), 2),
                },
                "speakerSubgroups": subgroups,
                "clips": clips,
            }
        )

    candidates_document = {
        "schemaVersion": 1,
        "generatedBy": SCRIPT_PATH.as_posix(),
        "selection": {
            "dataset": FLEURS_DATASET,
            "sourceRelease": FLEURS_RELEASE,
            "speakerMetadataDataset": SIB_DATASET,
            "speakerMetadataRelease": SIB_RELEASE,
            "mirrorDataset": MIRROR_DATASET,
            "mirrorRelease": MIRROR_RELEASE,
            "split": SPLIT,
            "seed": SEED,
            "candidatesPerLanguage": CANDIDATES_PER_LANGUAGE,
            "minimumSpeakers": MIN_SPEAKERS,
        },
        "languages": [
            {
                "id": spec.language_id,
                "name": spec.name,
                "locale": spec.locale,
                "sibConfig": spec.sib_config,
                "metadataSha256": spec.metadata_sha256,
                "transcriptIndexSha256": spec.transcript_index_sha256,
                "speakerMapSha256": spec.speaker_map_sha256,
            }
            for spec in LANGUAGES
        ],
        "candidates": all_candidates,
    }
    qualification_document = {
        "schemaVersion": 1,
        "generatedBy": SCRIPT_PATH.as_posix(),
        "rulesVersion": RULES_VERSION,
        "inputs": {
            "candidateFile": args.candidates.as_posix(),
            "candidateFileSha256": sha256_bytes(serialize(candidates_document).encode("utf-8")),
            "qualificationScript": SCRIPT_PATH.as_posix(),
            "qualificationScriptSha256": sha256_file(SCRIPT_PATH),
        },
        "tooling": {
            "ffmpeg": audio_quality.ffmpeg_version(args.ffmpeg),
            "loudnessMethod": "ffmpeg loudnorm first-pass EBU R128 analysis",
        },
        "rules": {
            "durationRangeMs": {"min": MIN_DURATION_MS, "max": MAX_DURATION_MS},
            "silenceWindowMs": audio_quality.SILENCE_WINDOW_MS,
            "silenceThresholdDbfs": audio_quality.SILENCE_THRESHOLD_DBFS,
            "maximumSilentWindowRatio": audio_quality.MAX_SILENCE_WINDOW_RATIO,
            "maximumFullScaleSampleRatio": audio_quality.MAX_FULL_SCALE_SAMPLE_RATIO,
            "withinSpeakerModifiedZThreshold": audio_quality.WITHIN_SPEAKER_MODIFIED_Z_THRESHOLD,
            "subgroupLoudnessSpreadThresholdLu": audio_quality.SUBGROUP_LOUDNESS_SPREAD_THRESHOLD_LU,
            "liveClipsPerLanguage": LIVE_CLIPS_PER_LANGUAGE,
            "liveSpeakersPerLanguage": LIVE_CLIPS_PER_LANGUAGE,
            "normalization": {
                "method": "ffmpeg-linear-gain-v1",
                "targetIntegratedLufs": NORMALIZATION_TARGET_LUFS,
                "maximumTruePeakDbtp": NORMALIZATION_MAX_TRUE_PEAK_DBTP,
                "preservesOriginalAudio": True,
            },
        },
        "languages": qualification_languages,
    }

    manifest_clips: list[dict[str, object]] = []
    clip_number = 6
    for round_index in range(LIVE_CLIPS_PER_LANGUAGE):
        for spec in LANGUAGES:
            clip = selected_by_language[spec.language_id][round_index]
            measurements = clip["measurements"]
            manifest_clips.append(
                {
                    "id": f"quiz-clip-{clip_number:03d}",
                    "languageId": spec.language_id,
                    "source": "fleurs",
                    "sourceRelease": clip["audio"]["sourceRelease"],
                    "sourceRecordId": clip["sourceRecordId"],
                    "sourcePath": clip["audio"]["sourcePath"],
                    "durationMs": measurements["durationMs"],
                    "speakerKey": clip["speakerKey"],
                    "byteLength": clip["audio"]["byteLength"],
                    "sha256": clip["audio"]["sha256"],
                    "license": "CC-BY-4.0",
                    "attribution": "Google FLEURS; file mirror prepared by FluidInference.",
                    "qualification": {
                        "rulesVersion": RULES_VERSION,
                        "decodePassed": clip["checks"]["decodePassed"],
                        "durationPassed": clip["checks"]["durationWithinBounds"],
                        "silencePassed": clip["checks"]["notEffectivelySilent"],
                        "clippingPassed": clip["checks"]["notHeavilyClipped"],
                        "integratedLufs": measurements["integratedLufs"],
                        "truePeakDbtp": measurements["truePeakDbtp"],
                        "outlierFlags": clip["outlierFlags"],
                    },
                    "normalization": clip["normalization"],
                }
            )
            clip_number += 1
    manifest_document = {
        "version": 1,
        "languages": [{"id": spec.language_id, "name": spec.name} for spec in LANGUAGES],
        "clips": manifest_clips,
    }
    return candidates_document, qualification_document, manifest_document


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata-dir", type=Path)
    parser.add_argument("--audio-dir", type=Path, default=DEFAULT_AUDIO_DIR)
    parser.add_argument(
        "--normalized-audio-dir", type=Path, default=DEFAULT_NORMALIZED_AUDIO_DIR
    )
    parser.add_argument("--candidates", type=Path, default=DEFAULT_CANDIDATES)
    parser.add_argument("--qualification", type=Path, default=DEFAULT_QUALIFICATION)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        candidates, qualification, manifest = build_pack(args)
        write_json(args.candidates, candidates)
        write_json(args.qualification, qualification)
        write_json(args.manifest, manifest)
    except (OSError, UnicodeError, json.JSONDecodeError, PackError, audio_quality.QualificationError) as error:
        print(f"five-language pack failed: {error}", file=sys.stderr)
        return 1
    print(
        f"measured {len(candidates['candidates'])} candidates; "
        f"exported {len(manifest['clips'])} live clips"
    )
    print(f"wrote {args.candidates}, {args.qualification}, and {args.manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
