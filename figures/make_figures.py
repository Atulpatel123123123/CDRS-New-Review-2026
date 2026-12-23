"""Data-driven figures (vector PDF) built from the corpus files.

  fig04_bibliometrics.pdf   (a) reviewed studies per year and branch, (b) venues, (c) scenario share by era
  fig17_evaluation.pdf      (a) dataset x metric co-occurrence heat map, (b) reported evaluation practices

The 600-dpi PNG files are written by tools/export_figures.py.
"""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import BoundaryNorm, ListedColormap

ROOT = Path(__file__).resolve().parent.parent
CORP = ROOT / "corpus"
OUT = Path(__file__).resolve().parent
csv.field_size_limit(10**9)
plt.rcParams.update({"font.size": 8, "font.family": "Arial", "axes.spines.top": False,
                     "axes.spines.right": False, "pdf.fonttype": 42, "axes.linewidth": 0.6,
                     **{k: "#262626" for k in ("text.color", "axes.labelcolor", "axes.edgecolor", "xtick.color", "ytick.color")}})
# All colours are taken from the palettes published at simplifiedsciencepublishing.com;
# the heat map uses steps, so that no blended shades appear.
BLUES = ListedColormap(["#FFFFFF", "#CDE1EC", "#8EC1DA", "#3594CC", "#2066A8"])

BRANCHES = [  # branch, label, colour (hues of Figs. 8 and 9)
    ("classical", "Classical transfer", "#B8B8B8"),
    ("deep", "Deep mechanisms", "#082A54"),
    ("scenario", "Scenario-driven", "#AE282C"),
    ("llm", "Pre-trained, language models", "#1F6F6F"),
    ("trust", "Trustworthy CDR", "#F0C571"),
]
SCEN = [("cold_start", "Cold start"), ("multi_domain", "Multi-domain or\nmulti-target"), ("sequential", "Sequential"),
        ("dual_target", "Dual-target"), ("non_overlap", "Non-overlapping"), ("ctr", "CTR prediction")]
ERAS = [("2007\u20132019", 2007, 2019, "#8CC5E3"), ("2020\u20132022", 2020, 2022, "#2066A8"), ("2023\u20132026", 2023, 2026, "#082A54")]
FS = 7.1            # smallest text, in points at the printed size


