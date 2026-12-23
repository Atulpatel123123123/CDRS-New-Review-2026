"""Fig. 9 -- evolution of cross-domain recommendation, drawn with matplotlib.

Writes figures/fig09_timeline.pdf (vector, used by the paper). Years come from the verified bibliography
(refs/resolved.json) and rows from the branch of each study (corpus/review_studies.csv), so a method
can never be placed in the wrong year or branch by hand.
"""
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, Rectangle  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
R = json.loads((ROOT / "refs" / "resolved.json").read_text(encoding="utf-8"))
with (ROOT / "corpus" / "review_studies.csv").open(encoding="utf-8", newline="") as f:
    BRANCH = {r["key"]: r["branch"] for r in csv.DictReader(f)}
plt.rcParams.update({"font.family": "Arial", "pdf.fonttype": 42, "mathtext.fontset": "custom",
                     "mathtext.rm": "Arial", "mathtext.it": "Arial:italic"})

ITEMS = {  # cite key: label
    "cmf": "CMF", "rmgm": "RMGM", "cst": "CST", "tagcdcf": "TagCDCF", "cdtf": "CDTF", "nooverlap_myth": "CBT re-examined",
    "mvdnn": "MV-DNN", "emcdr": "EMCDR", "conet": "CoNet", "dtcdr": "DTCDR", "pinet": r"$\pi$-Net", "ppgn": "PPGN",
    "darec": "DARec", "bitgcf": "BiTGCF", "minet": "MiNet", "star": "STAR", "fedct": "FedCT", "xmarket": "XMarket",
    "disencdr": "DisenCDR", "ptupcdr": "PTUPCDR", "cdrib": "CDRIB", "c2dsr": "C²DSR", "unisrec": "UniSRec",
    "ccdr": "CCDR", "pricdr": "PriCDR", "pepnet": "PEPNet", "unicdr": "UniCDR", "vqrec": "VQ-Rec",
    "recformer": "Recformer", "fedgcdr": "FedGCDR", "amid": "AMID", "mlora": "MLoRA", "llm4msr": "LLM4MSR",
    "ctl_kdd": "CCTL", "llm4cdsr": "LLM4CDSR", "llmcdsr": "LLMCDSR", "fair_nonoverlap": "VUG",
    "gencdr": "GenCDR", "weaverec": "WeaveRec", "fair_pathology": "CDFA",
}
LANES = [("classical", "Classical\ntransfer", "#707070"), ("deep", "Deep transfer\nmechanisms", "#082A54"),
         ("scenario", "Scenario-driven\narchitectures", "#AE282C"), ("llm", "Pre-trained and\nlanguage models", "#1F6F6F"),
         ("trust", "Trustworthy\nCDR", "#F1A226")]
# colours: palettes published at simplifiedsciencepublishing.com; names are set in the dark step
DARK = {"classical": "#595959", "deep": "#082A54", "scenario": "#AE282C", "llm": "#1F6F6F", "trust": "#9D2C00"}
FILL = {"classical": "#707070", "deep": "#082A54", "scenario": "#AE282C", "llm": "#1F6F6F", "trust": "#F0C571"}
INK, NOTE, LINE, LIMIT = "#262626", "#595959", "#B8B8B8", "#595959"
FS = 7.1                                    # points, printed at this size
LEFT, EARLY, LATE, BREAK = 2.15, 0.505, 1.25, 2018.5   # cm: name column, width of a year before / after 2018
DY, GAP = 0.36, 0.09                        # cm: row distance, gap between branches


def x(year):
    return LEFT + (min(year, BREAK) - 2007.5) * EARLY + max(0.0, year - BREAK) * LATE


XMAX = x(2026.5)
fig = plt.figure(figsize=(1, 1))
ax = fig.add_axes([0, 0, 1, 1])


def width(label):
    """Printed width of a label box in cm."""
    t = ax.text(0, 0, label, fontsize=FS)
    w = t.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi * 2.54
    t.remove()
    return w + 0.12


unknown = [k for k in ITEMS if k not in BRANCH]
if unknown:
    raise SystemExit(f"not among the reviewed studies: {unknown}")
placed, nrows = [], {}
for lane, _, _ in LANES:
    rows = []
    for key in sorted((k for k in ITEMS if BRANCH[k] == lane), key=lambda k: (int(R[k]["year"]), -width(ITEMS[k]))):
        year = int(R[key]["year"])
        w = width(ITEMS[key])
        cx = min(max(x(year), LEFT + w / 2 + 0.03), XMAX - w / 2 - 0.03)
        for i, right in enumerate(rows):
            over = right + 0.06 - (cx - w / 2)
            if over <= 0.12 and cx + over + w / 2 <= XMAX - 0.02:      # a shift of up to 1.2 mm saves a row
                cx += max(over, 0)
                break
        else:
            rows.append(0.0)
            i = len(rows) - 1
        rows[i] = cx + w / 2
        placed.append((lane, i, cx, ITEMS[key]))
    nrows[lane] = len(rows)

