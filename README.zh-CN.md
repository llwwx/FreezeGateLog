<p align="center">
  <img src="assets/banner.zh-CN.svg" alt="FreezeGateLog · 评估  /  盲测审计" width="960">
</p>

<h1 align="center">FreezeGateLog</h1>

<p align="center"><strong>看过测试分数后，模型又改过吗？</strong></p>

<p align="center"><img src="assets/badges.zh-CN.svg" alt="Python 3.10+ · 运行依赖 0 · 版本 0.2.1 · Ruff 0.17.8 · 许可 0BSD" width="540"></p>

<p align="center"><a href="README.md">English</a> · <strong>简体中文</strong> · <a href="examples/">示例</a> · <a href="tests/">测试</a></p>

[快速开始](#快速开始) · [集成方式](#集成方式) · [输入与输出](#输入与输出) · [命令行参考](#命令行参考) · [适用范围与限制](#适用范围与限制) · [开发与验证](#开发与验证)

## 为什么使用 FreezeGateLog

团队冻结 `m1` 后查看测试分数，在事件 4 又修改模型得到 `m2`。重新冻结无法清除已看过的证据，因此事件 6 的盲测声明无法通过。

- 开发者在冻结候选模型之前读取留出集标签。
- 查看分数后继续改模型，新版本仍被标为盲测。
- 同一份数据使用两个别名，同时充当开发集与留出集。

![版本切换后，留出集身份保持不变](assets/concept.zh-CN.svg)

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

![实测命令行输出与退出码 · FreezeGateLog](assets/demo.zh-CN.svg)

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
