import json
import tempfile
import unittest
from pathlib import Path

import select_common_voice_candidates as selector


def make_row(
    speaker: int,
    clip: int = 0,
    sentence_id: str | None = None,
    duration_ms: int = 5_000,
) -> selector.SourceRow:
    return selector.SourceRow(
        client_id=f"private-contributor-{speaker}",
        path=f"clips/speaker-{speaker}-{clip}.mp3",
        sentence_id=sentence_id or f"sentence-{speaker}-{clip}",
        sentence=f"Danish sentence {speaker} {clip}",
        duration_ms=duration_ms,
        up_votes=2,
        down_votes=0,
        age="",
        gender="",
        accents="",
        variant="",
    )


class CommonVoiceSelectorTests(unittest.TestCase):
    def test_selects_twenty_speakers_before_clips(self):
        rows = [make_row(speaker, clip) for speaker in range(25) for clip in range(2)]

        selected = selector.select_candidates(rows)

        self.assertEqual(len(selected), 20)
        self.assertEqual(len({row.client_id for row in selected}), 20)
        self.assertEqual(len({row.sentence_id for row in selected}), 20)

    def test_selection_is_independent_of_input_order(self):
        rows = [make_row(speaker, clip) for speaker in range(25) for clip in range(2)]

        forward = selector.select_candidates(rows)
        reversed_rows = selector.select_candidates(reversed(rows))

        self.assertEqual(forward, reversed_rows)

    def test_filters_duration_and_votes(self):
        valid = [make_row(speaker) for speaker in range(20)]
        too_short = make_row(30, duration_ms=3_999)
        rejected = make_row(31)
        rejected = selector.SourceRow(**{**rejected.__dict__, "up_votes": 0, "down_votes": 1})

        selected = selector.select_candidates([too_short, rejected, *valid])

        self.assertEqual({row.client_id for row in selected}, {row.client_id for row in valid})

    def test_fails_closed_when_pool_has_fewer_than_twenty_speakers(self):
        rows = [make_row(speaker, clip) for speaker in range(19) for clip in range(3)]

        with self.assertRaisesRegex(ValueError, "19 distinct eligible speakers"):
            selector.select_candidates(rows)

    def test_skips_duplicate_sentence_across_speakers(self):
        rows = [make_row(speaker) for speaker in range(21)]
        rows[0] = make_row(0, sentence_id="shared")
        rows[1] = make_row(1, sentence_id="shared")

        selected = selector.select_candidates(rows)

        self.assertEqual(len(selected), 20)
        self.assertEqual(len({row.sentence_id for row in selected}), 20)

    def test_output_hashes_contributor_keys_and_never_exports_raw_ids(self):
        rows = [make_row(speaker) for speaker in range(20)]
        with tempfile.TemporaryDirectory() as directory:
            validated = Path(directory) / "validated.tsv"
            durations = Path(directory) / "clip_durations.tsv"
            validated.write_text("test validated input\n", encoding="utf-8")
            durations.write_text("test duration input\n", encoding="utf-8")

            document = selector.build_output(rows, validated, durations)
            serialized = selector.serialize_output(document)

        parsed = json.loads(serialized)
        speaker_keys = [candidate["speakerKey"] for candidate in parsed["candidates"]]
        self.assertEqual(len(set(speaker_keys)), 20)
        self.assertTrue(all(key.startswith("common-voice:da:") for key in speaker_keys))
        self.assertNotIn("private-contributor-", serialized)
        self.assertFalse(parsed["selection"]["rawContributorIdsExported"])

    def test_parses_current_common_voice_columns(self):
        durations = selector.parse_durations(
            "clip\tduration[ms]\nclips/one.mp3\t5432\n"
        )
        rows = selector.parse_validated(
            "client_id\tpath\tsentence_id\tsentence\tup_votes\tdown_votes\tage\tgender\taccents\tvariant\tlocale\n"
            "anonymous-id\tclips/one.mp3\ts1\tEn dansk sætning\t2\t0\ttwenties\tfemale\tJylland\t\tda\n",
            durations,
        )

        self.assertEqual(rows[0].duration_ms, 5432)
        self.assertEqual(rows[0].client_id, "anonymous-id")
        self.assertEqual(rows[0].accents, "Jylland")


if __name__ == "__main__":
    unittest.main()
