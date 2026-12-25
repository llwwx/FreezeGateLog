# FreezeGateLog

![Actual positive/negative fixture demo](assets/demo.png)

**Check whether a blind evaluation claim survives declared experiment-access history.**

## Why
A holdout may cease to be blind when labels or scores are examined before freezing the model, or when the model is modified after seeing holdout results. An audit log can expose that sequence.

```sh
python freezegatelog.py examples/safe.json
python freezegatelog.py examples/broken.json
```
Bundle: splits maps split IDs to dev/holdout; events are an ordered list of change {revision}, freeze {revision}, access {split,kind:features/labels/score}, report {split,revision,blind:true/false}. Change invalidates active freeze. Any holdout labels/score access before freeze taints that split; a later change after access invalidates blind status for that split permanently. Feature-only access recorded but not taken as label leakage. Reports only declared history; does not prove events are complete or detect inaccessible external access. This is workflow discipline, not a training-data leakage oracle.

中文：根据记录的模型冻结、测试标签访问、打分和再次改动的时间顺序，审计“盲测”声明是否还能成立。允许研发诊断，但不能把已经用于调参的同一测试集说成独立盲测。

## Development

Run `python -m unittest discover -s tests -v` from this directory. Install from this checkout with `python -m pip install .` to use `freezegatelog`. Not a published registry package. License: 0BSD.

## Release example

Actual CLI output is saved in `examples/safe-report.json` and `examples/broken-report.json`. The demos deliberately exercise positive and negative cases; these are synthetic fixtures, not performance benchmarks. Both exit codes are tested.

GitHub Actions builds the sdist and wheel on Linux, macOS and Windows (Python 3.11/3.12), installs the wheel and verifies the console entry point outside the source tree. Hosted CI has not run yet. For a local release check, use a fresh virtual environment: install `build`, run `python -m build`, then `python tools/check_release.py --install` and the tests from the repository root.

## v0.2.0 improvements

Each split may now declare {role, data_id}. The same immutable dataset identity carries taint across aliases; a dataset simultaneously declared dev and holdout fails blind reporting. Legacy role strings remain supported. This relies on honest data IDs, not content-based detection. 防止仅改测试集名称就重置盲测状态。

### Regenerate the demonstration graphic

`python -m pip install matplotlib` then `python assets/render_demo.py`. The included PNG and editable SVG come from the saved local fixture reports, not invented benchmarks.
