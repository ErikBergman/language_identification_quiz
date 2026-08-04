#!/usr/bin/env python3
"""Automatically qualify the mapped Danish FLEURS candidate pool."""

from __future__ import annotations

import argparse
import array
import hashlib
import json
import math
import re
import statistics
import subprocess
import sys
import wave
from collections import Counter, defaultdict
from pathlib import Path
from typing import Callable

CANDIDATE_PATH = Path("data/candidates/fleurs-da_dk-test.json")
AUDIO_INDEX_PATH = Path("data/reviews/fleurs-da_dk-test.json")
AUDIO_DIR = Path(".cache/review/fleurs-da_dk-test")
OUTPUT_PATH = Path("data/qualification/fleurs-da_dk-test.json")
SCRIPT_PATH = Path("scripts/qualify_fleurs_audio.py")

RULES_VERSION = "danish-audio-qualification-v1"
EXPECTED_CANDIDATES = 20
SELECTED_CLIPS = 10
MIN_SPEAKERS = 3
MAX_CLIPS_PER_SPEAKER = 4
MIN_DURATION_MS = 4_000
MAX_DURATION_MS = 20_000
EXPECTED_SAMPLE_RATE_HZ = 16_000
EXPECTED_CHANNELS = 1
EXPECTED_SAMPLE_WIDTH_BYTES = 2
SILENCE_WINDOW_MS = 100
SILENCE_THRESHOLD_DBFS = -50.0
MAX_SILENCE_WINDOW_RATIO = 0.95
MAX_FULL_SCALE_SAMPLE_RATIO = 0.001
WITHIN_SPEAKER_MODIFIED_Z_THRESHOLD = 3.5
SUBGROUP_LOUDNESS_SPREAD_THRESHOLD_LU = 6.0


class QualificationError(ValueError):
    pass


def read_json(path: Path) -> dict[str, object]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise QualificationError(f"cannot read {path}: {error}") from error
    if not isinstance(value, dict):
        raise QualificationError(f"{path} must contain a JSON object")
    return value


def sha256_file(path: Path) -> str:
    try:
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()
    except OSError as error:
        raise QualificationError(f"cannot hash {path}: {error}") from error


def candidate_rows(document: dict[str, object]) -> list[dict[str, object]]:
    candidates = document.get("candidates")
    if not isinstance(candidates, list) or len(candidates) != EXPECTED_CANDIDATES:
        raise QualificationError(
            f"candidate file must contain exactly {EXPECTED_CANDIDATES} candidates"
        )
    if not all(isinstance(candidate, dict) for candidate in candidates):
        raise QualificationError("every candidate must be an object")
    ids = [candidate.get("id") for candidate in candidates]
    if not all(isinstance(candidate_id, str) and candidate_id for candidate_id in ids):
        raise QualificationError("every candidate must have a stable ID")
    if len(set(ids)) != len(ids):
        raise QualificationError("candidate IDs must be unique")
    return candidates


def audio_index_rows(document: dict[str, object]) -> dict[str, dict[str, object]]:
    decisions = document.get("decisions")
    if not isinstance(decisions, list) or not all(isinstance(item, dict) for item in decisions):
        raise QualificationError("audio index must contain a decisions array")
    by_id: dict[str, dict[str, object]] = {}
    for item in decisions:
        candidate_id = item.get("candidateId")
        audio = item.get("audio")
        if not isinstance(candidate_id, str) or not isinstance(audio, dict):
            raise QualificationError("every audio-index row needs a candidateId and audio object")
        if candidate_id in by_id:
            raise QualificationError(f"duplicate audio-index ID {candidate_id}")
        by_id[candidate_id] = audio
    return by_id


