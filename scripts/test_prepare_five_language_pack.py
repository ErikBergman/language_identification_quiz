import unittest
from collections import Counter

import prepare_five_language_pack as pack


SPEC = pack.LanguageSpec(
    "tst",
    "Test",
    "xx_xx",
    "tst_Latn",
    "a" * 64,
    "b" * 64,
    "c" * 64,
)


def source_row(index: int, speaker: int, sentence_id: str | None = None) -> dict[str, object]:
    return {
        "rowIndex": index,
        "sentenceId": sentence_id or str(index),
        "sourceFilename": f"source-{speaker}-{index}.wav",
        "transcript": f"Transcript {index}",
        "normalizedTranscript": f"transcript {index}",
        "numSamples": 80_000 + index,
        "durationMs": 5_000,
        "gender": "unknown",
    }


class FiveLanguagePackTests(unittest.TestCase):
    def test_selects_speakers_before_clips_and_deduplicates_sentences(self):
        rows = []
        mapping = {}
        index = 0
        for speaker in (1, 2, 3):
            for sentence in range(12):
                sentence_id = "shared-sentence" if sentence == 0 else f"{speaker}-{sentence}"
                row = source_row(index, speaker, sentence_id)
                rows.append(row)
                mapping[str(row["sourceFilename"])] = speaker
                index += 1

        selected = pack.select_candidates(rows, mapping, SPEC)

        self.assertEqual(len(selected), pack.CANDIDATES_PER_LANGUAGE)
        self.assertEqual(len({row["sentenceId"] for row in selected}), len(selected))
        counts = sorted(Counter(int(row["speakerId"]) for row in selected).values())
        self.assertEqual(counts, [6, 7, 7])

    def test_resolves_duplicate_transcripts_by_expected_pcm_byte_length(self):
        selected = [source_row(0, 1)]
        selected[0]["speakerId"] = 1
        transcripts = {
            "xx_xx_0001": "transcript 0",
            "xx_xx_0002": "transcript 0",
        }
        expected_bytes = 44 + int(selected[0]["numSamples"]) * 2
        file_sizes = {
            "xx_xx/xx_xx_0001.wav": expected_bytes + 2,
            "xx_xx/xx_xx_0002.wav": expected_bytes,
        }

        candidates = pack.build_candidate_rows(selected, transcripts, file_sizes, SPEC)

        self.assertEqual(candidates[0]["mirrorSourcePath"], "xx_xx/xx_xx_0002.wav")

    def test_excludes_ambiguous_transcript_and_sample_identities(self):
        rows = []
        mapping = {}
        index = 0
        for speaker in (1, 2, 3):
            for sentence in range(10):
                row = source_row(index, speaker, f"{speaker}-{sentence}")
                rows.append(row)
                mapping[str(row["sourceFilename"])] = speaker
                index += 1
        duplicate = dict(rows[0])
        duplicate["sourceFilename"] = "ambiguous-copy.wav"
        duplicate["sentenceId"] = "ambiguous-copy"
        rows.append(duplicate)
        mapping["ambiguous-copy.wav"] = 1

        selected = pack.select_candidates(rows, mapping, SPEC)

        self.assertNotIn(rows[0]["sourceFilename"], {row["sourceFilename"] for row in selected})
        self.assertNotIn("ambiguous-copy.wav", {row["sourceFilename"] for row in selected})

    def test_live_selection_uses_three_distinct_qualified_speakers(self):
        clips = []
        for speaker in (1, 2, 3):
            for index in range(2):
                clips.append(
                    {
                        "candidateId": f"candidate-{speaker}-{index}",
                        "speakerKey": f"fleurs:xx_xx:{speaker}",
                        "qualified": True,
                        "outlierFlags": [],
                        "speakerMedianIntegratedLufs": -25.0,
                        "measurements": {
                            "integratedLufs": -25.0 + index,
                            "truePeakDbtp": -3.0,
                        },
                    }
                )

        selected = pack.select_live_clips(clips)

        self.assertEqual(len(selected), 3)
        self.assertEqual(len({clip["speakerKey"] for clip in selected}), 3)


if __name__ == "__main__":
    unittest.main()
