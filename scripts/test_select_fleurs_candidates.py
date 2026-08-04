import json
import unittest
from pathlib import Path

import select_fleurs_candidates as selector


def make_row(
    row_id: int, duration_ms: int = 8_000, speaker_id: int | None = None
) -> selector.SourceRow:
    return selector.SourceRow(
        row_id=str(row_id),
        source_filename=f"audio-{row_id}.wav",
        transcript=f"Transcript {row_id}",
        normalized_transcript=f"transcript {row_id}",
        num_samples=duration_ms * selector.SAMPLE_RATE_HZ // 1_000,
        gender="female",
        speaker_id=speaker_id if speaker_id is not None else (row_id % 3) + 1,
    )


class CandidateSelectionTests(unittest.TestCase):
    def test_parses_the_pinned_seven_field_format(self):
        text = "1\t123.wav\tRaw text\tnormalized text\tphones\t128000\tFEMALE\n"

        self.assertEqual(
            selector.parse_tsv(text),
            [
                selector.SourceRow(
                    row_id="1",
                    source_filename="123.wav",
                    transcript="Raw text",
                    normalized_transcript="normalized text",
                    num_samples=128_000,
                    gender="female",
                    speaker_id=None,
                )
            ],
        )

    def test_treats_quotes_as_literal_tsv_content(self):
        text = '1\t123.wav\t"Raw text"\t"normalized text\tphones\t128000\tMALE\n'

        row = selector.parse_tsv(text)[0]

        self.assertEqual(row.transcript, '"Raw text"')
        self.assertEqual(row.normalized_transcript, '"normalized text')

    def test_selection_is_independent_of_input_order(self):
        rows = [make_row(row_id) for row_id in range(40)]

        forward = selector.select_candidates(rows)
        reversed_input = selector.select_candidates(reversed(rows))

        self.assertEqual(forward, reversed_input)
        self.assertEqual(len(forward), selector.CANDIDATE_COUNT)

    def test_selection_respects_duration_bounds(self):
        rows = [make_row(row_id) for row_id in range(30)]
        rows.extend([make_row(100, 3_000), make_row(101, 21_000)])

        selected = selector.select_candidates(rows)

        self.assertNotIn("100", {row.row_id for row in selected})
        self.assertNotIn("101", {row.row_id for row in selected})

    def test_selection_keeps_only_one_recording_per_sentence(self):
        rows = [make_row(row_id) for row_id in range(30)]
        rows.append(
            selector.SourceRow(
                row_id="7",
                source_filename="another-7.wav",
                transcript="Transcript 7",
                normalized_transcript="transcript 7",
                num_samples=8_000 * selector.SAMPLE_RATE_HZ // 1_000,
                gender="male",
                speaker_id=2,
            )
        )

        selected = selector.select_candidates(rows)

        self.assertEqual(len({row.row_id for row in selected}), selector.CANDIDATE_COUNT)

    def test_selection_excludes_ambiguous_review_identities(self):
        rows = [make_row(row_id) for row_id in range(30)]
        ambiguous = make_row(7)
        rows.append(
            selector.SourceRow(
                row_id="different-sentence-id",
                source_filename="same-metadata.wav",
                transcript=ambiguous.transcript,
                normalized_transcript=ambiguous.normalized_transcript,
                num_samples=ambiguous.num_samples,
                gender="male",
                speaker_id=2,
            )
        )

        selected = selector.select_candidates(rows)

        self.assertNotIn("7", {row.row_id for row in selected})
        self.assertNotIn("different-sentence-id", {row.row_id for row in selected})

    def test_output_records_namespaced_speaker_identity(self):
        document = selector.build_output([make_row(7)])
        candidate = document["candidates"][0]

        self.assertEqual(candidate["speakerKey"], "fleurs:da_dk:2")
        self.assertTrue(candidate["speakerMetadataAvailable"])
        self.assertEqual(candidate["gender"], "female")
        self.assertEqual(candidate["sourceRecordId"], "audio-7")
        self.assertEqual(candidate["sourceSentenceId"], "7")
        self.assertEqual(document["selection"]["seed"], selector.SELECTION_SEED)

    def test_selection_balances_twenty_candidates_across_three_speakers(self):
        selected = selector.select_candidates([make_row(row_id) for row_id in range(60)])

        counts = {}
        for row in selected:
            counts[row.speaker_id] = counts.get(row.speaker_id, 0) + 1

        self.assertEqual(sorted(counts.values()), [6, 7, 7])
        self.assertTrue(
            all(
                left.speaker_id != right.speaker_id
                for left, right in zip(selected, selected[1:], strict=False)
            )
        )

    def test_selection_fails_when_mapping_has_fewer_than_three_speakers(self):
        rows = [make_row(row_id, speaker_id=(row_id % 2) + 1) for row_id in range(40)]

        with self.assertRaisesRegex(ValueError, "only 2 mapped speakers"):
            selector.select_candidates(rows)

    def test_serialization_is_stable_utf8_json(self):
        document = selector.build_output([make_row(7)])

        first = selector.serialize_output(document)
        second = selector.serialize_output(document)

        self.assertEqual(first, second)
        self.assertEqual(json.loads(first), document)

    def test_checked_in_speaker_mapping_is_pinned_and_has_three_speakers(self):
        repository = Path(__file__).resolve().parents[1]

        mapping = selector.load_speaker_map(repository / selector.DEFAULT_SPEAKER_MAP)

        self.assertEqual(len(mapping), 465)
        self.assertEqual(set(mapping.values()), {1, 2, 3})

    def test_checked_in_output_has_unique_pending_review_candidates(self):
        output_path = (
            Path(__file__).resolve().parents[1]
            / "data"
            / "candidates"
            / "fleurs-da_dk-test.json"
        )
        document = json.loads(output_path.read_text(encoding="utf-8"))
        candidates = document["candidates"]

        self.assertEqual(len(candidates), selector.CANDIDATE_COUNT)
        self.assertEqual(len({candidate["id"] for candidate in candidates}), len(candidates))
        self.assertEqual(
            len({candidate["sourceSentenceId"] for candidate in candidates}),
            len(candidates),
        )
        speaker_counts = {}
        for candidate in candidates:
            key = candidate["speakerKey"]
            speaker_counts[key] = speaker_counts.get(key, 0) + 1
        self.assertEqual(sorted(speaker_counts.values()), [6, 7, 7])
        self.assertTrue(all(key.startswith("fleurs:da_dk:") for key in speaker_counts))
        self.assertTrue(all(candidate["speakerMetadataAvailable"] for candidate in candidates))
        self.assertTrue(all(candidate["numSamples"] > 0 for candidate in candidates))
        self.assertEqual(document["selection"]["sourceRelease"], selector.SOURCE_RELEASE)
        self.assertEqual(
            document["selection"]["speakerMetadata"]["sourceRelease"],
            selector.SPEAKER_MAP_RELEASE,
        )


if __name__ == "__main__":
    unittest.main()
