import json
import tempfile
import unittest
import wave
from pathlib import Path

import qualify_fleurs_audio as qualify


class AudioQualificationTests(unittest.TestCase):
    def test_measures_pcm_integrity_silence_and_full_scale_samples(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.wav"
            samples = ([0] * 1600) + ([32767, -32768, 1000, -1000] * 400)
            with wave.open(str(path), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(16000)
                audio.writeframes(
                    b"".join(int(sample).to_bytes(2, "little", signed=True) for sample in samples)
                )

            measurements = qualify.measure_pcm(path)

            self.assertEqual(measurements["sampleRateHz"], 16000)
            self.assertEqual(measurements["channels"], 1)
            self.assertEqual(measurements["bitsPerSample"], 16)
            self.assertEqual(measurements["fullScaleSampleCount"], 800)
            self.assertGreater(measurements["silentWindowRatio"], 0)

    def test_parses_ffmpeg_loudnorm_measurement(self):
        stderr = '''prefix
{
  "input_i" : "-37.90",
  "input_tp" : "-20.36",
  "input_lra" : "4.50",
  "input_thresh" : "-48.59"
}
suffix'''

        self.assertEqual(
            qualify.parse_loudnorm_json(stderr),
            {
                "integratedLufs": -37.9,
                "truePeakDbtp": -20.36,
                "loudnessRangeLu": 4.5,
                "loudnessThresholdLufs": -48.59,
            },
        )

    def test_flags_extreme_speaker_subgroups_and_within_speaker_outlier(self):
        clips = []
        values = {
            "speaker-1": [-42.0, -41.0, -40.0, -39.5, -39.0, -38.5, -25.0],
            "speaker-2": [-31.0, -30.5, -30.0, -29.5, -29.0, -28.5],
            "speaker-3": [-20.0, -19.5, -19.0, -18.5, -18.0, -17.5, -17.0],
        }
        for speaker, levels in values.items():
            for index, level in enumerate(levels):
                clips.append(
                    {
                        "candidateId": f"{speaker}-{index}",
                        "speakerKey": speaker,
                        "measurements": {"integratedLufs": level},
                        "outlierFlags": [],
                    }
                )

        subgroups = qualify.add_outlier_analysis(clips)

        by_speaker = {row["speakerKey"]: row for row in subgroups}
        self.assertEqual(by_speaker["speaker-1"]["flags"], ["lowest-median-loudness"])
        self.assertEqual(by_speaker["speaker-3"]["flags"], ["highest-median-loudness"])
        self.assertFalse(by_speaker["speaker-2"]["reviewRecommended"])
        outlier = next(clip for clip in clips if clip["candidateId"] == "speaker-1-6")
        self.assertIn("within-speaker-loudness-high", outlier["outlierFlags"])

    def test_balanced_selection_is_seeded_and_ignores_human_decisions(self):
        clips = []
        for speaker in range(1, 4):
            for index in range(7):
                clips.append(
                    {
                        "candidateId": f"candidate-{speaker}-{index}",
                        "speakerKey": f"speaker-{speaker}",
                        "qualified": True,
                        "outlierFlags": ["within-speaker-loudness-high"] if index == 0 else [],
                        "speakerMedianIntegratedLufs": -30.0,
                        "measurements": {
                            "integratedLufs": -30.0 + index / 10,
                            "truePeakDbtp": -1.0,
                            "fullScaleSampleRatio": 0.0,
                        },
                    }
                )

        selected = qualify.select_qualified_clips(clips, 20260803)

        counts = {speaker: 0 for speaker in ("speaker-1", "speaker-2", "speaker-3")}
        by_id = {clip["candidateId"]: clip for clip in clips}
        for candidate_id in selected:
            counts[by_id[candidate_id]["speakerKey"]] += 1
        self.assertEqual(counts, {"speaker-1": 4, "speaker-2": 3, "speaker-3": 3})
        self.assertFalse(any(candidate_id.endswith("-0") for candidate_id in selected))

    def test_checked_in_report_matches_current_inputs_and_policy(self):
        repository = Path(__file__).resolve().parents[1]
        report_path = repository / qualify.OUTPUT_PATH
        report = json.loads(report_path.read_text(encoding="utf-8"))

        self.assertEqual(report["rulesVersion"], qualify.RULES_VERSION)
        self.assertEqual(
            report["inputs"]["candidateFileSha256"],
            qualify.sha256_file(repository / qualify.CANDIDATE_PATH),
        )
        self.assertEqual(
            report["inputs"]["audioIndexFileSha256"],
            qualify.sha256_file(repository / qualify.AUDIO_INDEX_PATH),
        )
        self.assertEqual(
            report["inputs"]["qualificationScriptSha256"],
            qualify.sha256_file(repository / qualify.SCRIPT_PATH),
        )
        self.assertEqual(report["summary"]["candidateCount"], qualify.EXPECTED_CANDIDATES)
        self.assertEqual(report["summary"]["failedCount"], 0)
        self.assertEqual(report["summary"]["selectedCount"], qualify.SELECTED_CLIPS)
        self.assertFalse(report["summary"]["selectionUsesHumanDecisions"])
        self.assertEqual(len(report["clips"]), qualify.EXPECTED_CANDIDATES)
        self.assertTrue(all(clip["qualified"] for clip in report["clips"]))


if __name__ == "__main__":
    unittest.main()
