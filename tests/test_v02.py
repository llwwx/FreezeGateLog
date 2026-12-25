import json, unittest
from pathlib import Path
from freezegatelog import audit


class V02(unittest.TestCase):
    def test_alias_cannot_reset_taint(self):
        b = json.loads(Path("examples/broken.json").read_text(encoding="utf-8"))
        b["splits"]["test"] = {"role": "holdout", "data_id": "D"}
        b["splits"]["alias"] = {"role": "holdout", "data_id": "D"}
        b["events"][-1]["split"] = "alias"
        r = audit(b)
        self.assertFalse(r["pass"])
        self.assertIn("previous_evidence_exposure", r["reports"][-1]["issues"])

    def test_alias_access(self):
        b = json.loads(Path("examples/safe.json").read_text(encoding="utf-8"))
        b["splits"]["test"] = {"role": "holdout", "data_id": "D"}
        b["splits"]["alias"] = {"role": "holdout", "data_id": "D"}
        b["events"][-1]["split"] = "alias"
        self.assertTrue(audit(b)["pass"])

    def test_dev_holdout_conflict(self):
        b = json.loads(Path("examples/safe.json").read_text(encoding="utf-8"))
        b["splits"]["val"] = {"role": "dev", "data_id": "D"}
        b["splits"]["test"] = {"role": "holdout", "data_id": "D"}
        self.assertIn(
            "same_data_declared_dev_and_holdout", audit(b)["reports"][-1]["issues"]
        )
