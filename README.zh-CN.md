<h1 align="center">FreezeGateLog</h1>

<p align="center"><strong>把每份盲测报告追溯到对应的冻结版本和评分事件。</strong></p>

<p align="center"><a href="README.md">English</a> · <strong>简体中文</strong> · <a href="examples/">示例</a> · <a href="tests/">测试</a></p>

<p align="center"><img src="assets/banner.zh-CN.svg" alt="测试报告引用了外部评估的事件 2，测试分数在事件 3。" width="960"></p>

**一分钟复核盲测报告**  ·  [事件日志](examples/wrong-score.json) 中，模型 `m1` 在两次评分前都已冻结。不过，测试报告引用的是 `external` 的事件 `2`。在仓库根目录用 Python 3.10+ 检查这条引用。

```bash
python freezegatelog.py examples/wrong-score.json --require-score-link --summary
```

```text
REVIEW  reports=1  exposed=0  score_link_issues=1
```

退出码 `1` 提示引用有误。对应的测试分数在事件 `3`。要同时查看 `score_link_issues` 和 `exposed`。工具只检查日志中记录的事件。

<p align="center"><img src="assets/badges.zh-CN.svg" alt="Python 3.10+ · 运行依赖 0 · 版本 0.2.1 · Ruff 0.17.8 · 许可 0BSD" width="531"></p>

[快速开始](#快速开始) · [集成方式](#集成方式) · [输入与输出](#输入与输出) · [命令行参考](#命令行参考) · [适用范围与限制](#适用范围与限制) · [开发与验证](#开发与验证)

## 为什么使用 FreezeGateLog

团队冻结 `m1` 后查看测试分数，在事件 4 又修改模型得到 `m2`。重新冻结无法清除已看过的证据，因此事件 6 的盲测声明无法通过。

- 开发者在冻结候选模型之前读取留出集标签。
- 查看分数后继续改模型，新版本仍被标为盲测。
- 同一份数据使用两个别名，同时充当开发集与留出集。

![在访问 m1 测试分数后才产生 m2，重新冻结仍有暴露风险。](assets/concept.zh-CN.svg)

## 快速开始

在仓库根目录运行，使用 Python 3.10+ · 仅需标准库。

```bash
python -m pip install .
freezegatelog examples/safe.json --summary
python -m freezegatelog examples/safe.json --json
```

下面直接运行源码中的反例，预期退出码为 `1`。去掉 `--summary` 即可获得完整 JSON 报告。

```bash
python freezegatelog.py examples/broken.json --summary
```

![后两次运行分别发现历史暴露和分数错引。](assets/demo.zh-CN.svg)

[通过报告](examples/safe-report.json) · [失败报告](examples/broken-report.json) · [原始图表](assets/demo.png)。对照案例使用合成数据。

## 集成方式

按列表顺序从 0 开始回放事件。改动会撤销当前冻结。冻结前读取标签或分数，或看过结果后再次改动，都会在数据身份上留下接触记录。仅对明确声明为盲测的报告检查盲测条件。

```python
import json
from pathlib import Path
from freezegatelog import audit

events = json.loads(Path("examples/broken.json").read_text(encoding="utf-8"))
report = audit(events)
assert report["taint"]["test"][0]["event"] == 4
assert report["reports"][0]["issues"] == ["previous_evidence_exposure"]
```

在 CI 安装项目后加入下列步骤。接入实际任务时，请改用自己的输入。

```yaml
- name: Check FreezeGateLog control
  run: python -m freezegatelog examples/safe.json --summary
```

### 追溯报告采用的分数

把盲测报告的 `score_event` 设为 `events` 中从零开始的索引。它必须指向此前发生的 `score` 访问，数据身份一致，且报告版本在打分时已冻结。打分事件可自行指定 `revision`，省略时取当前版本。只要提供索引就会核对。使用 `audit(events, require_score_link=True)` 可要求每条盲测声明都绑定分数。

缺少必需的链接或找不到对应打分事件会产生复核项。负数、小数和布尔索引属于输入错误。非盲测报告不检查该链接。

## 输入与输出

| 字段 | 约束与含义 |
|---|---|
| `splits` | 别名映射到 `dev`、`holdout` 或含 `role` 与 `data_id` 的对象。简写时以别名自身为数据身份。 |
| `change, freeze` | 每次 change 都需新 `revision`，freeze 必须对应当前版本。 |
| `access` | 提供 `split` 与 `kind`。只有 `labels` 和 `score` 计入证据，仅访问 `features` 不计入。 |
| `report` | 至少一条报告，提供 `split` 和布尔值 `blind`。盲测须有冻结的 `revision` 与评估访问记录。 |
| `reports, taint` | 逐条声明的问题，以及各数据身份接触证据的事件位置和原因。 |

失败报告中 `reports` 的第一项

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

## 命令行参考

| 参数 | 作用 |
|---|---|
| `bundle` | UTF-8 JSON 文件，最多 16,000,000 字节，拒绝重复键和非有限数。 |
| `--require-score-link` | 要求每条盲测报告关联打分记录，在摘要中统计链接问题。 |
| `--summary` | 输出一行结论和统计量。 |
| `--json` | 输出完整报告，默认采用此格式。 |
| `--version` | 显示版本号。 |
| `-h, --help` | 查看参数和用法。 |

| 退出码 | 含义 |
|---|---|
| `0` | 检查通过，或成功显示帮助、版本。 |
| `1` | 运行完成并发现问题。 |
| `2` | 参数、数据或输入文件无效。 |

## 适用范围与限制

判断依赖准确的事件顺序与数据身份。工具无法观察未记录的访问、推断数据重叠或证明独立性。

## 开发与验证

请在独立环境中运行，并确保 `dist/` 为空。[CI](.github/workflows/ci.yml) 覆盖 Linux、Windows 和 macOS 上的 Python 3.11、3.12。

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python tools/check_release.py --install
python -m unittest discover -s tests -v
```

[发布检查](tools/check_release.py) 会在临时目录中调用安装后的命令。若要单独重新生成原始图表，安装 `matplotlib` 后运行 `python assets/render_demo.py`，结果为 `assets/` 下的 `demo.png` 与 `fixture-chart.svg`。

[变更记录](CHANGELOG.md) · [GitHub Actions](https://github.com/llwwx/FreezeGateLog/actions/workflows/ci.yml)

## 许可证

[0BSD](LICENSE)
