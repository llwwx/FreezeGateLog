<h1 align="center">FreezeGateLog</h1>

<p align="center"><strong>Trace each blind evaluation back to a frozen revision and its score.</strong></p>

<p align="center"><strong>English</strong> · <a href="README.zh-CN.md">简体中文</a> · <a href="examples/">Examples</a> · <a href="tests/">Tests</a></p>

<p align="center"><img src="assets/banner.svg" alt="The report cites event 2 for external. The test score is event 3." width="960"></p>

**Inspect one report**  ·  The [event log](examples/wrong-score.json) freezes `m1` before either score. But the test report cites event `2` for `external`. Find the mismatch in a minute with Python 3.10+.

```bash
python freezegatelog.py examples/wrong-score.json --require-score-link --summary
```

```text
REVIEW  reports=1  exposed=0  score_link_issues=1
```

Exit `1` flags the link. The test score is event `3`. Read `score_link_issues` alongside `exposed`. The tool only sees events in your log.

<p align="center"><img src="assets/badges.svg" alt="Python 3.10+ · Dependencies 0 · Version 0.2.1 · Ruff 0.17.8 · License 0BSD" width="635"></p>

[Quick start](#quick-start) · [Integration](#integration) · [Data contract](#data-contract) · [CLI reference](#cli-reference) · [Scope and limits](#scope-and-limits) · [Development and verification](#development-and-verification)

## Why FreezeGateLog?

Revision `m1` is frozen before the team sees the test score. The next change creates `m2` at event 4. Freezing `m2` cannot erase the earlier evidence, so its blind claim at event 6 fails.

- A developer reads holdout labels before freezing the candidate.
- A score influences a later revision reported as blind.
- An alias gives the same dataset both development and holdout roles.

![The m2 revision follows access to the m1 test score.](assets/concept.svg)

## Quick start

From the repository root, use Python 3.10+ · standard library only.

```bash
python -m pip install .
freezegatelog examples/safe.json --summary
python -m freezegatelog examples/safe.json --json
```

To exercise a deliberate failure directly from the checkout, run the next command. Exit `1` is expected. Omit `--summary` for the full JSON report.

```bash
python freezegatelog.py examples/broken.json --summary
```

![The last two examples flag exposure and an incorrect score link separately.](assets/demo.svg)

[Passing report](examples/safe-report.json) · [Failing report](examples/broken-report.json) · [Original plot](assets/demo.png). Both controls use synthetic data.

## Integration

Replay events in list order, starting at zero. A change invalidates the active freeze. Label or score access before freezing marks the data identity as exposed. A change after seeing evidence does the same. Only blind reports invoke the blind-evaluation checks.

```python
import json
from pathlib import Path
from freezegatelog import audit

events = json.loads(Path("examples/broken.json").read_text(encoding="utf-8"))
report = audit(events)
assert report["taint"]["test"][0]["event"] == 4
assert report["reports"][0]["issues"] == ["previous_evidence_exposure"]
```

After installing the project in CI, add this step. Replace the control with your own input when auditing a real run.

```yaml
- name: Check FreezeGateLog control
  run: python -m freezegatelog examples/safe.json --summary
```

### Trace the score behind a report

Set a blind report’s `score_event` to a zero-based index in `events`. It must point backward to a `score` access on the same data identity, with the report revision frozen at that moment. A score may declare its own `revision` or inherit the current one. Links are checked whenever supplied. Use `audit(events, require_score_link=True)` to require a link on every blind claim.

Missing links and unavailable events are findings. A negative, fractional or Boolean index is malformed input. The checker ignores links on nonblind reports.

## Data contract

| Field | Contract |
|---|---|
| `splits` | Map each alias to `dev` or `holdout`, or to an object with `role` and `data_id`. An alias alone becomes its own identity. |
| `change, freeze` | Change requires a fresh `revision`. Freeze must name the current revision. |
| `access` | Supply `split` and `kind`. Only `labels` and `score` count as evidence. `features` alone does not. |
| `report` | At least one report with `split` and Boolean `blind`. Blind claims require a frozen `revision` and declared evaluation. |
| `reports, taint` | Per-claim issues plus the event and reason for each exposed data ID. |

First `reports` record from the failing report

```json
{
  "event": 6,
  "split": "test",
  "blind": true,
  "issues": [
    "previous_evidence_exposure"
  ]
}
```

## CLI reference

| Argument | Behavior |
|---|---|
| `bundle` | UTF-8 JSON file up to 16,000,000 bytes. Rejects duplicate keys and nonfinite numbers. |
| `--require-score-link` | Require a link for every blind report and count link issues in summaries. |
| `--summary` | Print a one-line verdict and counts. |
| `--json` | Print the full report. This is the default. |
| `--version` | Show the release version. |
| `-h, --help` | List options and usage. |

| Exit | Meaning |
|---|---|
| `0` | Control passed or the requested help or version was displayed. |
| `1` | A valid run produced findings. |
| `2` | Invalid arguments, data or input file. |

## Scope and limits

A clean log relies on accurate event order and honest data IDs. The checker cannot observe unrecorded access, infer data overlap or certify independence.

## Development and verification

Use a fresh environment and a clean `dist/` directory. [CI](.github/workflows/ci.yml) covers Python 3.11 and 3.12 on Linux, Windows and macOS.

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python tools/check_release.py --install
python -m unittest discover -s tests -v
```

The [release check](tools/check_release.py) runs the installed command from a temporary directory. To regenerate the original plot separately, install `matplotlib` and run `python assets/render_demo.py`. This writes `demo.png` and `fixture-chart.svg` under `assets/`.

[Changelog](CHANGELOG.md) · [GitHub Actions](https://github.com/llwwx/FreezeGateLog/actions/workflows/ci.yml)

## License

[0BSD](LICENSE)
