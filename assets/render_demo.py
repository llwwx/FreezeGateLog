"""Generate an editable SVG and high-resolution PNG from bundled fixture reports.
Run from any directory: python assets/render_demo.py (requires matplotlib).
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    return json.loads((ROOT / "examples" / name).read_text(encoding="utf-8"))


GOOD = load("safe-report.json")
BAD = load("broken-report.json")
BG = "#F2F5F4"
INK = "#152B35"
MUTED = "#5F727B"
LINE = "#D8E3E1"
TEAL = "#147D75"
RED = "#C64C45"
PALE = "#E2F1ED"
ROSE = "#F9E7E3"
WHITE = "#FFFFFF"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 12,
        "svg.fonttype": "none",
        "axes.unicode_minus": False,
    }
)
fig = plt.figure(figsize=(12, 7), facecolor=BG)


def tx(x, y, s, size=12, color=INK, weight="normal", ha="left", family="DejaVu Sans"):
    fig.text(
        x,
        y,
        str(s),
        fontsize=size,
        color=color,
        fontweight=weight,
        ha=ha,
        va="center",
        fontfamily=family,
    )


def box(x, y, w, h, bg=WHITE, edge=LINE):
    fig.add_artist(
        FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0.008,rounding_size=0.013",
            transform=fig.transFigure,
            fc=bg,
            ec=edge,
            lw=1,
            zorder=-1,
        )
    )


def layout(name, headline, subtitle, index):
    fig.add_artist(Rectangle((0, 0.986), 1, 0.014, transform=fig.transFigure, fc=TEAL, ec="none"))
    tx(0.051, 0.94, "AI RELIABILITY / " + name, 11, TEAL, "bold")
    tx(0.95, 0.94, index + "   •   V0.2.0", 10, MUTED, "bold", "right")
    tx(0.05, 0.862, headline, 29, INK, "bold")
    tx(0.05, 0.795, subtitle, 13, MUTED)
    box(0.05, 0.16, 0.58, 0.57)
    box(0.658, 0.16, 0.292, 0.57)
    tx(0.05, 0.085, "CONTROLLED FIXTURE  /  ACTUAL LOCAL RESULTS", 10, MUTED, "bold")
    tx(0.95, 0.085, "No model/API benchmark claims", 10, MUTED, ha="right")


def chart(x=0.09, y=0.245, w=0.50, h=0.40):
    ax = fig.add_axes([x, y, w, h], facecolor=WHITE)
    ax.spines[["right", "top", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(LINE)
    ax.tick_params(color=LINE, labelcolor=MUTED, labelsize=11, length=0)
    ax.grid(axis="y", color=LINE, lw=0.8)
    ax.set_axisbelow(True)
    return ax


def panel_title(s):
    tx(0.075, 0.682, s, 13, INK, "bold")


def right(title, big, desc, checks):
    tx(0.682, 0.682, title.upper(), 11, MUTED, "bold")
    tx(0.682, 0.608, big, 31, RED, "bold")
    tx(0.682, 0.54, desc, 12, INK, "bold")
    y = 0.445
    for status, label in checks:
        color = TEAL if status == "PASS" else RED if status == "FAIL" else MUTED
        tx(0.684, y, status, 10, color, "bold")
        tx(0.684, y - 0.044, label, 11, INK)
        y -= 0.102


def arrow(x1, y1, x2, y2, color=MUTED):
    fig.add_artist(
        FancyArrowPatch(
            (x1, y1),
            (x2, y2),
            transform=fig.transFigure,
            color=color,
            arrowstyle="-|>",
            mutation_scale=13,
            lw=1.3,
        )
    )


def finish():
    fig.savefig(ROOT / "assets" / "fixture-chart.svg", facecolor=BG)
    svg = ROOT / "assets" / "fixture-chart.svg"
    svg.write_text(
        "\n".join(line.rstrip() for line in svg.read_text(encoding="utf-8").splitlines()) + "\n",
        encoding="utf-8",
    )
    fig.savefig(ROOT / "assets" / "demo.png", dpi=180, facecolor=BG)
    plt.close(fig)


layout(
    "FreezeGateLog",
    "Renaming a holdout does not reset it.",
    "Audit when evidence was exposed relative to model revisions and freeze events.",
    "09",
)
panel_title("Declared evaluation event sequence")
events = load("broken.json")["events"]
names = [e["type"] for e in events]
xs = np.linspace(0.093, 0.555, len(events))
for i, (x, e) in enumerate(zip(xs, events)):
    bad = e["type"] == "change" and i > 0
    c = RED if bad else TEAL if e["type"] in ("freeze", "access") else MUTED
    fig.add_artist(Rectangle((x - 0.005, 0.51), 0.01, 0.035, transform=fig.transFigure, fc=c, ec=c))
    if i < len(xs) - 1:
        arrow(x + 0.007, 0.527, xs[i + 1] - 0.008, 0.527)
    tx(x, 0.57, str(i), 10, c, "bold", "center")
    tx(x, 0.475, names[i], 9, c, "bold", "center")
    tx(x, 0.431, e.get("revision", e.get("kind", "")), 9, MUTED, "normal", "center")
when = BAD["taint"]["test"][0]["event"]
box(0.078, 0.254, 0.52, 0.095, ROSE)
tx(0.095, 0.307, "TAINT BOUNDARY  /  EVENT " + str(when), 10, RED, "bold")
tx(0.095, 0.276, "Model changed after holdout evidence was seen", 12, INK)
right(
    "Blind claim",
    "FAIL",
    "Prior evidence exposure",
    [
        ("PASS", "Freeze → evaluate control"),
        ("FAIL", "Change after scoring"),
        ("INFO", "Aliases share immutable data ID"),
    ],
)

finish()
