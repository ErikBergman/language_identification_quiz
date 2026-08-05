import unittest

import fetch_sib_fleurs_speaker_map as speaker_map


def page(rows: list[dict[str, object]]) -> dict[str, object]:
    return {
        "num_rows_total": len(rows),
        "rows": [{"row_idx": index, "row": row} for index, row in enumerate(rows)],
    }


class SpeakerMapGenerationTests(unittest.TestCase):
    def test_extracts_parallel_filename_and_speaker_lists(self):
        records = speaker_map.extract_records(
            [
                page(
                    [
                        {
                            "filename": ["b.wav", "a.wav"],
                            "speaker_id": [2, 1],
                        }
                    ]
                )
            ]
        )

        self.assertEqual(
            records,
            [
                {"sourceFilename": "a.wav", "speakerId": 1},
                {"sourceFilename": "b.wav", "speakerId": 2},
            ],
        )

    def test_rejects_mismatched_parallel_lists(self):
        with self.assertRaisesRegex(ValueError, "mismatched"):
            speaker_map.extract_records(
                [page([{"filename": ["a.wav"], "speaker_id": [1, 2]}])]
            )

    def test_builds_pinned_attributed_provenance(self):
        document = speaker_map.build_document(
            [{"sourceFilename": "a.wav", "speakerId": 1}]
        )

        self.assertEqual(document["source"]["sourceRelease"], speaker_map.SOURCE_RELEASE)
        self.assertEqual(document["source"]["license"], "CC-BY-SA-4.0")
        self.assertEqual(document["source"]["recordCount"], 1)

    def test_builds_an_explicit_language_config(self):
        document = speaker_map.build_document(
            [{"sourceFilename": "a.wav", "speakerId": 1}], "swe_Latn"
        )

        self.assertEqual(document["source"]["config"], "swe_Latn")
        self.assertTrue(document["source"]["datasetUrl"].endswith("/data/swe_Latn"))


if __name__ == "__main__":
    unittest.main()
