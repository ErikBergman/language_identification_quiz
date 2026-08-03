#!/usr/bin/env python3
"""Select a reproducible review set from one pinned FLEURS metadata file."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import urllib.request
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

DATASET = "google/fleurs"
SOURCE_RELEASE = "70bb2e84b976b7e960aa89f1c648e09c59f894dd"
LANGUAGE_CONFIG = "da_dk"
LANGUAGE_ID = "dan"
SPLIT = "test"
SELECTION_SEED = 20_260_803
CANDIDATE_COUNT = 20
SAMPLE_RATE_HZ = 16_000
MIN_DURATION_MS = 4_000
MAX_DURATION_MS = 20_000
SOURCE_TSV_SHA256 = "84f731c8393f1ea0bcabee26ba6a9a797ec331b8ab4144054a2722955df803b6"
SOURCE_TSV_URL = (
    "https://huggingface.co/datasets/google/fleurs/resolve/"
    f"{SOURCE_RELEASE}/data/{LANGUAGE_CONFIG}/{SPLIT}.tsv"
)
DEFAULT_OUTPUT = Path("data/candidates/fleurs-da_dk-test.json")


@dataclass(frozen=True)
class SourceRow:
    row_id: str
    source_filename: str
    transcript: str
    normalized_transcript: str
    num_samples: int
    gender: str

    @property
    def duration_ms(self) -> int:
        return round((self.num_samples / SAMPLE_RATE_HZ) * 1_000)


def parse_tsv(text: str) -> list[SourceRow]:
    rows: list[SourceRow] = []
    for line_number, fields in enumerate(
        csv.reader(text.splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE), start=1
    ):
        if len(fields) != 7:
            raise ValueError(f"line {line_number} has {len(fields)} fields; expected 7")

        row_id, filename, transcript, normalized, _phonemes, num_samples, gender = fields
        if not row_id or not filename or not transcript or not normalized:
            raise ValueError(f"line {line_number} is missing required metadata")
        if not filename.endswith(".wav"):
            raise ValueError(f"line {line_number} does not reference a WAV file")

        try:
            sample_count = int(num_samples)
        except ValueError as error:
            raise ValueError(f"line {line_number} has invalid num_samples") from error
        if sample_count <= 0:
            raise ValueError(f"line {line_number} has non-positive num_samples")

        rows.append(
            SourceRow(
                row_id=row_id,
                source_filename=filename,
                transcript=transcript,
                normalized_transcript=normalized,
                num_samples=sample_count,
                gender=gender.lower(),
            )
        )

    if not rows:
        raise ValueError("source metadata contains no rows")
    return rows


def selection_rank(row: SourceRow, seed: int = SELECTION_SEED) -> str:
    identity = (
        f"{seed}:{DATASET}:{SOURCE_RELEASE}:{LANGUAGE_CONFIG}:{SPLIT}:"
        f"{row.row_id}:{row.source_filename}"
    )
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def select_candidates(
    rows: Iterable[SourceRow],
    count: int = CANDIDATE_COUNT,
    seed: int = SELECTION_SEED,
) -> list[SourceRow]:
    rows = list(rows)
    review_identity_counts = Counter(
        (row.normalized_transcript, row.num_samples) for row in rows
    )
    eligible = [
        row
        for row in rows
        if MIN_DURATION_MS <= row.duration_ms <= MAX_DURATION_MS
        and review_identity_counts[(row.normalized_transcript, row.num_samples)] == 1
    ]
    ranked = sorted(
        eligible,
        key=lambda row: (selection_rank(row, seed), row.row_id, row.source_filename),
    )
    selected: list[SourceRow] = []
    selected_sentence_ids: set[str] = set()
    for row in ranked:
        if row.row_id in selected_sentence_ids:
            continue
        selected.append(row)
        selected_sentence_ids.add(row.row_id)
        if len(selected) == count:
            return selected

    raise ValueError(
        f"only {len(selected)} unique sentences satisfy the duration bounds; need {count}"
    )


def build_output(rows: Iterable[SourceRow]) -> dict[str, object]:
    candidates = []
    for row in rows:
        source_record_id = Path(row.source_filename).stem
        candidates.append(
            {
                "id": f"candidate-fleurs-{LANGUAGE_CONFIG}-{SPLIT}-{source_record_id}",
                "languageId": LANGUAGE_ID,
                "source": "fleurs",
                "sourceRelease": SOURCE_RELEASE,
                "sourceConfig": LANGUAGE_CONFIG,
                "sourceSplit": SPLIT,
                "sourceRecordId": source_record_id,
                "sourceSentenceId": row.row_id,
                "sourceFilename": row.source_filename,
                "numSamples": row.num_samples,
                "durationMs": row.duration_ms,
                "transcript": row.transcript,
                "normalizedTranscript": row.normalized_transcript,
                "speakerKey": None,
                "speakerMetadataAvailable": False,
                "gender": row.gender,
            }
        )

    return {
        "schemaVersion": 1,
        "generatedBy": "scripts/select_fleurs_candidates.py",
        "selection": {
            "dataset": DATASET,
            "sourceRelease": SOURCE_RELEASE,
            "sourceMetadataUrl": SOURCE_TSV_URL,
            "sourceMetadataSha256": SOURCE_TSV_SHA256,
            "languageConfig": LANGUAGE_CONFIG,
            "languageId": LANGUAGE_ID,
            "split": SPLIT,
            "seed": SELECTION_SEED,
            "candidateCount": CANDIDATE_COUNT,
            "sampleRateHz": SAMPLE_RATE_HZ,
            "durationRangeMs": {"min": MIN_DURATION_MS, "max": MAX_DURATION_MS},
            "speakerMetadata": "unavailable-in-source-tsv",
        },
        "candidates": candidates,
    }


def fetch_source() -> bytes:
    request = urllib.request.Request(
        SOURCE_TSV_URL,
        headers={"User-Agent": "language-identification-quiz-candidate-selector/1"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def load_source(input_path: Path | None) -> bytes:
    return input_path.read_bytes() if input_path else fetch_source()


def verify_source(source_bytes: bytes) -> None:
    actual_hash = hashlib.sha256(source_bytes).hexdigest()
    if actual_hash != SOURCE_TSV_SHA256:
        raise ValueError(
            f"source metadata SHA-256 mismatch: expected {SOURCE_TSV_SHA256}, got {actual_hash}"
        )


def serialize_output(document: dict[str, object]) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        help="Use an already-downloaded copy of the pinned TSV instead of fetching it.",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        source_bytes = load_source(args.input)
        verify_source(source_bytes)
        source_rows = parse_tsv(source_bytes.decode("utf-8"))
        selected_rows = select_candidates(source_rows)
        document = build_output(selected_rows)
    except (OSError, UnicodeError, ValueError) as error:
        print(f"candidate selection failed: {error}", file=sys.stderr)
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(serialize_output(document), encoding="utf-8")
    print(f"wrote {len(selected_rows)} candidates to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
