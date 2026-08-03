#!/usr/bin/env python3
"""Select Danish Common Voice candidates by speaker, then by clip.

This script intentionally does not download Common Voice. The person running it
must obtain the pinned release after reviewing and accepting the upstream terms.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

DATASET = "Mozilla Common Voice Scripted Speech"
DATASET_ID = "cmn2cptsh01hymm07mulngxv0"
SOURCE_RELEASE = "cv-corpus-25.0-2026-03-09"
LOCALE = "da"
LANGUAGE_ID = "dan"
SELECTION_SEED = 20_260_803
CANDIDATE_COUNT = 20
MIN_DURATION_MS = 4_000
MAX_DURATION_MS = 20_000
DEFAULT_OUTPUT = Path("data/candidates/common-voice-da-v25.json")


@dataclass(frozen=True)
class SourceRow:
    client_id: str
    path: str
    sentence_id: str
    sentence: str
    duration_ms: int
    up_votes: int
    down_votes: int
    age: str
    gender: str
    accents: str
    variant: str


def parse_int(value: str, field: str, line_number: int) -> int:
    try:
        return int(value)
    except ValueError as error:
        raise ValueError(f"line {line_number} has invalid {field}") from error


def parse_durations(text: str) -> dict[str, int]:
    reader = csv.DictReader(text.splitlines(), delimiter="\t")
    if reader.fieldnames is None or not {"clip", "duration[ms]"}.issubset(reader.fieldnames):
        raise ValueError("duration TSV must contain clip and duration[ms] columns")

    durations: dict[str, int] = {}
    for line_number, row in enumerate(reader, start=2):
        clip = (row.get("clip") or "").strip()
        if not clip or clip in durations:
            raise ValueError(f"line {line_number} has a missing or duplicate clip path")
        duration_ms = parse_int((row.get("duration[ms]") or "").strip(), "duration", line_number)
        if duration_ms <= 0:
            raise ValueError(f"line {line_number} has non-positive duration")
        durations[clip] = duration_ms
    if not durations:
        raise ValueError("duration TSV contains no rows")
    return durations


def parse_validated(text: str, durations: dict[str, int]) -> list[SourceRow]:
    reader = csv.DictReader(text.splitlines(), delimiter="\t")
    required = {
        "client_id",
        "path",
        "sentence_id",
        "sentence",
        "up_votes",
        "down_votes",
        "locale",
    }
    if reader.fieldnames is None or not required.issubset(reader.fieldnames):
        missing = sorted(required.difference(reader.fieldnames or []))
        raise ValueError(f"validated TSV is missing columns: {', '.join(missing)}")

    rows: list[SourceRow] = []
    for line_number, row in enumerate(reader, start=2):
        client_id = (row.get("client_id") or "").strip()
        path = (row.get("path") or "").strip()
        sentence_id = (row.get("sentence_id") or "").strip()
        sentence = (row.get("sentence") or "").strip()
        locale = (row.get("locale") or "").strip()
        if not client_id or not path or not sentence_id or not sentence:
            raise ValueError(f"line {line_number} is missing required metadata")
        if locale != LOCALE:
            continue
        if path not in durations:
            raise ValueError(f"line {line_number} has no entry in the duration TSV")
        rows.append(
            SourceRow(
                client_id=client_id,
                path=path,
                sentence_id=sentence_id,
                sentence=sentence,
                duration_ms=durations[path],
                up_votes=parse_int((row.get("up_votes") or "").strip(), "up_votes", line_number),
                down_votes=parse_int(
                    (row.get("down_votes") or "").strip(), "down_votes", line_number
                ),
                age=(row.get("age") or "").strip(),
                gender=(row.get("gender") or "").strip(),
                accents=(row.get("accents") or "").strip(),
                variant=(row.get("variant") or "").strip(),
            )
        )
    if not rows:
        raise ValueError(f"validated TSV contains no {LOCALE} rows")
    return rows


def stable_rank(kind: str, *values: str, seed: int = SELECTION_SEED) -> str:
    identity = ":".join(
        (str(seed), DATASET_ID, SOURCE_RELEASE, LOCALE, kind, *values)
    )
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def speaker_key(client_id: str) -> str:
    digest = hashlib.sha256(
        f"{DATASET_ID}:{SOURCE_RELEASE}:{LOCALE}:{client_id}".encode("utf-8")
    ).hexdigest()
    return f"common-voice:{LOCALE}:{digest}"


def select_candidates(
    rows: Iterable[SourceRow],
    count: int = CANDIDATE_COUNT,
    seed: int = SELECTION_SEED,
) -> list[SourceRow]:
    eligible = [
        row
        for row in rows
        if MIN_DURATION_MS <= row.duration_ms <= MAX_DURATION_MS
        and row.up_votes > row.down_votes
    ]
    by_speaker: dict[str, list[SourceRow]] = defaultdict(list)
    for row in eligible:
        by_speaker[row.client_id].append(row)

    ranked_speakers = sorted(
        by_speaker,
        key=lambda client_id: (stable_rank("speaker", client_id, seed=seed), client_id),
    )
    selected: list[SourceRow] = []
    used_sentences: set[str] = set()
    for client_id in ranked_speakers:
        clips = sorted(
            by_speaker[client_id],
            key=lambda row: (
                stable_rank("clip", client_id, row.path, row.sentence_id, seed=seed),
                row.path,
            ),
        )
        candidate = next((row for row in clips if row.sentence_id not in used_sentences), None)
        if candidate is None:
            continue
        selected.append(candidate)
        used_sentences.add(candidate.sentence_id)
        if len(selected) == count:
            return selected

    raise ValueError(
        f"only {len(selected)} distinct eligible speakers with unique sentences are available; "
        f"need {count}"
    )


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_output(
    rows: Iterable[SourceRow], validated_path: Path, durations_path: Path
) -> dict[str, object]:
    candidates = []
    for row in rows:
        record_id = Path(row.path).stem
        candidates.append(
            {
                "id": f"candidate-common-voice-{LOCALE}-{record_id}",
                "languageId": LANGUAGE_ID,
                "source": "common-voice",
                "sourceRelease": SOURCE_RELEASE,
                "sourceDatasetId": DATASET_ID,
                "sourceLocale": LOCALE,
                "sourceRecordId": record_id,
                "sourcePath": row.path,
                "sourceSentenceId": row.sentence_id,
                "durationMs": row.duration_ms,
                "transcript": row.sentence,
                "speakerKey": speaker_key(row.client_id),
                "speakerMetadataAvailable": True,
                "age": row.age or None,
                "gender": row.gender or None,
                "accents": row.accents or None,
                "variant": row.variant or None,
                "reviewDecision": "pending",
            }
        )

    return {
        "schemaVersion": 1,
        "generatedBy": "scripts/select_common_voice_candidates.py",
        "selection": {
            "dataset": DATASET,
            "sourceDatasetId": DATASET_ID,
            "sourceRelease": SOURCE_RELEASE,
            "locale": LOCALE,
            "languageId": LANGUAGE_ID,
            "seed": SELECTION_SEED,
            "candidateCount": CANDIDATE_COUNT,
            "durationRangeMs": {"min": MIN_DURATION_MS, "max": MAX_DURATION_MS},
            "validatedTsvSha256": sha256_file(validated_path),
            "durationsTsvSha256": sha256_file(durations_path),
            "selectionOrder": "speaker-first-one-clip-per-speaker",
            "rawContributorIdsExported": False,
        },
        "candidates": candidates,
    }


def serialize_output(document: dict[str, object]) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validated-tsv", required=True, type=Path)
    parser.add_argument("--durations-tsv", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        durations = parse_durations(args.durations_tsv.read_text(encoding="utf-8"))
        rows = parse_validated(args.validated_tsv.read_text(encoding="utf-8"), durations)
        selected = select_candidates(rows)
        document = build_output(selected, args.validated_tsv, args.durations_tsv)
    except (OSError, UnicodeError, ValueError) as error:
        print(f"speaker-aware candidate selection failed: {error}", file=sys.stderr)
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(serialize_output(document), encoding="utf-8")
    print(f"wrote {len(selected)} candidates from {len(selected)} speakers to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
