#!/usr/bin/env python3
"""Fetch and normalize a pinned SIB-FLEURS speaker mapping."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

DATASET = "WueNLP/sib-fleurs"
SOURCE_RELEASE = "cca3194c3b179faec8b67a05d1a8d4ab47390e7a"
CONFIG = "dan_Latn"
SPLIT = "test"
LICENSE = "CC-BY-SA-4.0"
PAGE_SIZE = 100
DEFAULT_OUTPUT = Path("data/source-metadata/sib-fleurs-dan_Latn-test-speakers.json")
DATASET_API_URL = f"https://huggingface.co/api/datasets/{DATASET}"
ROWS_URL_TEMPLATE = (
    "https://datasets-server.huggingface.co/rows?"
    f"dataset={DATASET.replace('/', '%2F')}&config={{config}}&split={SPLIT}"
    "&offset={offset}&length={length}"
)
USER_AGENT = "language-identification-quiz-speaker-map/1"


def request_json(url: str) -> object:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read())


def verify_current_release() -> None:
    metadata = request_json(DATASET_API_URL)
    if not isinstance(metadata, dict) or metadata.get("sha") != SOURCE_RELEASE:
        actual = metadata.get("sha") if isinstance(metadata, dict) else None
        raise ValueError(
            f"SIB-FLEURS current revision is {actual!r}; expected pinned {SOURCE_RELEASE}"
        )


def fetch_pages(config: str = CONFIG) -> list[dict[str, object]]:
    verify_current_release()
    pages: list[dict[str, object]] = []
    offset = 0
    total: int | None = None
    while total is None or offset < total:
        page = request_json(
            ROWS_URL_TEMPLATE.format(
                config=config,
                offset=offset,
                length=PAGE_SIZE,
            )
        )
        if not isinstance(page, dict):
            raise ValueError("Dataset Viewer returned a non-object page")
        page_total = page.get("num_rows_total")
        if not isinstance(page_total, int) or page_total <= 0:
            raise ValueError("Dataset Viewer page has no positive row count")
        if total is not None and page_total != total:
            raise ValueError("Dataset Viewer row count changed between pages")
        total = page_total
        pages.append(page)
        offset += PAGE_SIZE
        if len(pages) > 20:
            raise ValueError("Dataset Viewer pagination exceeded its safety limit")
    verify_current_release()
    return pages


def read_pages(paths: list[Path]) -> list[dict[str, object]]:
    pages = []
    for path in paths:
        page = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(page, dict):
            raise ValueError(f"{path} does not contain a JSON object")
        pages.append(page)
    return pages


def extract_records(pages: list[dict[str, object]]) -> list[dict[str, object]]:
    records: dict[str, int] = {}
    expected_total: int | None = None
    row_count = 0
    for page in pages:
        total = page.get("num_rows_total")
        if not isinstance(total, int) or total <= 0:
            raise ValueError("speaker-map page has no positive num_rows_total")
        if expected_total is not None and total != expected_total:
            raise ValueError("speaker-map pages disagree on num_rows_total")
        expected_total = total
        rows = page.get("rows")
        if not isinstance(rows, list):
            raise ValueError("speaker-map page has no rows array")
        row_count += len(rows)
        for item in rows:
            row = item.get("row") if isinstance(item, dict) else None
            filenames = row.get("filename") if isinstance(row, dict) else None
            speaker_ids = row.get("speaker_id") if isinstance(row, dict) else None
            if not isinstance(filenames, list) or not isinstance(speaker_ids, list):
                raise ValueError("speaker-map row is missing filename or speaker_id lists")
            if len(filenames) != len(speaker_ids):
                raise ValueError("speaker-map row has mismatched filename and speaker_id lists")
            for filename, speaker_id in zip(filenames, speaker_ids, strict=True):
                if not isinstance(filename, str) or not filename.endswith(".wav"):
                    raise ValueError("speaker-map row contains an invalid filename")
                if not isinstance(speaker_id, int) or isinstance(speaker_id, bool):
                    raise ValueError(f"speaker-map row has invalid speaker ID for {filename}")
                if filename in records:
                    raise ValueError(f"duplicate speaker mapping for {filename}")
                records[filename] = speaker_id
    if expected_total != row_count:
        raise ValueError(
            f"speaker-map pages contain {row_count} rows; expected {expected_total}"
        )
    if not records:
        raise ValueError("speaker mapping contains no clip records")
    return [
        {"sourceFilename": filename, "speakerId": records[filename]}
        for filename in sorted(records)
    ]


def build_document(
    records: list[dict[str, object]], config: str = CONFIG
) -> dict[str, object]:
    return {
        "schemaVersion": 1,
        "generatedBy": "scripts/fetch_sib_fleurs_speaker_map.py",
        "source": {
            "dataset": DATASET,
            "sourceRelease": SOURCE_RELEASE,
            "config": config,
            "split": SPLIT,
            "license": LICENSE,
            "attribution": "WueNLP SIB-FLEURS; derived from Google FLEURS.",
            "datasetUrl": (
                f"https://huggingface.co/datasets/{DATASET}/tree/{SOURCE_RELEASE}"
                f"/data/{config}"
            ),
            "recordCount": len(records),
        },
        "records": records,
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input-page",
        action="append",
        type=Path,
        default=[],
        help="Use a downloaded Dataset Viewer page; repeat for every page.",
    )
    parser.add_argument(
        "--config",
        default=CONFIG,
        help="Pinned SIB-FLEURS config to extract (for example swe_Latn).",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        pages = read_pages(args.input_page) if args.input_page else fetch_pages(args.config)
        document = build_document(extract_records(pages), args.config)
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as error:
        print(f"speaker-map generation failed: {error}", file=sys.stderr)
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {len(document['records'])} speaker mappings to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