def fig04() -> None:
    rows = list(csv.DictReader(open(CORP / "review_studies.csv", encoding="utf-8")))
    years = list(range(2007, 2027))
    fig = plt.figure(figsize=(8.15, 2.45))
    gs = fig.add_gridspec(1, 3, width_ratios=[2.0, 0.95, 1.35], wspace=0.5)

    ax = fig.add_subplot(gs[0, 0])
    bottom = np.zeros(len(years))
    for key, label, col in BRANCHES:
        vals = np.array([sum(1 for r in rows if int(r["year"]) == y and r["branch"] == key) for y in years])
        ax.bar(years, vals, bottom=bottom, color=col, label=label, width=0.78, edgecolor="white", linewidth=0.5)
        bottom += vals
    assert bottom.sum() == len(rows)
    ax.set_xticks([2008, 2011, 2014, 2017, 2020, 2023, 2026])
    ax.set_ylim(0, 46)
    ax.set_xlabel("Publication year")
    ax.set_ylabel("Reviewed studies")
    h, l = ax.get_legend_handles_labels()
    ax.legend(h[::-1], l[::-1], fontsize=FS, frameon=False, loc="upper left", handlelength=1.0, handleheight=0.8,
              labelspacing=0.35, borderaxespad=0.1)                      # same order as in the bars
    ax.set_title(f"(a) Studies per year and branch (n = {len(rows):,})", loc="left", fontsize=8.5)

    ax = fig.add_subplot(gs[0, 1])
    ven = Counter(r["venue_short"] for r in rows)
    ven.pop("Other", None)
    top = ven.most_common(10)[::-1]
    ax.barh([k for k, _ in top], [v for _, v in top], color="#082A54", height=0.66)
    for i, (_, v) in enumerate(top):
        ax.text(v + 0.5, i, str(v), va="center", fontsize=FS)
    ax.set_xlabel("Reviewed studies")
    ax.set_xlim(0, top[-1][1] * 1.14)
    ax.tick_params(axis="y", labelsize=FS, length=0)
    ax.set_title("(b) Most frequent venues", loc="left", fontsize=8.5)

    ax = fig.add_subplot(gs[0, 2])
    w = 0.26
    for j, (era, lo, hi, col) in enumerate(ERAS):
        sub = [r for r in rows if lo <= int(r["year"]) <= hi and r["has_abstract"] == "1"]
        vals = [100 * sum(1 for r in sub if k in r["scenario"].split("|")) / max(1, len(sub)) for k, _ in SCEN]
        ax.barh(np.arange(len(SCEN)) + (j - 1) * w, vals, height=w, label=f"{era} (n = {len(sub)})", color=col,
                edgecolor="white", linewidth=0.5)
    ax.set_yticks(np.arange(len(SCEN)))
    ax.set_yticklabels([l for _, l in SCEN], fontsize=FS)
    ax.tick_params(axis="y", length=0)
    ax.invert_yaxis()
    ax.set_xlabel("% of studies with abstract")
    ax.set_xlim(0, 42)
    ax.legend(fontsize=FS, frameon=False, loc="lower right", handlelength=1.0, handleheight=0.8, borderaxespad=0.0, labelspacing=0.2)
    lo, hi = ax.get_ylim()                     # room for the legend below the bars of "Non-overlapping"
    ax.set_ylim(lo + 0.35 * (1 if lo > hi else -1), hi)
    ax.set_title("(c) Problem settings by period", loc="left", fontsize=8.5)

    fig.savefig(OUT / "fig04_bibliometrics.pdf", bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


def fig17() -> None:
    A = json.loads((CORP / "fulltext_audit.json").read_text(encoding="utf-8"))
    n = A["audited_fulltext"]
    ds = [d for d in A["datasets"] if A["datasets"][d] >= 4][:10]
    ms = [m for m in A["metrics"] if A["metrics"][m] >= 4][:9]
    short = {"HR/Hit@K": "HR", "Precision/MAP": "Precision"}
    M = np.array([[A["dataset_metric_cooccurrence"].get(f"{d}||{m}", 0) for m in ms] for d in ds])

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.5, 2.55), gridspec_kw={"width_ratios": [1.12, 1], "wspace": 0.8})
    top = M.max()
    steps = [0, 1, round(top * 0.15), round(top * 0.35), round(top * 0.6), top + 1]
    a1.pcolormesh(np.arange(len(ms) + 1) - 0.5, np.arange(len(ds) + 1) - 0.5, M, cmap=BLUES, norm=BoundaryNorm(steps, BLUES.N),
                  edgecolors="white", linewidth=0.5)
    a1.invert_yaxis()
    a1.set_xticks(range(len(ms)))
    a1.set_xticklabels([short.get(m, m) for m in ms], rotation=35, ha="right", rotation_mode="anchor", fontsize=FS)
    a1.tick_params(length=0)
    a1.set_yticks(range(len(ds)))
    a1.set_yticklabels([f"{d} ({A['datasets'][d]})" for d in ds], fontsize=FS)
    for i in range(len(ds)):
        for j in range(len(ms)):
            if M[i, j]:
                a1.text(j, i, str(M[i, j]), ha="center", va="center", fontsize=FS,
                        color="white" if M[i, j] >= steps[4] else "#262626")
    for s in a1.spines.values():
        s.set_visible(False)
    a1.set_title(f"(a) Papers per data-set family and metric (n = {n})", loc="left", fontsize=8.5)

    names = {"Single-domain model": "Single-domain model named", "Shared users only": "Shared users only kept"}
    transfer = {names.get(k, k): v for k, v in A["transfer"].items()}
    pr = sorted({**A["protocol"], **transfer}.items(), key=lambda kv: kv[1])
    a2.barh([k for k, _ in pr], [100 * v / n for _, v in pr], color=["#AE282C" if k in transfer else "#082A54" for k, _ in pr], height=0.7)
    a2.legend(handles=[plt.Rectangle((0, 0), 1, 1, color="#AE282C", label="specific to transfer"),
                       plt.Rectangle((0, 0), 1, 1, color="#082A54", label="general")],
              fontsize=FS, frameon=False, loc="lower right", handlelength=1.0, handleheight=0.8, borderaxespad=0.1)
    for i, (_, v) in enumerate(pr):
        a2.text(100 * v / n + 1, i, f"{100 * v / n:.0f}%", va="center", fontsize=FS)
    a2.set_xlim(0, 66)
    a2.set_xlabel("% of audited full texts")
    a2.tick_params(axis="y", labelsize=FS, length=0)
    a2.margins(y=0.01)
    a2.set_title("(b) Practices described in the text", loc="left", fontsize=8.5)
    fig.savefig(OUT / "fig17_evaluation.pdf", bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


if __name__ == "__main__":
    fig04()
    fig17()
    print("wrote fig04_bibliometrics.pdf, fig17_evaluation.pdf")