def ffmpeg_version(ffmpeg: str) -> str:
    try:
        result = subprocess.run(
            [ffmpeg, "-version"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise QualificationError(f"cannot run {ffmpeg}: {error}") from error
    first_line = result.stdout.splitlines()[0] if result.stdout else ""
    if not first_line.startswith("ffmpeg version "):
        raise QualificationError("unexpected ffmpeg version output")
    return first_line


def parse_loudnorm_json(stderr: str) -> dict[str, float]:
    matches = re.findall(r"\{\s*\"input_i\".*?\}", stderr, flags=re.DOTALL)
    if len(matches) != 1:
        raise QualificationError("ffmpeg did not emit exactly one loudnorm measurement")
    try:
        value = json.loads(matches[0])
        measurements = {
            "integratedLufs": round(float(value["input_i"]), 2),
            "truePeakDbtp": round(float(value["input_tp"]), 2),
            "loudnessRangeLu": round(float(value["input_lra"]), 2),
            "loudnessThresholdLufs": round(float(value["input_thresh"]), 2),
        }
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        raise QualificationError(f"invalid loudnorm measurement: {error}") from error
    if not all(math.isfinite(number) for number in measurements.values()):
        raise QualificationError("loudnorm returned a non-finite measurement")
    return measurements


def measure_loudness(path: Path, ffmpeg: str) -> dict[str, float]:
    command = [
        ffmpeg,
        "-hide_banner",
        "-nostats",
        "-i",
        str(path),
        "-af",
        "loudnorm=I=-23:TP=-1:LRA=7:print_format=json",
        "-f",
        "null",
        "-",
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=False)
    except OSError as error:
        raise QualificationError(f"cannot decode {path}: {error}") from error
    if result.returncode != 0:
        detail = result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "unknown error"
        raise QualificationError(f"ffmpeg could not decode {path}: {detail}")
    return parse_loudnorm_json(result.stderr)


def dbfs(amplitude: float) -> float:
    if amplitude <= 0:
        return -120.0
    return round(20 * math.log10(amplitude / 32768.0), 2)


def measure_pcm(path: Path) -> dict[str, int | float]:
    try:
        with wave.open(str(path), "rb") as audio:
            channels = audio.getnchannels()
            sample_width = audio.getsampwidth()
            sample_rate = audio.getframerate()
            frame_count = audio.getnframes()
            compression = audio.getcomptype()
            data = audio.readframes(frame_count)
    except (OSError, EOFError, wave.Error) as error:
        raise QualificationError(f"cannot read PCM WAV {path}: {error}") from error

    if sample_width != EXPECTED_SAMPLE_WIDTH_BYTES:
        raise QualificationError(
            f"{path} uses {sample_width * 8}-bit samples; expected 16-bit PCM"
        )
    if compression != "NONE":
        raise QualificationError(f"{path} is compressed; expected PCM")

    samples = array.array("h")
    samples.frombytes(data)
    if sys.byteorder != "little":
        samples.byteswap()
    if not samples:
        raise QualificationError(f"{path} contains no PCM samples")

    peak = max(abs(sample) for sample in samples)
    full_scale_count = sum(1 for sample in samples if sample in (-32768, 32767))
    window_samples = max(1, round(sample_rate * channels * SILENCE_WINDOW_MS / 1000))
    silent_windows = 0
    total_windows = 0
    for start in range(0, len(samples), window_samples):
        window = samples[start : start + window_samples]
        square_mean = math.fsum(sample * sample for sample in window) / len(window)
        window_rms = math.sqrt(square_mean)
        silent_windows += dbfs(window_rms) <= SILENCE_THRESHOLD_DBFS
        total_windows += 1

    duration_ms = round((frame_count / sample_rate) * 1000)
    return {
        "sampleRateHz": sample_rate,
        "channels": channels,
        "bitsPerSample": sample_width * 8,
        "frameCount": frame_count,
        "durationMs": duration_ms,
        "samplePeakDbfs": dbfs(peak),
        "fullScaleSampleCount": full_scale_count,
        "fullScaleSampleRatio": round(full_scale_count / len(samples), 8),
        "silenceWindowMs": SILENCE_WINDOW_MS,
        "silentWindowRatio": round(silent_windows / total_windows, 4),
    }


def hard_checks(
    candidate: dict[str, object],
    audio: dict[str, object],
    path: Path,
    pcm: dict[str, int | float],
) -> dict[str, bool]:
    expected_hash = audio.get("sha256")
    expected_bytes = audio.get("byteLength")
    candidate_duration = candidate.get("durationMs")
    return {
        "filePresent": path.is_file(),
        "decodePassed": True,
        "byteLengthMatches": isinstance(expected_bytes, int)
        and path.stat().st_size == expected_bytes,
        "sha256Matches": isinstance(expected_hash, str)
        and sha256_file(path) == expected_hash,
        "sampleRateMatches": pcm["sampleRateHz"] == EXPECTED_SAMPLE_RATE_HZ,
        "channelCountMatches": pcm["channels"] == EXPECTED_CHANNELS,
        "sampleWidthMatches": pcm["bitsPerSample"] == EXPECTED_SAMPLE_WIDTH_BYTES * 8,
        "durationMatchesMetadata": isinstance(candidate_duration, int)
        and pcm["durationMs"] == candidate_duration,
        "durationWithinBounds": MIN_DURATION_MS <= int(pcm["durationMs"]) <= MAX_DURATION_MS,
        "notEffectivelySilent": float(pcm["silentWindowRatio"]) < MAX_SILENCE_WINDOW_RATIO,
        "notHeavilyClipped": float(pcm["fullScaleSampleRatio"])
        <= MAX_FULL_SCALE_SAMPLE_RATIO,
    }


def modified_z_scores(values: list[float]) -> list[float]:
    median = statistics.median(values)
    deviations = [abs(value - median) for value in values]
    mad = statistics.median(deviations)
    if mad == 0:
        return [0.0 for _ in values]
    return [0.6745 * (value - median) / mad for value in values]


def add_outlier_analysis(clips: list[dict[str, object]]) -> list[dict[str, object]]:
    by_speaker: dict[str, list[dict[str, object]]] = defaultdict(list)
    for clip in clips:
        speaker = clip.get("speakerKey")
        if not isinstance(speaker, str) or not speaker:
            raise QualificationError("every qualified candidate needs a speakerKey")
        by_speaker[speaker].append(clip)

    subgroup_rows: list[dict[str, object]] = []
    subgroup_medians: dict[str, float] = {}
    for speaker in sorted(by_speaker):
        speaker_clips = by_speaker[speaker]
        levels = [float(clip["measurements"]["integratedLufs"]) for clip in speaker_clips]
        scores = modified_z_scores(levels)
        for clip, score in zip(speaker_clips, scores, strict=True):
            clip["withinSpeakerLoudnessModifiedZ"] = round(score, 3)
            if abs(score) > WITHIN_SPEAKER_MODIFIED_Z_THRESHOLD:
                direction = "high" if score > 0 else "low"
                clip["outlierFlags"].append(f"within-speaker-loudness-{direction}")
        median_level = round(statistics.median(levels), 2)
        subgroup_medians[speaker] = median_level
        for clip in speaker_clips:
            clip["speakerMedianIntegratedLufs"] = median_level
        subgroup_rows.append(
            {
                "speakerKey": speaker,
                "clipCount": len(speaker_clips),
                "medianIntegratedLufs": median_level,
                "minIntegratedLufs": round(min(levels), 2),
                "maxIntegratedLufs": round(max(levels), 2),
                "flags": [],
                "reviewRecommended": False,
            }
        )

    quietest = min(subgroup_medians, key=lambda key: (subgroup_medians[key], key))
    loudest = max(subgroup_medians, key=lambda key: (subgroup_medians[key], key))
    spread = subgroup_medians[loudest] - subgroup_medians[quietest]
    if spread >= SUBGROUP_LOUDNESS_SPREAD_THRESHOLD_LU:
        flags_by_speaker = {
            quietest: "lowest-median-loudness",
            loudest: "highest-median-loudness",
        }
        for row in subgroup_rows:
            speaker = str(row["speakerKey"])
            flag = flags_by_speaker.get(speaker)
            if flag:
                row["flags"].append(flag)
                row["reviewRecommended"] = True
                for clip in by_speaker[speaker]:
                    clip["outlierFlags"].append(f"speaker-subgroup-{flag}")

    for clip in clips:
        clip["outlierFlags"].sort()
        clip["reviewRecommended"] = bool(clip["outlierFlags"])
    return subgroup_rows


def speaker_targets(speakers: list[str], seed: int) -> dict[str, int]:
    if len(speakers) < MIN_SPEAKERS:
        raise QualificationError(f"selection needs at least {MIN_SPEAKERS} speakers")
    ordered = sorted(speakers)
    base, remainder = divmod(SELECTED_CLIPS, len(ordered))
    targets = {speaker: base for speaker in ordered}
    start = seed % len(ordered)
    for offset in range(remainder):
        targets[ordered[(start + offset) % len(ordered)]] += 1
    if max(targets.values()) > MAX_CLIPS_PER_SPEAKER:
        raise QualificationError("balanced selection exceeds the per-speaker cap")
    return targets


def deterministic_rank(candidate_id: str, seed: int) -> str:
    return hashlib.sha256(f"{seed}:{candidate_id}".encode("utf-8")).hexdigest()


def select_qualified_clips(clips: list[dict[str, object]], seed: int) -> list[str]:
    eligible = [clip for clip in clips if clip.get("qualified") is True]
    by_speaker: dict[str, list[dict[str, object]]] = defaultdict(list)
    for clip in eligible:
        by_speaker[str(clip["speakerKey"])].append(clip)
    targets = speaker_targets(list(by_speaker), seed)
    selected: list[dict[str, object]] = []
    for speaker, target in targets.items():
        candidates = by_speaker[speaker]
        if len(candidates) < target:
            raise QualificationError(
                f"speaker {speaker} has {len(candidates)} qualified clips; needs {target}"
            )
        candidates.sort(
            key=lambda clip: (
                any(flag.startswith("within-speaker-") for flag in clip["outlierFlags"]),
                max(float(clip["measurements"]["truePeakDbtp"]), 0.0),
                abs(
                    float(clip["measurements"]["integratedLufs"])
                    - float(clip["speakerMedianIntegratedLufs"])
                ),
                float(clip["measurements"]["fullScaleSampleRatio"]),
                deterministic_rank(str(clip["candidateId"]), seed),
            )
        )
        selected.extend(candidates[:target])
    selected.sort(key=lambda clip: deterministic_rank(str(clip["candidateId"]), seed))
    ids = [str(clip["candidateId"]) for clip in selected]
    counts = Counter(str(clip["speakerKey"]) for clip in selected)
    if len(ids) != SELECTED_CLIPS or len(counts) < MIN_SPEAKERS:
        raise QualificationError("selection did not satisfy pack size and speaker diversity")
    if max(counts.values()) > MAX_CLIPS_PER_SPEAKER:
        raise QualificationError("selection exceeded the per-speaker cap")
    return ids


def build_report(
    candidate_path: Path,
    audio_index_path: Path,
    audio_dir: Path,
    ffmpeg: str,
    loudness_measure: Callable[[Path, str], dict[str, float]] = measure_loudness,
) -> dict[str, object]:
    candidate_document = read_json(candidate_path)
    candidate_list = candidate_rows(candidate_document)
    audio_document = read_json(audio_index_path)
    audio_by_id = audio_index_rows(audio_document)
    candidate_ids = {str(candidate["id"]) for candidate in candidate_list}
    if set(audio_by_id) != candidate_ids:
        raise QualificationError("audio index does not exactly match the candidate set")

    selection = candidate_document.get("selection")
    seed = selection.get("seed") if isinstance(selection, dict) else None
    if not isinstance(seed, int):
        raise QualificationError("candidate selection seed is missing")

    clips: list[dict[str, object]] = []
    for candidate in candidate_list:
        candidate_id = str(candidate["id"])
        audio = audio_by_id[candidate_id]
        source_path = audio.get("sourcePath")
        source_parts = Path(source_path).parts if isinstance(source_path, str) else ()
        if (
            not isinstance(source_path, str)
            or not source_parts
            or Path(source_path).is_absolute()
            or ".." in source_parts
        ):
            raise QualificationError(f"candidate {candidate_id} has an invalid sourcePath")
        path = audio_dir / Path(source_path).name
        if not path.is_file():
            raise QualificationError(f"missing prepared audio {path}")
        pcm = measure_pcm(path)
        loudness = loudness_measure(path, ffmpeg)
        checks = hard_checks(candidate, audio, path, pcm)
        outlier_flags: list[str] = []
        if loudness["truePeakDbtp"] > 0:
            outlier_flags.append("positive-true-peak")
        if int(pcm["fullScaleSampleCount"]) > 0:
            outlier_flags.append("full-scale-samples-present")
        clips.append(
            {
                "candidateId": candidate_id,
                "sourceRecordId": candidate.get("sourceRecordId"),
                "speakerKey": candidate.get("speakerKey"),
                "audio": {
                    "sourceDataset": audio.get("sourceDataset"),
                    "sourceRelease": audio.get("sourceRelease"),
                    "sourcePath": source_path,
                    "byteLength": audio.get("byteLength"),
                    "sha256": audio.get("sha256"),
                },
                "measurements": {**pcm, **loudness},
                "checks": checks,
                "qualified": all(checks.values()),
                "outlierFlags": outlier_flags,
                "reviewRecommended": False,
            }
        )

    subgroups = add_outlier_analysis(clips)
    selected_ids = select_qualified_clips(clips, seed)
    selected_set = set(selected_ids)
    for clip in clips:
        clip["selected"] = clip["candidateId"] in selected_set

    failed = [clip for clip in clips if not clip["qualified"]]
    selected_counts = Counter(
        str(clip["speakerKey"]) for clip in clips if clip["candidateId"] in selected_set
    )
    review_ids = [str(clip["candidateId"]) for clip in clips if clip["reviewRecommended"]]
    review_subgroups = [
        str(row["speakerKey"]) for row in subgroups if row["reviewRecommended"] is True
    ]
    subgroup_levels = [float(row["medianIntegratedLufs"]) for row in subgroups]
    subgroup_spread = round(max(subgroup_levels) - min(subgroup_levels), 2)
    return {
        "schemaVersion": 1,
        "generatedBy": "scripts/qualify_fleurs_audio.py",
        "rulesVersion": RULES_VERSION,
        "inputs": {
            "candidateFile": candidate_path.as_posix(),
            "candidateFileSha256": sha256_file(candidate_path),
            "audioIndexFile": audio_index_path.as_posix(),
            "audioIndexFileSha256": sha256_file(audio_index_path),
            "qualificationScript": SCRIPT_PATH.as_posix(),
            "qualificationScriptSha256": sha256_file(SCRIPT_PATH),
        },
        "tooling": {
            "ffmpeg": ffmpeg_version(ffmpeg),
            "loudnessMethod": "ffmpeg loudnorm first-pass EBU R128 analysis",
        },
        "rules": {
            "durationRangeMs": {"min": MIN_DURATION_MS, "max": MAX_DURATION_MS},
            "expectedSampleRateHz": EXPECTED_SAMPLE_RATE_HZ,
            "expectedChannels": EXPECTED_CHANNELS,
            "expectedBitsPerSample": EXPECTED_SAMPLE_WIDTH_BYTES * 8,
            "silenceWindowMs": SILENCE_WINDOW_MS,
            "silenceThresholdDbfs": SILENCE_THRESHOLD_DBFS,
            "maximumSilentWindowRatio": MAX_SILENCE_WINDOW_RATIO,
            "maximumFullScaleSampleRatio": MAX_FULL_SCALE_SAMPLE_RATIO,
            "withinSpeakerModifiedZThreshold": WITHIN_SPEAKER_MODIFIED_Z_THRESHOLD,
            "subgroupLoudnessSpreadThresholdLu": SUBGROUP_LOUDNESS_SPREAD_THRESHOLD_LU,
            "minimumSelectedSpeakers": MIN_SPEAKERS,
            "maximumSelectedClipsPerSpeaker": MAX_CLIPS_PER_SPEAKER,
        },
        "summary": {
            "candidateCount": len(clips),
            "qualifiedCount": len(clips) - len(failed),
            "failedCount": len(failed),
            "selectedCount": len(selected_ids),
            "selectedSpeakerCounts": dict(sorted(selected_counts.items())),
            "reviewRecommendedClipCount": len(review_ids),
            "reviewRecommendedCandidateIds": review_ids,
            "reviewRecommendedSpeakerSubgroups": review_subgroups,
            "speakerMedianLoudnessSpreadLu": subgroup_spread,
            "normalizationRecommended": bool(review_subgroups),
            "selectionUsesHumanDecisions": False,
        },
        "selectedCandidateIds": selected_ids,
        "speakerSubgroups": subgroups,
        "clips": clips,
    }


def write_report(path: Path, report: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, default=CANDIDATE_PATH)
    parser.add_argument("--audio-index", type=Path, default=AUDIO_INDEX_PATH)
    parser.add_argument("--audio-dir", type=Path, default=AUDIO_DIR)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        report = build_report(
            args.candidates,
            args.audio_index,
            args.audio_dir,
            args.ffmpeg,
        )
        write_report(args.output, report)
    except (OSError, QualificationError) as error:
        print(f"audio qualification failed: {error}", file=sys.stderr)
        return 1
    summary = report["summary"]
    print(
        f"qualified {summary['qualifiedCount']}/{summary['candidateCount']}; "
        f"selected {summary['selectedCount']}; "
        f"review recommended for {summary['reviewRecommendedClipCount']}"
    )
    print(f"wrote {args.output}")
    if summary["failedCount"]:
        print("audio qualification failed: one or more candidates failed hard checks", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
