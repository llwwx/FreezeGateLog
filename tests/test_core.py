import json
import unittest
from pathlib import Path

from freezegatelog import audit


def f(n="safe"):
    return json.loads(Path("examples/" + n + ".json").read_text(encoding="utf-8"))


class Test(unittest.TestCase):
    def test_safe(self):
        self.assertTrue(audit(f())["pass"])

    def test_post_change(self):
        self.assertFalse(audit(f("broken"))["pass"])

    def test_premature(self):
        b = f()
        b["events"].insert(1, {"type": "access", "split": "test", "kind": "labels"})
        self.assertFalse(audit(b)["pass"])

    def test_feature_only(self):
        b = f()
        b["events"].insert(1, {"type": "access", "split": "test", "kind": "features"})
        self.assertTrue(audit(b)["pass"])

    def test_external(self):
        b = f("broken")
        b["events"].insert(-1, {"type": "access", "split": "external", "kind": "score"})
        b["events"][-1]["split"] = "external"
        self.assertTrue(audit(b)["pass"])

    def test_no_eval(self):
        b = f()
        b["events"].pop(-2)
        self.assertFalse(audit(b)["pass"])
