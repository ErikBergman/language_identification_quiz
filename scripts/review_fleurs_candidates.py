#!/usr/bin/env python3
"""Prepare, record, validate, and export one Danish FLEURS audio review."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Iterable

CANDIDATE_PATH = Path("data/candidates/fleurs-da_dk-test.json")
REVIEW_PATH = Path("data/reviews/fleurs-da_dk-test.json")
EXPORT_PATH = Path("data/approved/fleurs-da_dk-test.manifest.json")
AUDIO_DIR = Path(".cache/review/fleurs-da_dk-test")

MIRROR_DATASET = "FluidInference/fleurs-full"
MIRROR_RELEASE = "1cca811bb8ea4d370345f108f00518167040282c"
MIRROR_CONFIG = "da_dk"
MIRROR_TRANSCRIPT_SHA256 = (
    "9d0d556fa07f9d604db4617d600c7fe069e750b867f1cfdd32a08357c79f80c5"
)
MIRROR_TRANSCRIPT_URL = (
    "https://huggingface.co/datasets/FluidInference/fleurs-full/resolve/"
    f"{MIRROR_RELEASE}/{MIRROR_CONFIG}/{MIRROR_CONFIG}.trans.txt"
)
MIRROR_TREE_URL = (
    "https://huggingface.co/api/datasets/FluidInference/fleurs-full/tree/"
    f"{MIRROR_RELEASE}/{MIRROR_CONFIG}?recursive=true&expand=false&limit=100"
)
MIRROR_AUDIO_URL = (
    "https://huggingface.co/datasets/FluidInference/fleurs-full/resolve/"
    f"{MIRROR_RELEASE}/{{source_path}}"
)

APPROVED_COUNT = 10
MIN_APPROVED_SPEAKERS = 3
MAX_APPROVED_CLIPS_PER_SPEAKER = 4
REJECTION_REASONS = (
    "clipped-or-corrupt-audio",
    "excessive-silence-or-noise",
    "incorrect-or-uncertain-language",
    "too-short-to-identify",
    "excessively-long",
    "duplicate-sentence-or-speaker-overrepresentation",
    "transcript-or-metadata-leaks-answer",
    "other",
)
USER_AGENT = "language-identification-quiz-manual-review/1"


class ReviewError(ValueError):
    pass


def read_json(path: Path) -> dict[str, object]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ReviewError(f"cannot read {path}: {error}") from error
    if not isinstance(document, dict):
        raise ReviewError(f"{path} must contain a JSON object")
    return document


def write_json(path: Path, document: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def candidate_rows(document: dict[str, object]) -> list[dict[str, object]]:
    candidates = document.get("candidates")
    if not isinstance(candidates, list) or len(candidates) != 20:
        raise ReviewError("candidate file must contain exactly 20 candidates")
    if not all(isinstance(candidate, dict) for candidate in candidates):
        raise ReviewError("every candidate must be an object")
    candidate_ids = [candidate.get("id") for candidate in candidates]
    if not all(isinstance(candidate_id, str) and candidate_id for candidate_id in candidate_ids):
        raise ReviewError("every candidate must have an ID")
    if len(set(candidate_ids)) != len(candidate_ids):
        raise ReviewError("candidate IDs must be unique")
    return candidates


def parse_transcript_index(data: bytes) -> dict[str, str]:
    if sha256_bytes(data) != MIRROR_TRANSCRIPT_SHA256:
        raise ReviewError("mirror transcript index SHA-256 does not match its pinned value")
    entries: dict[str, str] = {}
    for line_number, line in enumerate(data.decode("utf-8").splitlines(), start=1):
        try:
            mirror_id, transcript = line.split(" ", 1)
        except ValueError as error:
            raise ReviewError(f"invalid mirror transcript line {line_number}") from error
        if mirror_id in entries:
            raise ReviewError(f"duplicate mirror transcript ID {mirror_id}")
        entries[mirror_id] = transcript
    if not entries:
        raise ReviewError("mirror transcript index is empty")
    return entries


def parse_tree_files(pages: Iterable[list[dict[str, object]]]) -> dict[str, int]:
    files: dict[str, int] = {}
    for page in pages:
        for entry in page:
            path = entry.get("path")
            size = entry.get("size")
            if entry.get("type") == "file" and isinstance(path, str) and isinstance(size, int):
                files[path] = size
    return files


def resolve_audio_paths(
    candidates: Iterable[dict[str, object]],
    transcripts: dict[str, str],
    file_sizes: dict[str, int],
) -> dict[str, tuple[str, int]]:
    mirror_records: dict[tuple[str, int], list[str]] = {}
    for mirror_id, transcript in transcripts.items():
        source_path = f"{MIRROR_CONFIG}/{mirror_id}.wav"
        byte_length = file_sizes.get(source_path)
        if byte_length is not None:
            mirror_records.setdefault((transcript, byte_length), []).append(source_path)

    resolved: dict[str, tuple[str, int]] = {}
    for candidate in candidates:
        candidate_id = candidate.get("id")
        transcript = candidate.get("normalizedTranscript")
        num_samples = candidate.get("numSamples")
        if not isinstance(candidate_id, str) or not isinstance(transcript, str):
            raise ReviewError("candidate is missing review identity metadata")
        if not isinstance(num_samples, int) or num_samples <= 0:
            raise ReviewError(f"candidate {candidate_id} has invalid numSamples")
        expected_bytes = 44 + (num_samples * 2)
        matches = mirror_records.get((transcript, expected_bytes), [])
        if len(matches) != 1:
            raise ReviewError(
                f"candidate {candidate_id} resolved to {len(matches)} mirror files; expected 1"
            )
        resolved[candidate_id] = (matches[0], expected_bytes)
    return resolved


def request_bytes(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def fetch_tree_pages() -> list[list[dict[str, object]]]:
    pages: list[list[dict[str, object]]] = []
    next_url: str | None = MIRROR_TREE_URL
    while next_url:
        request = urllib.request.Request(next_url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=60) as response:
            page = json.loads(response.read())
            link = response.headers.get("Link", "")
        if not isinstance(page, list):
            raise ReviewError("mirror tree API returned a non-list page")
        pages.append(page)
        match = re.search(r'<([^>]+)>; rel="next"', link)
        next_url = match.group(1) if match else None
        if len(pages) > 20:
            raise ReviewError("mirror tree pagination exceeded its safety limit")
    return pages


def validate_wav(data: bytes, expected_bytes: int) -> None:
    if len(data) != expected_bytes:
        raise ReviewError(f"WAV has {len(data)} bytes; expected {expected_bytes}")
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ReviewError("download is not a RIFF/WAVE file")


def build_review_document(
    candidate_file: Path,
    candidates: Iterable[dict[str, object]],
    resolved: dict[str, tuple[str, int]],
    audio_hashes: dict[str, str],
) -> dict[str, object]:
    decisions = []
    for candidate in candidates:
        candidate_id = str(candidate["id"])
        source_path, byte_length = resolved[candidate_id]
        decisions.append(
            {
                "candidateId": candidate_id,
                "audio": {
                    "sourceDataset": MIRROR_DATASET,
                    "sourceRelease": MIRROR_RELEASE,
                    "sourcePath": source_path,
                    "byteLength": byte_length,
                    "sha256": audio_hashes[candidate_id],
                },
                "decision": "pending",
                "rejectReason": None,
                "notes": None,
            }
        )
    return {
        "schemaVersion": 1,
        "candidateFile": candidate_file.as_posix(),
        "candidateFileSha256": sha256_file(candidate_file),
        "reviewer": None,
        "reviewedAt": None,
        "allowedRejectionReasons": list(REJECTION_REASONS),
        "decisions": decisions,
    }


def prepare(candidate_file: Path, review_file: Path, audio_dir: Path) -> None:
    if review_file.exists():
        raise ReviewError(f"{review_file} already exists; refusing to overwrite review decisions")
    candidate_document = read_json(candidate_file)
    candidates = candidate_rows(candidate_document)
    transcripts = parse_transcript_index(request_bytes(MIRROR_TRANSCRIPT_URL))
    file_sizes = parse_tree_files(fetch_tree_pages())
    resolved = resolve_audio_paths(candidates, transcripts, file_sizes)

    audio_hashes: dict[str, str] = {}
    audio_dir.mkdir(parents=True, exist_ok=True)
    for index, candidate in enumerate(candidates, start=1):
        candidate_id = str(candidate["id"])
        source_path, expected_bytes = resolved[candidate_id]
        destination = audio_dir / Path(source_path).name
        data = request_bytes(MIRROR_AUDIO_URL.format(source_path=source_path))
        validate_wav(data, expected_bytes)
        destination.write_bytes(data)
        audio_hashes[candidate_id] = sha256_bytes(data)
        print(f"prepared {index:02d}/20 {destination}")

    write_json(
        review_file,
        build_review_document(candidate_file, candidates, resolved, audio_hashes),
    )
    print(f"created pending review file {review_file}")


def review_decisions(document: dict[str, object]) -> list[dict[str, object]]:
    decisions = document.get("decisions")
    if not isinstance(decisions, list) or not all(isinstance(item, dict) for item in decisions):
        raise ReviewError("review file must contain a decisions array")
    return decisions


def set_decision(
    review_file: Path,
    candidate_id: str,
    decision: str,
    reason: str | None,
    notes: str | None,
    reviewer: str | None,
) -> None:
    document = read_json(review_file)
    matches = [item for item in review_decisions(document) if item.get("candidateId") == candidate_id]
    if len(matches) != 1:
        raise ReviewError(f"candidate {candidate_id} occurs {len(matches)} times in review file")
    if decision == "rejected" and reason not in REJECTION_REASONS:
        raise ReviewError("a rejected decision requires an allowed --reason")
    matches[0]["decision"] = decision
    matches[0]["rejectReason"] = reason if decision == "rejected" else None
    matches[0]["notes"] = notes
    if reviewer:
        document["reviewer"] = reviewer
    write_json(review_file, document)
    print(f"recorded {decision} for {candidate_id}")


def validate_review(
    candidate_document: dict[str, object],
    review_document: dict[str, object],
    candidate_file_hash: str,
) -> tuple[list[dict[str, object]], dict[str, dict[str, object]]]:
    candidates = candidate_rows(candidate_document)
    if review_document.get("candidateFileSha256") != candidate_file_hash:
        raise ReviewError("review file does not match the current candidate file")
    reviewer = review_document.get("reviewer")
    reviewed_at = review_document.get("reviewedAt")
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ReviewError("reviewer must be recorded before export")
    if not isinstance(reviewed_at, str) or not reviewed_at.strip():
        raise ReviewError("reviewedAt must be recorded before export")

    decisions = review_decisions(review_document)
    by_id: dict[str, dict[str, object]] = {}
    for item in decisions:
        candidate_id = item.get("candidateId")
        if not isinstance(candidate_id, str) or candidate_id in by_id:
            raise ReviewError("review candidate IDs must be present and unique")
        decision = item.get("decision")
        reason = item.get("rejectReason")
        if decision not in ("accepted", "rejected"):
            raise ReviewError(f"candidate {candidate_id} is still pending")
        if decision == "rejected" and reason not in REJECTION_REASONS:
            raise ReviewError(f"candidate {candidate_id} needs an allowed rejection reason")
        if decision == "accepted" and reason is not None:
            raise ReviewError(f"accepted candidate {candidate_id} cannot have a rejection reason")
        by_id[candidate_id] = item

    candidate_ids = {str(candidate["id"]) for candidate in candidates}
    if set(by_id) != candidate_ids:
        raise ReviewError("review decisions do not match the candidate set")
    accepted = [candidate for candidate in candidates if by_id[str(candidate["id"])]["decision"] == "accepted"]
    if len(accepted) != APPROVED_COUNT:
        raise ReviewError(f"review has {len(accepted)} approvals; expected {APPROVED_COUNT}")
    speaker_keys = [candidate.get("speakerKey") for candidate in accepted]
    if not all(isinstance(key, str) and key.strip() for key in speaker_keys):
        raise ReviewError("every approved candidate needs an anonymous speakerKey")
    speaker_counts = Counter(speaker_keys)
    if len(speaker_counts) < MIN_APPROVED_SPEAKERS:
        raise ReviewError(
            f"approved candidates must represent at least {MIN_APPROVED_SPEAKERS} speakers"
        )
    overrepresented = {
        key: count
        for key, count in speaker_counts.items()
        if count > MAX_APPROVED_CLIPS_PER_SPEAKER
    }
    if overrepresented:
        raise ReviewError(
            "approved candidates may include at most "
            f"{MAX_APPROVED_CLIPS_PER_SPEAKER} clips per speaker"
        )
    return accepted, by_id


def build_manifest_export(
    accepted: Iterable[dict[str, object]],
    decisions: dict[str, dict[str, object]],
) -> dict[str, object]:
    clips = []
    for candidate in accepted:
        candidate_id = str(candidate["id"])
        audio = decisions[candidate_id].get("audio")
        if not isinstance(audio, dict):
            raise ReviewError(f"candidate {candidate_id} is missing reviewed audio metadata")
        clips.append(
            {
                "id": candidate_id.replace("candidate-", "approved-", 1),
                "languageId": candidate["languageId"],
                "source": candidate["source"],
                "sourceRelease": audio["sourceRelease"],
                "sourceRecordId": candidate["sourceRecordId"],
                "sourcePath": audio["sourcePath"],
                "durationMs": candidate["durationMs"],
                "speakerKey": candidate["speakerKey"],
                "byteLength": audio["byteLength"],
                "sha256": audio["sha256"],
                "license": "CC-BY-4.0",
                "attribution": "Google FLEURS; file mirror prepared by FluidInference.",
            }
        )
    return {
        "version": 1,
        "languages": [{"id": "dan", "name": "Danish"}],
        "clips": clips,
    }


def show_status(review_file: Path) -> None:
    decisions = review_decisions(read_json(review_file))
    counts = {status: 0 for status in ("accepted", "rejected", "pending")}
    for item in decisions:
        counts[str(item.get("decision"))] = counts.get(str(item.get("decision")), 0) + 1
    print(
        f"accepted {counts['accepted']}/{APPROVED_COUNT}; "
        f"rejected {counts['rejected']}; pending {counts['pending']}"
    )


def list_review(candidate_file: Path, review_file: Path, audio_dir: Path) -> None:
    candidates = candidate_rows(read_json(candidate_file))
    review_by_id = {
        str(item.get("candidateId")): item for item in review_decisions(read_json(review_file))
    }
    for index, candidate in enumerate(candidates, start=1):
        candidate_id = str(candidate["id"])
        item = review_by_id.get(candidate_id)
        if item is None or not isinstance(item.get("audio"), dict):
            raise ReviewError(f"candidate {candidate_id} is missing from the review file")
        audio = item["audio"]
        source_path = audio.get("sourcePath")
        if not isinstance(source_path, str):
            raise ReviewError(f"candidate {candidate_id} has no review audio path")
        print(
            f"{index:02d} {item.get('decision')} {candidate['durationMs']}ms\n"
            f"   {candidate_id}\n"
            f"   {audio_dir / Path(source_path).name}\n"
            f"   {candidate['transcript']}"
        )


def set_review_metadata(review_file: Path, reviewer: str, reviewed_at: str) -> None:
    if not reviewer.strip():
        raise ReviewError("reviewer cannot be empty")
    try:
        dt.date.fromisoformat(reviewed_at)
    except ValueError as error:
        raise ReviewError("reviewed-at must use YYYY-MM-DD") from error
    document = read_json(review_file)
    document["reviewer"] = reviewer.strip()
    document["reviewedAt"] = reviewed_at
    write_json(review_file, document)
    print(f"recorded review metadata for {reviewer.strip()} on {reviewed_at}")


def export_review(candidate_file: Path, review_file: Path, output_file: Path) -> None:
    candidates = read_json(candidate_file)
    review = read_json(review_file)
    accepted, decisions = validate_review(candidates, review, sha256_file(candidate_file))
    write_json(output_file, build_manifest_export(accepted, decisions))
    print(f"exported {len(accepted)} approved clips to {output_file}")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, default=CANDIDATE_PATH)
    parser.add_argument("--review-file", type=Path, default=REVIEW_PATH)
    subparsers = parser.add_subparsers(dest="command", required=True)

    prepare_parser = subparsers.add_parser("prepare")
    prepare_parser.add_argument("--audio-dir", type=Path, default=AUDIO_DIR)

    decide_parser = subparsers.add_parser("decide")
    decide_parser.add_argument("candidate_id")
    decide_parser.add_argument("decision", choices=("accepted", "rejected"))
    decide_parser.add_argument("--reason", choices=REJECTION_REASONS)
    decide_parser.add_argument("--notes")
    decide_parser.add_argument("--reviewer")

    subparsers.add_parser("status")
    list_parser = subparsers.add_parser("list")
    list_parser.add_argument("--audio-dir", type=Path, default=AUDIO_DIR)
    metadata_parser = subparsers.add_parser("metadata")
    metadata_parser.add_argument("--reviewer", required=True)
    metadata_parser.add_argument("--reviewed-at", required=True)
    export_parser = subparsers.add_parser("export")
    export_parser.add_argument("--output", type=Path, default=EXPORT_PATH)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        if args.command == "prepare":
            prepare(args.candidates, args.review_file, args.audio_dir)
        elif args.command == "decide":
            set_decision(
                args.review_file,
                args.candidate_id,
                args.decision,
                args.reason,
                args.notes,
                args.reviewer,
            )
        elif args.command == "status":
            show_status(args.review_file)
        elif args.command == "list":
            list_review(args.candidates, args.review_file, args.audio_dir)
        elif args.command == "metadata":
            set_review_metadata(args.review_file, args.reviewer, args.reviewed_at)
        elif args.command == "export":
            export_review(args.candidates, args.review_file, args.output)
    except (KeyError, OSError, UnicodeError, urllib.error.URLError, ReviewError) as error:
        print(f"review workflow failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
