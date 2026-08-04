import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import review_fleurs_candidates as review


def make_candidate(index: int, speaker: int | None = None) -> dict[str, object]:
    return {
        "id": f"candidate-{index}",
        "languageId": "dan",
        "source": "fleurs",
        "sourceRecordId": str(index),
        "normalizedTranscript": f"text {index}",
        "numSamples": 80_000 + index,
        "durationMs": 5_000,
        "speakerKey": f"fleurs:da_dk:{speaker if speaker is not None else index % 3}",
    }


def make_review(candidates: list[dict[str, object]]) -> dict[str, object]:
    decisions = []
    for index, candidate in enumerate(candidates):
        accepted = index < review.APPROVED_COUNT
        decisions.append(
            {
                "candidateId": candidate["id"],
                "audio": {
                    "sourceRelease": review.MIRROR_RELEASE,
                    "sourcePath": f"da_dk/da_dk_{index:04d}.wav",
                    "byteLength": 160_044 + index * 2,
                    "sha256": hashlib.sha256(str(index).encode()).hexdigest(),
                },
                "decision": "accepted" if accepted else "rejected",
                "rejectReason": None if accepted else "excessively-long",
                "notes": None,
            }
        )
    return {
        "candidateFileSha256": "candidate-hash",
        "reviewer": "Test Reviewer",
        "reviewedAt": "2026-08-03",
        "decisions": decisions,
    }


class ReviewWorkflowTests(unittest.TestCase):
    def test_resolves_mirror_audio_by_transcript_and_exact_pcm_size(self):
        candidates = [make_candidate(1)]
        expected_size = 44 + int(candidates[0]["numSamples"]) * 2
        transcripts = {"da_dk_0007": "text 1", "da_dk_0008": "text 1"}
        files = {
            "da_dk/da_dk_0007.wav": expected_size,
            "da_dk/da_dk_0008.wav": expected_size + 2,
        }

        resolved = review.resolve_audio_paths(candidates, transcripts, files)

        self.assertEqual(resolved["candidate-1"], ("da_dk/da_dk_0007.wav", expected_size))

    def test_rejects_ambiguous_mirror_audio(self):
        candidates = [make_candidate(1)]
        expected_size = 44 + int(candidates[0]["numSamples"]) * 2
        transcripts = {"da_dk_0007": "text 1", "da_dk_0008": "text 1"}
        files = {
            "da_dk/da_dk_0007.wav": expected_size,
            "da_dk/da_dk_0008.wav": expected_size,
        }

        with self.assertRaisesRegex(review.ReviewError, "resolved to 2"):
            review.resolve_audio_paths(candidates, transcripts, files)

    def test_requires_a_reason_for_every_rejection(self):
        candidates = [make_candidate(index) for index in range(20)]
        candidate_document = {"candidates": candidates}
        review_document = make_review(candidates)
        review_document["decisions"][10]["rejectReason"] = None

        with self.assertRaisesRegex(review.ReviewError, "needs an allowed rejection reason"):
            review.validate_review(candidate_document, review_document, "candidate-hash")

    def test_requires_exactly_ten_approvals(self):
        candidates = [make_candidate(index) for index in range(20)]
        candidate_document = {"candidates": candidates}
        review_document = make_review(candidates)
        review_document["decisions"][10]["decision"] = "accepted"
        review_document["decisions"][10]["rejectReason"] = None

        with self.assertRaisesRegex(review.ReviewError, "11 approvals"):
            review.validate_review(candidate_document, review_document, "candidate-hash")

    def test_requires_a_speaker_key_for_every_approval(self):
        candidates = [make_candidate(index) for index in range(20)]
        candidates[0]["speakerKey"] = None

        with self.assertRaisesRegex(review.ReviewError, "needs an anonymous speakerKey"):
            review.validate_review(
                {"candidates": candidates}, make_review(candidates), "candidate-hash"
            )

    def test_requires_at_least_three_speakers(self):
        candidates = [make_candidate(index) for index in range(20)]
        for index in range(review.APPROVED_COUNT):
            candidates[index]["speakerKey"] = f"fleurs:da_dk:{index % 2}"

        with self.assertRaisesRegex(review.ReviewError, "at least 3 speakers"):
            review.validate_review(
                {"candidates": candidates}, make_review(candidates), "candidate-hash"
            )

    def test_rejects_more_than_four_clips_from_one_speaker(self):
        candidates = [make_candidate(index) for index in range(20)]
        speaker_ids = [1, 1, 1, 1, 1, 2, 2, 2, 3, 3]
        for index, speaker_id in enumerate(speaker_ids):
            candidates[index]["speakerKey"] = f"fleurs:da_dk:{speaker_id}"

        with self.assertRaisesRegex(review.ReviewError, "at most 4 clips per speaker"):
            review.validate_review(
                {"candidates": candidates}, make_review(candidates), "candidate-hash"
            )

    def test_exports_a_quiz_manifest_with_ten_approved_clips(self):
        candidates = [make_candidate(index) for index in range(20)]
        review_document = make_review(candidates)

        accepted, decisions = review.validate_review(
            {"candidates": candidates}, review_document, "candidate-hash"
        )
        manifest = review.build_manifest_export(accepted, decisions)

        self.assertEqual(len(manifest["clips"]), review.APPROVED_COUNT)
        self.assertEqual(manifest["languages"], [{"id": "dan", "name": "Danish"}])
        self.assertTrue(all(clip["languageId"] == "dan" for clip in manifest["clips"]))
        speaker_counts = {}
        for clip in manifest["clips"]:
            key = clip["speakerKey"]
            speaker_counts[key] = speaker_counts.get(key, 0) + 1
        self.assertEqual(len(speaker_counts), review.MIN_APPROVED_SPEAKERS)
        self.assertLessEqual(max(speaker_counts.values()), review.MAX_APPROVED_CLIPS_PER_SPEAKER)

    def test_checked_in_completed_review_matches_approved_fragment(self):
        repository = Path(__file__).resolve().parents[1]
        candidate_path = repository / review.CANDIDATE_PATH
        review_path = repository / review.REVIEW_PATH
        approved_path = repository / review.EXPORT_PATH

        candidates = review.read_json(candidate_path)
        review_document = review.read_json(review_path)
        accepted, decisions = review.validate_review(
            candidates, review_document, review.sha256_file(candidate_path)
        )

        self.assertEqual(
            review.build_manifest_export(accepted, decisions),
            review.read_json(approved_path),
        )

    def test_records_reviewer_and_iso_review_date(self):
        with tempfile.TemporaryDirectory() as directory:
            review_path = Path(directory) / "review.json"
            review_path.write_text(json.dumps({"decisions": []}), encoding="utf-8")

            review.set_review_metadata(review_path, "  Erik  ", "2026-08-03")

            document = json.loads(review_path.read_text(encoding="utf-8"))
            self.assertEqual(document["reviewer"], "Erik")
            self.assertEqual(document["reviewedAt"], "2026-08-03")

    def test_rejects_non_iso_review_date(self):
        with tempfile.TemporaryDirectory() as directory:
            review_path = Path(directory) / "review.json"
            review_path.write_text(json.dumps({"decisions": []}), encoding="utf-8")

            with self.assertRaisesRegex(review.ReviewError, "YYYY-MM-DD"):
                review.set_review_metadata(review_path, "Erik", "03/08/2026")


if __name__ == "__main__":
    unittest.main()
