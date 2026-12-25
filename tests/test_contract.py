"""Exercise the checkout as users do and compare both controls with their reports."""

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from freezegatelog import audit, main

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    return json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf8"))


def run_cli(*args):
    return subprocess.run(
        [sys.executable, *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=90,
    )


class TestContract(unittest.TestCase):
    def test_direct_and_module_version(self):
        for command in (["freezegatelog.py"], ["-m", "freezegatelog"]):
            p = run_cli(*command, "--version")
            self.assertEqual((p.returncode, p.stdout.strip()), (0, "freezegatelog 0.2.1"))

    def test_cli_and_saved_reports(self):
        cases = [
            (["examples/safe.json"], "safe-report", 0, "PASS  reports=1  exposed=0"),
            (["examples/broken.json"], "broken-report", 1, "REVIEW  reports=1  exposed=1"),
        ]
        for arguments, report_name, code, summary in cases:
            with self.subTest(arguments=arguments):
                obj = run_cli("-m", "freezegatelog", *arguments, "--json")
                self.assertEqual(obj.returncode, code, obj.stderr)
                got, expected = json.loads(obj.stdout), load(report_name)

                self.assertEqual(got, expected)
                report = run_cli("freezegatelog.py", *arguments, "--summary")
                self.assertEqual(report.returncode, code, report.stderr)
                self.assertEqual(report.stdout.strip(), summary)
                for suffix in ("", ".zh-CN"):
                    self.assertIn(
                        summary, (ROOT / f"assets/demo{suffix}.svg").read_text(encoding="utf8")
                    )

    def test_ambiguous_output_mode(self):
        p = run_cli("-m", "freezegatelog", *["examples/safe.json"], "--summary", "--json")
        self.assertEqual(p.returncode, 2)
        self.assertIn("--summary", p.stderr)

    def test_invalid_input_never_looks_like_a_finding(self):
        valid = (ROOT / "examples" / "safe.json").read_text(encoding="utf8").lstrip()
        extra = [
            '"x":1,"x":2',
            '"x":NaN',
            '"x":Infinity',
            '"x":-Infinity',
            '"x":1e999',
            '"x":{"k":1,"k":2}',
        ]
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "bad.json"
            for payload in (
                "{",
                "{}",
                "null",
                "[]",
                "true",
                *("{" + s + "," + valid[1:] for s in extra),
            ):
                with self.subTest(payload=payload[:30]), redirect_stderr(io.StringIO()) as err:
                    path.write_text(payload, encoding="utf8")
                    self.assertEqual(main([str(path)]), 2)
                    self.assertIn("error:", err.getvalue())
            with path.open("wb") as f:
                f.truncate(16_000_001)
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(main([str(path)]), 2)
            self.assertIn("16 MB", err.getvalue())
            self.assertEqual(
                run_cli("-m", "freezegatelog", str(path.with_name("absent.json"))).returncode, 2
            )

    def test_determinism_and_input_ownership(self):
        for name in ("safe", "broken"):
            b = load(name)
            first = audit(b)
            self.assertEqual(b, load(name))
            self.assertEqual(audit(b), first)
            self.assertEqual(first, load(name + "-report"))


class TestFreezeTimeline(unittest.TestCase):
    def test_prior_reports_are_not_rewritten(self):
        safe = load("safe")
        b = load("broken")
        b["events"].insert(4, safe["events"][-1])
        b["events"].append(dict(b["events"][-1], blind=False))
        report = audit(b)
        self.assertEqual(
            [r["issues"] for r in report["reports"]], [[], ["previous_evidence_exposure"], []]
        )
        self.assertEqual(
            report["taint"]["test"], [{"event": 5, "reason": "changed_after_holdout_evidence"}]
        )

    def test_dev_and_unfrozen_claim(self):
        b = load("safe")
        b["events"][-1].update(split="val", revision="m2")
        self.assertEqual(
            audit(b)["reports"][0]["issues"],
            ["not_holdout", "revision_not_frozen", "no_declared_holdout_evaluation"],
        )

    def test_malformed_history(self):
        b = load("safe")
        for splits in (
            {},
            {"": "dev"},
            {"x": {"role": "holdout", "data_id": ""}},
            {"x": "training"},
        ):
            with self.assertRaises(ValueError):
                audit(dict(b, splits=splits))
        for events in (
            [],
            {},
            [{"type": "unknown"}],
            [{"type": "freeze", "revision": "m1"}],
            b["events"] + [b["events"][0]],
            b["events"] + [{"type": "access", "kind": "metrics", "split": "test"}],
            b["events"] + [{"type": "report", "blind": 1, "split": "test"}],
        ):
            with self.subTest(events=events), self.assertRaises(ValueError):
                audit(dict(b, events=events))

    def test_layered_interfaces(self):
        import io
        from contextlib import redirect_stdout

        from freezegatelog import main

        args = ["examples/safe.json"]
        with redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(main(args), 0)
        self.assertTrue(json.loads(stream.getvalue())["pass"])
        with redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(main([*args, "--summary"]), 0)
        self.assertTrue(stream.getvalue().startswith("PASS  "))

    def test_json_fraction_is_finite(self):
        from freezegatelog import _read_json

        self.assertEqual(_read_json('{"value": 1.25}')["value"], 1.25)
