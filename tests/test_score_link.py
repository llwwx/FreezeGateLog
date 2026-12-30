import json
import unittest
from pathlib import Path

from freezegatelog import audit


class ScoreLink(unittest.TestCase):
    def setUp(self):
        self.log = json.loads(
            (Path(__file__).resolve().parents[1] / "examples/wrong-score.json").read_text(
                encoding="utf8"
            )
        )
        self.events = self.log["events"]
        self.report = self.events[-1]

    def issues(self):
        return audit(self.log, require_score_link=True)["reports"][0]["issues"]

    def test_wrong_score_even_though_both_evaluations_exist(self):
        self.assertEqual(self.issues(), ["score_data_mismatch"])
        self.assertFalse(audit(self.log)["pass"])
        self.report["score_event"] = 3
        self.assertEqual(self.issues(), [])

    def test_explicit_alias_can_share_evidence(self):
        self.log["splits"]["external"] = {"role": "holdout", "data_id": "test"}
        self.assertEqual(self.issues(), [])

    def test_forward_reference_and_label_access(self):
        self.report["score_event"] = 5
        self.events.append(self.events[3].copy())
        self.assertEqual(self.issues(), ["score_event_unavailable"])
        self.events[3]["kind"] = "labels"
        self.report["score_event"] = 3
        self.assertEqual(self.issues(), ["score_event_unavailable"])

    def test_missing_link_policy_and_nonblind_exemption(self):
        self.report.pop("score_event")
        self.assertTrue(audit(self.log)["pass"])
        self.assertEqual(self.issues(), ["score_link_missing"])
        self.report["blind"] = False
        self.assertEqual(self.issues(), [])

    def test_different_scored_revision(self):
        self.report["score_event"] = 3
        self.events[3]["revision"] = "old"
        self.assertEqual(self.issues(), ["score_revision_mismatch", "score_not_frozen"])

    def test_freezing_later_cannot_validate_early_score(self):
        self.events[1], self.events[3] = self.events[3], self.events[1]
        self.report["score_event"] = 1
        self.assertEqual(self.issues(), ["previous_evidence_exposure", "score_not_frozen"])

    def test_invalid_indices(self):
        for value in (True, -1, 1.0, None):
            self.report["score_event"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.issues()
        self.events.insert(0, None)
        with self.assertRaisesRegex(ValueError, "event 0"):
            self.issues()