y, base = 0.0, {}                           # y runs downwards from the year axis
for lane, _, _ in LANES:
    h = max(nrows[lane], 2) * DY + GAP
    base[lane] = (y - h, h)
    y -= h
bottom, HEAD, FOOT = y, 1.53, 0.92
fig.set_size_inches((XMAX + 0.06) / 2.54, (HEAD - bottom + FOOT) / 2.54)
ax.set_xlim(-0.03, XMAX + 0.03)
ax.set_ylim(bottom - FOOT, HEAD)
ax.axis("off")

for n, (lane, name, col) in enumerate(LANES):
    y0, h = base[lane]
    ax.add_patch(Rectangle((0, y0), XMAX, h, facecolor="#EDEDED" if n % 2 == 0 else "white", edgecolor="none", zorder=0))
    ax.text(0.08, y0 + h / 2, name, ha="left", va="center", fontsize=FS, fontweight="bold", color=DARK[lane], linespacing=1.05)
for lane, i, cx, label in placed:
    y0, h = base[lane]
    yy = y0 + h - (h - (nrows[lane] - 1) * DY) / 2 - i * DY
    ax.text(cx, yy, label, ha="center", va="center", fontsize=FS, color=INK if lane == "trust" else "white", zorder=3,
            bbox=dict(boxstyle="round,pad=0.2,rounding_size=0.15", fc=FILL[lane], ec=FILL[lane], lw=0.7))

# years
ax.plot([LEFT, XMAX], [0, 0], color=NOTE, lw=0.7, zorder=2)
for yr in range(2008, 2027):
    ax.plot([x(yr), x(yr)], [0, 0.07], color=NOTE, lw=0.6, zorder=2)
    if yr > 2018 or yr % 2 == 0:
        ax.text(x(yr), 0.12, str(yr), ha="center", va="bottom", fontsize=FS, color=NOTE)
# phases; the last two overlap in 2022, as in the text
PHASES = [(2007.5, 2014.5, "Factorisation", "tied factors, codebooks, tags"),
          (2014.5, 2018.5, "Early deep", "mapping, cross\nconnections"),
          (2018.5, 2022.0, "Alignment, disentanglement", "graphs, adversarial and\ncontrastive objectives"),
          (2022.0, 2026.5, "Pre-training and language models", "item text, prompts, language models;\nindustry and trust")]
for a, b, name, sub in PHASES:
    ax.add_patch(Rectangle((x(a) + 0.03, 0.5), x(b) - x(a) - 0.06, HEAD - 0.53, facecolor="#082A54", edgecolor="none"))
    ax.text((x(a) + x(b)) / 2, HEAD - 0.1, name, ha="center", va="top", fontsize=FS, fontweight="bold", color="white")
    ax.text((x(a) + x(b)) / 2, HEAD - 0.46, sub, ha="center", va="top", fontsize=FS, color="white", linespacing=1.05)
for yr, text in [(2014.5, "linear,\nall-or-nothing"), (2018.5, "needs overlap,\nno control"), (2022.0, "tied to item\nidentifiers")]:
    ax.plot([x(yr), x(yr)], [bottom, 0.5], color=LINE, lw=0.7, ls=(0, (3, 2)), zorder=1)
    ax.add_patch(FancyArrowPatch((x(yr) - 0.75, bottom - 0.17), (x(yr) + 0.75, bottom - 0.17), arrowstyle="-|>",
                                 mutation_scale=6, lw=0.8, color=LIMIT))
    ax.text(x(yr), bottom - 0.27, text, ha="center", va="top", fontsize=FS, color=LIMIT, linespacing=1.05)
ax.text(0.08, bottom - 0.27, "limitation that led\nto the next phase", ha="left", va="top", fontsize=FS, color=NOTE, linespacing=1.05)
ax.text(XMAX - 0.05, bottom - 0.27, "still open: negative transfer,\nevaluation, trust", ha="right", va="top", fontsize=FS, color=LIMIT, linespacing=1.05)

fig.savefig(ROOT / "figures" / "fig09_timeline.pdf")
print("rows:", nrows, "items:", len(placed), "height (pt): %.0f" % (72 * fig.get_size_inches()[1]))
