"""Write the block diagrams of the review as draw.io files and export them.

    python figures/drawio/make_diagrams.py            -> figures/drawio/*.drawio
                                                         figures/figNN_*.pdf      (vector, used by the paper)
    The 600-dpi PNG files are written by tools/export_figures.py.

The .drawio files can be opened and edited in draw.io (desktop or app.diagrams.net). Counts in
Figs. 3 and 8 come from generated/numbers.tex, section numbers from main.aux.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dio  # noqa: E402
from dio import DARK, INK, NOTE, Diagram  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
NUM = {m.group(1): m.group(2).replace("{,}", ",").replace("\\%", "%")
       for m in re.finditer(r"\\newcommand\{\\(\w+)\}\{(.*)\}", (ROOT / "generated" / "numbers.tex").read_text(encoding="utf-8"))}
AUX = (ROOT / "main.aux").read_text(encoding="utf-8", errors="ignore") if (ROOT / "main.aux").exists() else ""


def gold_loss(fig):
    """Draw the loss boxes and their arrows in gold and the neutral boxes on white."""
    def wrapped():
        old = dict(dio.C)
        dio.C.update(obj=("#F1A226", "#F0C571"), neu=(old["neu"][0], "#FFFFFF"))
        try:
            return fig()
        finally:
            dio.C.update(old)
    return wrapped


def sec(label: str) -> str:
    m = re.search(r"\\newlabel\{" + re.escape(label) + r"\}\{\{([^}]*)\}", AUX)
    return "Section " + (m.group(1) if m else "?")


def b(s):
    return f"<b>{s}</b>"


def v(s, sup="", sub=""):
    """Bold vector or matrix symbol with optional super- and subscript."""
    return f"<b>{s}</b>" + (f"<sup>{sup}</sup>" if sup else "") + (f"<sub>{sub}</sub>" if sub else "")


def it(s, sup="", sub=""):
    return f"<i>{s}</i>" + (f"<sup>{sup}</sup>" if sup else "") + (f"<sub>{sub}</sub>" if sub else "")


# ====================================================================== Fig. 1
def fig01():
    d = Diagram("Fig. 1 motivation")
    S = d.frame(-2.25, -1.5, 2.25, 1.5, color="#082A54")
    T = d.frame(7.35, -1.5, 11.85, 1.5, color="#AE282C")
    d.title(0, 1.75, "Source domain (films): rich history", color=DARK["src"])
    d.title(9.6, 1.75, "Target domain (books): little or no history", color=DARK["tgt"])
    us = d.user(-1.5, 0)
    d.text(-1.5, -0.38, f"user {it('u')}", anchor="N")
    for y in (0.9, 0.3, -0.3, -0.9):
        d.edge(us, d.item(0.5, y, "src"), "src", arrow=False)
    d.text(0.8, 0, "many<br>interactions", anchor="W")
    ut = d.user(8.1, 0, dashed=True)
    d.text(8.1, -0.38, f"same user {it('u')}", anchor="N")
    for y in (0.9, 0.3, -0.3, -0.9):
        t = d.item(10.1, y, "tgt")
        d.edge(ut, t, "tgt", arrow=False, dashed=True)
        d.text(8.1 + 0.55 * 2.0, 0.55 * y, "?", color="#262626", bg=True)
    d.text(10.4, 0, "which items<br>to rank first?", anchor="W")
    B = d.box(4.8, 0.35, f"{b('Bridge')}<br>shared users or items,<br>content, learned alignment", "shr", w=3.0, h=1.5)
    d.line((2.25, 0.35), d.anchor(B, "W"), "garr")
    d.line(d.anchor(B, "E"), (7.35, 0.35), "garr")
    N = d.box(4.8, -1.2, "risk: negative transfer,<br>Δ<sub><i>T</i></sub> &lt; 0", "obj", w=3.0)
    d.edge(N, B, "darr")
    return d


# ====================================================================== Fig. 2
def fig02():
    d = Diagram("Fig. 2 roadmap")
    W, H, P = 3.7, 0.8, 1.17

    def s(x, r, lab, txt, kind, rq=""):
        return d.box(x, -r * P, f"{sec(lab)[8:]}. {txt[0]}<br>{txt[1]}{(' ' + b(rq)) if rq else ''}", kind, w=W, h=H, dashed=False)

    X4, X3 = (-6.0, -2.0, 2.0, 6.0), (-4.0, 0, 4.0)
    G = []
    for r, (x, lab) in enumerate(((X4, "foundation"), (X4, "methods"), (X3, "evidence"), (X3, "synthesis"))):
        G.append(d.frame(x[0] - W / 2 - 0.12, -r * P - H / 2 - 0.12, x[-1] + W / 2 + 0.12, -r * P + H / 2 + 0.12))
        d.text(x[0] - W / 2 - 0.2, -r * P, lab, anchor="E", vertical=False)
    a = [s(X4[0], 0, "sec:intro", ("Introduction", "gap and contributions"), "neu"),
         s(X4[1], 0, "sec:method", ("Review methodology", ""), "neu", "RQ1"),
         s(X4[2], 0, "sec:background", ("Background", "overlap, tasks"), "shr", "RQ2"),
         s(X4[3], 0, "sec:framework", ("Framework", "anatomy, taxonomy"), "shr", "RQ1, RQ2")]
    s(X4[0], 1, "sec:classical", ("Classical transfer", ""), "src", "RQ2, RQ3")
    s(X4[1], 1, "sec:deep", ("Deep mechanisms", "M1–M7"), "src", "RQ2, RQ3")
    s(X4[2], 1, "sec:scenarios", ("Scenario-driven", ""), "src", "RQ2, RQ3")
    s(X4[3], 1, "sec:llm", ("Language models", "R1–R4"), "src", "RQ4")
    s(X3[0], 2, "sec:trust", ("Trustworthy CDR", ""), "tgt", "RQ6")
    s(X3[1], 2, "sec:eval", ("Evaluation audit", ""), "tgt", "RQ5")
    s(X3[2], 2, "sec:apps", ("Applications", ""), "tgt", "RQ5")
    c = [s(X3[0], 3, "sec:challenges", ("Open challenges", ""), "obj", "RQ6"),
         s(X3[1], 3, "sec:discussion", ("Discussion", "answers, guide, validity"), "obj"),
         s(X3[2], 3, "sec:conclusion", ("Conclusion", ""), "obj")]
    for row in (a, c):
        for u, w in zip(row, row[1:]):
            d.edge(u, w)
    for u, w in zip(G, G[1:]):
        d.edge(u, w, exit="S", entry="N")
    return d


# ====================================================================== Fig. 3
def fig03():
    d = Diagram("Fig. 3 PRISMA 2020 flow diagram")
    n = NUM
    XE = 8.6

    def pb(y, txt, fill="#FFFFFF", fc=None):          # records kept: navy border
        return d.box(0, y, txt, w=7.4, align="left", fill=fill, stroke="#082A54", fc=fc)

    def pe(y, txt, stroke="#AE282C"):                 # records removed: red border
        return d.box(XE, y, txt, w=8.0, align="left", fill="#FFFFFF", stroke=stroke)

    idb = pb(0, f"{b('Records identified from databases')} (<i>n</i> = {n['nIdentified']})<br>OpenAlex (<i>n</i> = {n['nOpenAlex']}), "
                f"Semantic Scholar (<i>n</i> = {n['nSemanticScholar']}),<br>arXiv (<i>n</i> = {n['nArxiv']}), Crossref (<i>n</i> = {n['nCrossref']})")
    dup = pe(0, f"{b('Records removed before screening')}<br>Duplicate records (<i>n</i> = {n['nDuplicates']})")
    scr = pb(-1.52, f"{b('Records screened')} (title and abstract)<br>(<i>n</i> = {n['nScreened']})")
    sex = pe(-1.52, f"{b('Records excluded')} (<i>n</i> = {n['nScreenExcluded']})<br>Not in English (<i>n</i> = {n['nExclLanguage']}); "
                    f"not a research paper (<i>n</i> = {n['nExclNonPaper']})<br>Not about cross-domain recommendation (<i>n</i> = {n['nExclOffTopic']})"
                    f"<br>Secondary studies, set aside (<i>n</i> = {n['nSecondary']})")
    eli = pb(-2.95, f"{b('Records assessed for eligibility')}<br>(<i>n</i> = {n['nAssessed']})")
    eex = pe(-2.95, f"{b('Records excluded')} (<i>n</i> = {n['nEligExcluded']})<br>Preprint with fewer than 10 citations (<i>n</i> = {n['nExclPreprint']})"
                   f"<br>2023 or earlier with fewer than 5 citations (<i>n</i> = {n['nExclLowCite']})")
    inc = pb(-4.08, f"{b('Eligible records')}<br>(<i>n</i> = {n['nEligible']})")
    nse = pe(-4.08, f"{b('Not selected for the review')} (<i>n</i> = {n['nNotReviewed']})<br>Without a DOI (<i>n</i> = {n['nNoDoi']}); "
                    f"criteria of {sec('sec:method-select')} (<i>n</i> = {n['nNotSelected']})")
    tot = pb(-5.5, f"{b('Studies included in the review')} (<i>n</i> = {n['nReviewed']})<br>from databases (<i>n</i> = {n['nReviewedDB']}), "
                   f"from citation searching (<i>n</i> = {n['nSnowball']})<br>Full-text audit of the open-access subset (<i>n</i> = {n['nAudited']})", "#082A54", "#FFFFFF")
    snow = pe(-5.5, f"{b('Studies from citation searching')}<br>(<i>n</i> = {n['nSnowball']})", "#1F6F6F")
    for a, c in ((idb, dup), (idb, scr), (scr, sex), (scr, eli), (eli, eex), (eli, inc), (inc, nse), (inc, tot), (snow, tot)):
        d.edge(a, c)
    for y, h, lab in ((0.17, 1.74, "Identification"), (-2.64, 3.7, "Screening"), (-5.5, 1.48, "Included")):
        d.box(-4.25, y, lab, fill="#082A54", stroke="#082A54", fc="#FFFFFF", w=0.55, h=h, fs=9.9, bold=True, extra="horizontal=0;", fixed=True)
    return d


# ====================================================================== Fig. 5
def fig05():
    d = Diagram("Fig. 5 overlap scenarios")

    def panel(ox, title, note):
        d.title(ox + 1.5, -1.6, title)
        d.text(ox + 1.5, 1.4, note)

    # (a) full user overlap
    o = 0
    u = [d.user(o + 1.5, y, "shr") for y in (0.9, 0.3, -0.3, -0.9)]
    s = [d.item(o + 0.3, y, "src") for y in (0.7, 0, -0.7)]
    t = [d.item(o + 2.7, y, "tgt") for y in (0.7, 0, -0.7)]
    for i, j in ((0, 0), (0, 1), (1, 0), (2, 1), (2, 2), (3, 2)):
        d.edge(u[i], s[j], "src", arrow=False)
    for i, j in ((0, 0), (1, 0), (1, 1), (2, 2), (3, 1), (3, 2)):
        d.edge(u[i], t[j], "tgt", arrow=False)
    panel(o, "(a) Full user overlap", "all users shared")
    # (b) partial user overlap
    o = 3.9
    u = [d.user(o + 1.5, 0.9, "src"), d.user(o + 1.5, 0.3, "shr"), d.user(o + 1.5, -0.3, "shr"), d.user(o + 1.5, -0.9, "tgt")]
    s = [d.item(o + 0.3, y, "src") for y in (0.7, 0, -0.7)]
    t = [d.item(o + 2.7, y, "tgt") for y in (0.7, 0, -0.7)]
    for i, j in ((0, 0), (0, 1), (1, 0), (1, 2), (2, 1)):
        d.edge(u[i], s[j], "src", arrow=False)
    for i, j in ((1, 0), (2, 1), (2, 2), (3, 1), (3, 2)):
        d.edge(u[i], t[j], "tgt", arrow=False)
    panel(o, "(b) Partial user overlap", "some users shared")
    # (c) item overlap
    o = 7.8
    vv = [d.item(o + 1.5, y, "shr", sw=1.1) for y in (0.7, 0, -0.7)]
    a = [d.user(o + 0.3, y, "src") for y in (0.9, 0.3, -0.3, -0.9)]
    c = [d.user(o + 2.7, y, "tgt") for y in (0.9, 0.3, -0.3, -0.9)]
    for i, j in ((0, 0), (1, 0), (1, 1), (2, 2), (3, 1), (3, 2)):
        d.edge(a[i], vv[j], "src", arrow=False)
    for i, j in ((0, 0), (0, 1), (1, 1), (2, 1), (2, 2), (3, 2)):
        d.edge(c[i], vv[j], "tgt", arrow=False)
    panel(o, "(c) Item overlap", "items shared, users disjoint")
    # (d) no overlap
    o = 11.7
    a, s, c, t = [], [], [], []
    for y in (0.7, 0, -0.7):
        a.append(d.user(o + 0.2, y, "src")); s.append(d.item(o + 1.0, y, "src"))
        c.append(d.user(o + 2.2, y, "tgt")); t.append(d.item(o + 3.0, y, "tgt"))
    for i, j in ((0, 0), (0, 1), (1, 1), (2, 1), (2, 2)):
        d.edge(a[i], s[j], "src", arrow=False)
    for i, j in ((0, 0), (1, 0), (1, 2), (2, 1), (2, 2)):
        d.edge(c[i], t[j], "tgt", arrow=False)
    d.line((o + 0.6, -0.95), (o + 2.6, -0.95), "garr", both=True, dashed=True, curved=True, pts=[(o + 1.6, -1.4)])
    d.title(o + 1.6, -1.6, "(d) No overlap")
    d.text(o + 1.6, 1.4, "only content or distributions", color=DARK["shr"])
    return d


# ====================================================================== Fig. 6
def fig06():
    d = Diagram("Fig. 6 task settings")
    D = lambda s: f"<i>D</i><sup>{s}</sup>"  # noqa: E731

    def dom(x, y, s, kind, w=0.9, h=0.6):
        return d.box(x, y, D(s), kind, w=w, h=h)

    # (a)
    s, t = dom(0, 0, "S", "src"), dom(2.2, 0, "T", "tgt")
    d.edge(s, t, "garr")
    d.text(1.1, 0.55, f"improve {it('T')} only")
    d.title(1.1, -0.9, "(a) Single-target")
    # (b)
    a, c = dom(4.6, 0, "A", "tgt"), dom(6.8, 0, "B", "tgt")
    d.edge(a, c, "garr", exit=(1, 0.3), entry=(0, 0.3))
    d.edge(c, a, "garr", exit=(0, 0.7), entry=(1, 0.7))
    d.text(5.7, 0.55, "improve both")
    d.title(5.7, -0.9, "(b) Dual-target")
    # (c)
    a, c, e = dom(9.2, -0.25, "1", "tgt"), dom(11.4, -0.25, "2", "tgt"), dom(10.3, 0.75, "3", "tgt")
    for p, q in ((a, c), (a, e), (c, e)):
        d.edge(p, q, "garr", both=True)
    d.title(10.3, -0.9, "(c) Multi-target")
    # (d)
    m = d.box(1.1, -2.58, "one shared model", "shr", w=2.6)
    for x, k in ((0.1, 1), (1.1, 2), (2.1, 3)):
        h = d.box(x, -1.63, f"<i>h</i><sup>{k}</sup>", "tgt", w=0.7, h=0.5)
        d.line((x, d.anchor(m, "N")[1]), d.anchor(h, "S"))
    d.text(1.1, -3.08, "pooled traffic of all scenarios")
    d.title(1.1, -3.52, "(d) Multi-domain / multi-scenario")
    # (e)
    s = d.box(4.6, -2.23, "", "src", w=1.25, h=1.2, fill="#FFFFFF")
    t = d.box(6.8, -2.23, "", "tgt", w=1.25, h=1.2, fill="#FFFFFF")
    u = d.user(4.3, -2.23)
    for y in (-1.93, -2.53):
        d.edge(u, d.item(4.9, y, "src"), "src", arrow=False)
    d.user(6.5, -2.23, dashed=True)
    d.item(7.1, -1.93, "tgt"); d.item(7.1, -2.53, "tgt")
    d.text(6.8, -2.23, "?", color="#262626")
    d.edge(s, t, "garr")
    d.text(5.7, -3.08, f"no target history for {it('u')}")
    d.title(5.7, -3.52, "(e) Cold-start user")
    # (f)
    for x, k in ((8.7, "src"), (9.2, "tgt"), (9.7, "src"), (10.2, "src"), (10.7, "tgt"), (11.2, "src")):
        d.item(x, -2.08, k)
    d.line((8.4, -2.43), (12.1, -2.43))
    d.text(12.15, -2.43, "time", anchor="W")
    d.box(11.8, -2.08, "?", "neu", w=0.34, h=0.34, dashed=True, fill="#FFFFFF", rounded=False, fixed=True)
    d.text(10.3, -2.95, "mixed sequence of both domains;<br>predict the next item")
    d.title(10.3, -3.52, "(f) Cross-domain sequential")
    return d


# ====================================================================== Fig. 7
def fig07():
    d = Diagram("Fig. 7 anatomy")
    W = 3.3
    ds = d.box(-3.6, 0, f"Source data {v('R', 'S')}, {v('X', 'S')}", "src", w=W)
    dt = d.box(3.6, 0, f"Target data {v('R', 'T')}, {v('X', 'T')}", "tgt", w=W)
    fs = d.box(-3.6, 1.1, f"(1) Domain encoder {it('f', 'S', 'θ')}", "src", w=W, h=0.72)
    ft = d.box(3.6, 1.1, f"(1) Domain encoder {it('f', 'T', 'θ')}", "tgt", w=W, h=0.72)
    g = d.box(0, 1.1, f"(2) Bridge {it('g', '', 'φ')}", "shr", w=3.0, h=0.72)
    lb = d.box(0, -0.08, "(3) Transfer objective<br><i>L</i><sub>bridge</sub>", "obj", w=2.6)
    us = d.box(-3.6, 2.13, "(4) Fusion and gating", "neu", w=W, h=0.72)
    ut = d.box(3.6, 2.13, "(4) Fusion and gating", "neu", w=W, h=0.72)
    hs = d.box(-3.6, 3.16, f"(5) Head {it('h', 'S')} → {it('r̂', 'S', 'uv')}", "src", w=W, h=0.72)
    ht = d.box(3.6, 3.16, f"(5) Head {it('h', 'T')} → {it('r̂', 'T', 'uv')}", "tgt", w=W, h=0.72)
    ls = d.box(-3.6, 4.02, "<i>L</i><sup>S</sup><sub>rec</sub>", "obj", w=1.6)
    lt = d.box(3.6, 4.02, "<i>L</i><sup>T</sup><sub>rec</sub>", "obj", w=1.6)
    for a, c, k in ((ds, fs, "sarr"), (dt, ft, "tarr"), (fs, us, "sarr"), (ft, ut, "tarr"), (us, hs, "sarr"),
                    (ut, ht, "tarr"), (hs, ls, "darr"), (ht, lt, "darr"), (lb, g, "darr")):
        d.edge(a, c, k)
    d.edge(fs, g, "garr", both=True)
    d.edge(g, ft, "garr", both=True)
    d.edge(g, us, "garr", exit="N", entry="E", pts=[(0, 2.13)])
    d.edge(g, ut, "garr", exit="N", entry="W", pts=[(0, 2.13)])
    for y, q, rest in ((1.1, "What?", "factors, embeddings,<br>structure, instances, semantics"),
                       (0, "How?", "mechanism of<br>the bridge and its loss"),
                       (2.13, "Where?", "input, embedding,<br>hidden layers, output, weights"),
                       (3.16, "When?", "schedule and<br>selectivity of the transfer")):
        d.text(5.5, y, f"{b(q)} {rest}", anchor="W", align="left")
    d.text(0, 2.68, "transferred signal,<br>filtered by the gate")
    return d


# ====================================================================== Fig. 8
def fig08():
    d = Diagram("Fig. 8 taxonomy")
    n = NUM
    BW, LW, RP, GAP = 3.45, 6.12, 0.47, 0.14       # branch width, leaf width, row pitch, group gap
    c = lambda k: f"({n['nFam' + k]})"  # noqa: E731
    groups = [
        ("neu", f"{b('Classical transfer')} {c('Classical')}<br>{sec('sec:classical')}: mechanism-driven",
         [f"Early work and empirical studies {c('Early')}", f"Shared latent factors {c('Latent')}", f"Cluster-level (codebook) transfer {c('Cluster')}",
          f"Side information as a bridge {c('Side')}", f"Selective and active transfer {c('Selective')}"]),
        ("src", f"{b('Deep transfer')}<br>{b('mechanisms')} {c('Deep')}<br>{sec('sec:deep')}: mechanism-driven",
         [f"M1 Embedding mapping and bridge functions {c('Mapping')}", f"M2 Shared and cross-connected networks {c('SharedDeep')}",
          f"M3 Graph-based transfer {c('Graph')}", f"M4 Adversarial and distribution alignment {c('Adversarial')}",
          f"M5 Disentanglement and contrastive learning {c('Disentangled')}", f"M6 Generative transfer {c('Generative')}",
          f"M7 Causal inference and transfer control {c('Causal')}"]),
        ("tgt", f"{b('Scenario-driven')}<br>{b('architectures')} {c('Scenario')}<br>{sec('sec:scenarios')}: specific settings",
         [f"Cross-domain sequential recommendation {c('Sequential')}", f"Multi-domain and multi-scenario ranking {c('Multi')}",
          f"Cross-market recommendation {c('Market')}"]),
        ("shr", f"{b('Pre-trained and language')}<br>{b('models')} {c('Llm')}<br>{sec('sec:llm')}: knowledge source",
         [f"R1 Transferable item representations {c('Rone')}", f"R2 Pre-train, prompt and adapt {c('Rtwo')}",
          f"R3 Encoder or knowledge source {c('Rthree')}", f"R4 Recommender, generator or agent {c('Rfour')}"]),
        ("obj", f"{b('Trustworthy CDR')} {c('Trust')}<br>{sec('sec:trust')}: new constraints",
         [f"Restricted sharing and differential privacy {c('Dp')}", f"Federated recommendation {c('Federated')}",
          f"Security and fairness {c('Security')}"]),
    ]
    y, mids = 0.0, []
    XB = 0.75 + BW / 2                              # branch centre
    XL = 0.75 + BW + 0.45                           # left edge of the leaf frame
    root_x = 0.0
    for kind, label, items in groups:
        gold = {"fill": "#F0C571", "stroke": "#F0C571"} if kind == "obj" else {}      # branch colour of Fig. 4
        rows = (len(items) + 1) // 2
        h = max(rows * RP + 0.12, 1.16 if label.count("<br>") == 2 else 0.95)
        cy = y - h / 2
        fr = d.frame(XL, cy - h / 2, XL + 2 * LW + 0.3, cy + h / 2)
        br = d.box(XB, cy, label, kind, w=BW, h=h, dashed=False, fixed=True, **gold)
        d.edge(br, fr, "neu", arrow=False, exit="E", entry="W")
        for i, txt in enumerate(items):
            r, c = i % rows, i // rows
            d.box(XL + 0.1 + LW / 2 + c * (LW + 0.1), cy + (rows - 1) * RP / 2 - r * RP, txt, kind, w=LW, h=0.4,
                  fs=9.9, align="left", dashed=False, fixed=True, **gold)
        mids.append((br, cy))
        y -= h + GAP
    total = -y - GAP
    root = d.box(root_x, -total / 2, "Cross-domain recommendation", "neu", w=0.7, h=total, bold=True, fill="#D4D4D4",
                 extra="horizontal=0;", fixed=True)
    for br, cy in mids:
        d.edge(root, br, "neu", arrow=False, exit=(1, -cy / total), entry="W")
    return d


# ====================================================================== Fig. 10
def fig10():
    d = Diagram("Fig. 10 classical transfer styles")

    def mat(x, y, t, kind, w=0.9, h=0.9, fs=10):
        return d.box(x, y, t, kind, w=w, h=h, fs=fs, rounded=False, dashed=False)

    # (a)
    mat(0, 1.0, v("R", "S"), "src"); mat(0, -1.0, v("R", "T"), "tgt")
    mat(1.7, 0, v("P"), "shr", w=0.35, h=2.9)
    mat(2.9, 1.0, v("Q", "S⊤"), "src", w=0.95, h=0.45, fs=9.9); mat(2.9, -1.0, v("Q", "T⊤"), "tgt", w=0.95, h=0.45, fs=9.9)
    for y in (1.0, -1.0):
        d.text(0.85, y, "≈", fs=11, color=INK); d.text(2.2, y, "×", fs=11, color=INK)
    d.text(1.7, -1.75, "user factors tied", color=DARK["shr"])
    d.title(1.5, -2.35, "(a) Shared latent factors")
    # (b)
    o = 5.0
    rs = mat(o, 1.0, v("R", "S"), "src"); rt = mat(o, -1.0, v("R", "T"), "tgt")
    bb = mat(o + 2.6, 0, v("B"), "shr", w=0.6, h=0.6)
    mat(o + 3.5, -1.0, v("U", "T"), "tgt", w=0.55, h=0.9, fs=9.9); mat(o + 4.6, -1.0, v("V", "T⊤"), "tgt", w=0.95, h=0.45, fs=9.9)
    d.edge(rs, bb, "sarr", exit="E", entry="N", pts=[(o + 2.6, 1.0)])
    d.text(o + 1.95, 1.1, "co-cluster, compress", anchor="S")
    d.edge(bb, rt, "garr", exit="S", entry="E", pts=[(o + 2.6, -1.0)])
    d.text(o + 1.5, -1.18, "expand", anchor="N")
    d.text(o + 3.05, 0.15, "codebook: cluster-level<br>rating patterns", anchor="W", color=DARK["shr"])
    d.text(o + 4.0, -1.75, f"{v('R', 'T')} ≈ {v('U', 'T')}{v('B')}{v('V', 'T⊤')}")
    d.title(o + 2.4, -2.35, "(b) Cluster-level transfer (no overlap)")
    # (c)
    o = 11.6
    s = [d.item(o, y, "src") for y in (0.9, 0.2, -0.5)]
    t = [d.item(o + 3.0, y, "tgt") for y in (0.9, 0.2, -0.5)]
    g = [d.box(o + 1.5, y, lab, "shr", h=0.4, fs=9.9) for y, lab in ((1.1, "funny"), (0.2, "dark"), (-0.7, "classic"))]
    for i, j in ((0, 0), (1, 1), (1, 0), (2, 2)):
        d.edge(s[i], g[j], "src", arrow=False)
    for i, j in ((0, 0), (0, 1), (1, 1), (2, 2)):
        d.edge(t[i], g[j], "tgt", arrow=False)
    d.text(o, 1.45, "source items", color=DARK["src"]); d.text(o + 3.0, 1.45, "target items", color=DARK["tgt"])
    d.text(o + 1.5, -1.3, "shared tags induce<br>cross-domain similarity", color=DARK["shr"])
    d.title(o + 1.5, -2.35, "(c) Side-information bridge")
    return d


# ====================================================================== Fig. 11
@gold_loss
def fig11():
    d = Diagram("Fig. 11 embedding mapping")
    fs = d.box(0, 0, "Source encoder<br>(pre-trained)", "src", w=2.1)
    ft = d.box(5.2, 0, "Target encoder<br>(pre-trained)", "tgt", w=2.1)
    es = d.box(0, 1.3, v("e", "S", "u"), "src", w=1.0)
    et = d.box(5.2, 1.3, v("e", "T", "u"), "tgt", w=1.0)
    g = d.box(2.6, 1.3, f"bridge {it('g', '', 'φ')}", "shr", w=1.7, h=0.7)
    l = d.box(2.6, 2.55, f"‖{it('g', '', 'φ')}({v('e', 'S', 'u')}) − {v('e', 'T', 'u')}‖<sup>2</sup><br>on overlapping users {it('U', 'o')}", "obj", w=3.3, h=1.0)
    d.edge(fs, es, "sarr"); d.edge(ft, et, "tarr"); d.edge(es, g, "garr"); d.edge(g, et, "garr"); d.edge(l, g, "darr")
    d.text(4.0, 1.5, v("ê", "T", "u"), anchor="S")
    d.text(2.6, 0.2, f"cold-start user:<br>use {it('g', '', 'φ')}({v('e', 'S', 'u')})<br>as target embedding")
    d.title(2.6, -0.85, "(a) Common bridge, mapping loss")
    o = 8.4
    h = d.box(o, 0, f"source history {it('S', 'S', 'u')}<br>(item embeddings)", "src", w=2.3)
    m = d.box(o, 1.3, "meta network", "neu", w=2.3)
    g = d.box(o + 3.0, 1.3, f"bridge {it('g', '', 'φ<sub>u</sub>')}", "shr", w=1.9, h=0.7)
    es = d.box(o + 3.0, 0, v("e", "S", "u"), "src", w=1.0)
    eh = d.box(o + 5.4, 1.3, v("ê", "T", "u"), "tgt", w=1.0)
    ev = d.box(o + 5.4, 0, v("e", "T", "v"), "tgt", w=1.0)
    l = d.box(o + 5.4, 2.55, f"<i>L</i><sup>T</sup><sub>rec</sub>({it('r̂', '', 'uv')}, {it('r', '', 'uv')})<br>task-oriented", "obj", w=2.6, h=1.0)
    d.edge(h, m, "sarr"); d.edge(m, g, "garr"); d.edge(es, g, "sarr"); d.edge(g, eh, "garr"); d.edge(eh, l, "darr")
    d.text(o + 1.75, 1.48, f"φ<sub><i>u</i></sub>", anchor="S")
    lx = d.anchor(l, "E")[0] + 0.35
    d.edge(ev, l, "darr", exit="E", entry="E", pts=[(lx, 0), (lx, 2.55)])
    d.title(o + 2.7, -0.85, "(b) Personalised bridge, task loss")
    return d


# ====================================================================== Fig. 12
def fig12():
    d = Diagram("Fig. 12 joint architectures")
    emb = d.box(1.6, 0, "shared user embedding &nbsp; · &nbsp; item embeddings", "shr", w=4.6)
    A = [d.box(0, 0.94 * l, v("a", "S", str(l)), "src", w=1.7) for l in (1, 2, 3)]
    B = [d.box(3.2, 0.94 * l, v("a", "T", str(l)), "tgt", w=1.7) for l in (1, 2, 3)]
    d.line((0, d.anchor(emb, "N")[1]), d.anchor(A[0], "S"), "sarr")
    d.line((3.2, d.anchor(emb, "N")[1]), d.anchor(B[0], "S"), "tarr")
    for l in range(2):
        d.edge(A[l], A[l + 1], "sarr"); d.edge(B[l], B[l + 1], "tarr")
        d.text(-0.12, 0.94 * (l + 1.5), v("W", "S", str(l + 1)), anchor="E")
        d.text(3.32, 0.94 * (l + 1.5), v("W", "T", str(l + 1)), anchor="W")
        d.edge(A[l], B[l + 1], "garr", exit="NE", entry="SW")
        d.edge(B[l], A[l + 1], "garr", exit="NW", entry="SE")
        d.text(1.6, 0.94 * (l + 1.5), v("H", "", str(l + 1)), color=DARK["shr"], bg=True)
    hs = d.box(0, 3.76, it("r̂", "S", "uv"), "src", w=1.7); ht = d.box(3.2, 3.76, it("r̂", "T", "uv"), "tgt", w=1.7)
    d.edge(A[2], hs, "sarr"); d.edge(B[2], ht, "tarr")
    d.title(1.6, -0.8, "(a) Cross-connected towers")
    o = 7.4
    s = [d.item(o, y, "src") for y in (3.1, 2.2, 1.3, 0.4)]
    t = [d.item(o + 5.0, y, "tgt") for y in (3.1, 2.2, 1.3, 0.4)]
    u = [d.user(o + 1.5, 3.25, "src"), d.user(o + 2.5, 2.47, "shr"), d.user(o + 2.5, 1.3, "shr"), d.user(o + 3.5, 0.4, "tgt")]
    for i, j in ((0, 0), (0, 1), (1, 1), (1, 2), (2, 2), (2, 3)):
        d.edge(u[i], s[j], "src", arrow=False)
    for i, j in ((1, 0), (1, 1), (2, 1), (2, 2), (3, 2), (3, 3)):
        d.edge(u[i], t[j], "tgt", arrow=False)
    d.edge(s[1], u[1], "garr", sw=1.8, curved=True, pts=[(o + 1.3, 2.6)])
    d.edge(u[1], t[1], "garr", sw=1.8, curved=True, pts=[(o + 3.8, 2.6)])
    d.text(o, 3.65, "source items", color=DARK["src"]); d.text(o + 5.0, 3.65, "target items", color=DARK["tgt"])
    d.text(o + 2.5, 2.98, "overlapping users", color=DARK["shr"])
    d.text(o + 2.5, -0.15, f"after {it('L')} propagation layers a target item<br>receives signals from source items {it('L')} hops away")
    d.title(o + 2.5, -0.8, "(b) Graph-based transfer")
    return d


# ====================================================================== Fig. 13
@gold_loss
def fig13():
    d = Diagram("Fig. 13 alignment")
    fs = d.box(0, 0, it("f", "S", "θ"), "src", w=1.5); ft = d.box(2.4, 0, it("f", "T", "θ"), "tgt", w=1.5)
    zs = d.box(0, 1.2, v("z", "S"), "src", w=1.0); zt = d.box(2.4, 1.2, v("z", "T"), "tgt", w=1.0)
    D = d.box(1.2, 2.5, f"discriminator {it('D')}:<br>source or target?", "obj", w=2.6)
    d.edge(fs, zs, "sarr"); d.edge(ft, zt, "tarr"); d.edge(zs, D, "darr"); d.edge(zt, D, "darr")
    d.text(1.2, 1.2, "gradient<br>reversal")
    d.text(1.2, -0.75, f"encoders try to fool {it('D')}:<br>distributions become indistinguishable")
    d.title(1.2, -1.5, "(a) Adversarial alignment")
    o = 5.0
    zs = d.box(o - 0.3, 1.2, v("z", "S", "u"), "src", w=1.3)
    zh = d.box(o + 1.6, 1.2, v("z", "sh", "u"), "shr", w=1.3)
    zt = d.box(o + 3.5, 1.2, v("z", "T", "u"), "tgt", w=1.3)
    enc = d.box(o + 1.6, 0, f"encoders of user {it('u')} in both domains", "neu", w=5.1)
    hs = d.box(o + 0.3, 2.5, f"head {it('h', 'S')}", "src", w=1.5); ht = d.box(o + 2.9, 2.5, f"head {it('h', 'T')}", "tgt", w=1.5)
    top = d.anchor(enc, "N")[1]
    d.line((o - 0.3, top), d.anchor(zs, "S")); d.edge(enc, zh); d.line((o + 3.5, top), d.anchor(zt, "S"))
    d.edge(zs, hs, "sarr"); d.edge(zt, ht, "tarr"); d.edge(zh, hs, "garr"); d.edge(zh, ht, "garr")
    d.edge(zs, zh, "darr", both=True); d.edge(zh, zt, "darr", both=True)
    d.text(o + 0.65, 1.32, "⊥", fs=10, color=DARK["obj"], anchor="S"); d.text(o + 2.55, 1.32, "⊥", fs=10, color=DARK["obj"], anchor="S")
    d.text(o + 1.6, -0.75, "only the shared part crosses domains;<br>regularisers keep the parts apart")
    d.title(o + 1.6, -1.5, "(b) Disentanglement")
    o = 11.0
    a = d.box(o, 1.8, v("z", "S", "u"), "src", w=1.0); bq = d.box(o + 2.6, 1.8, v("z", "T", "u"), "tgt", w=1.0)
    c = d.box(o + 2.6, 0.6, v("z", "T", "u′"), "tgt", w=1.0); e = d.box(o + 2.6, -0.2, v("z", "T", "u″"), "tgt", w=1.0)
    d.edge(a, bq, "garr", both=True, sw=1.8)
    d.text(o + 1.3, 1.98, "pull together", anchor="S", color=DARK["shr"])
    d.edge(a, c, "darr", both=True, entry="W"); d.edge(a, e, "darr", both=True, entry="W")
    d.text(o + 1.05, 0.55, "push apart", anchor="E", color=DARK["obj"])
    d.text(o + 1.3, -0.95, "alignment at the level of<br>individual users (InfoNCE)")
    d.title(o + 1.3, -1.5, "(c) Contrastive alignment")
    return d


# ====================================================================== Fig. 14
@gold_loss
def fig14():
    d = Diagram("Fig. 14 sequential and star")
    for x in (-0.45, 0, 0.45):
        d.item(x, 0, "src")
    for x, k in ((2.0, "src"), (2.4, "tgt"), (2.8, "src"), (3.2, "tgt"), (3.6, "src")):
        d.item(x, 0, k)
    for x in (5.15, 5.6, 6.05):
        d.item(x, 0, "tgt")
    d.text(0, -0.4, it("S", "S", "u")); d.text(2.8, -0.4, "mixed sequence"); d.text(5.6, -0.4, it("S", "T", "u"))
    e = [d.box(x, 1.0, "sequence encoder", k, w=2.0) for x, k in ((0, "src"), (2.8, "shr"), (5.6, "tgt"))]
    h = [d.box(0, 2.1, v("h", "S", "u"), "src", w=1.0), d.box(2.8, 2.1, v("h", "mix", "u"), "shr", w=1.0),
         d.box(5.6, 2.1, v("h", "T", "u"), "tgt", w=1.0)]
    for x, ee, k in ((0, e[0], "sarr"), (2.8, e[1], "garr"), (5.6, e[2], "tarr")):
        d.line((x, 0.2), d.anchor(ee, "S"), k)
    for ee, hh, k in zip(e, h, ("sarr", "garr", "tarr")):
        d.edge(ee, hh, k)
    d.edge(h[0], h[1], "darr", both=True); d.edge(h[1], h[2], "darr", both=True)
    d.text(1.4, 1.95, "contrast", anchor="N", color=DARK["obj"]); d.text(4.2, 1.95, "contrast", anchor="N", color=DARK["obj"])
    p1 = d.box(1.2, 3.3, f"next item in {it('S')}", "src", w=2.2); p3 = d.box(4.4, 3.3, f"next item in {it('T')}", "tgt", w=2.2)
    d.edge(h[0], p1, "sarr"); d.edge(h[1], p1, "garr"); d.edge(h[1], p3, "garr"); d.edge(h[2], p3, "tarr")
    d.title(2.8, -1.0, "(a) Cross-domain sequential recommendation")
    o = 10.6
    c = d.circle(o, 1.4, f"shared<br>centre<br>{v('W', 'sh')}")
    ds = [d.box(o - 2.2, 2.9, v("W", "1", "spec"), "tgt", w=1.5), d.box(o + 2.2, 2.9, v("W", "2", "spec"), "tgt", w=1.5),
          d.box(o, -0.4, v("W", "3", "spec"), "tgt", w=1.5)]
    for dd, (mx, my) in zip(ds, ((o - 1.15, 2.2), (o + 1.15, 2.2), (o, 0.33))):
        d.edge(c, dd, "garr", both=True)
        d.text(mx, my, "⊙", fs=9, color="#262626", bg=True)
    d.text(o - 2.2, 3.45, "scenario 1"); d.text(o + 2.2, 3.45, "scenario 2"); d.text(o + 0.9, -0.4, "scenario 3", anchor="W")
    d.text(o + 2.85, 1.2, f"{v('W', 'd')} = {v('W', 'sh')} ⊙ {v('W', 'd', 'spec')}<br>each sample updates<br>the centre and its own<br>"
                          "branch; normalisation<br>statistics per scenario", w=3.4)
    d.title(o + 0.4, -1.0, "(b) Star topology for multi-scenario CTR")
    return d


# ====================================================================== Fig. 15
def fig15():
    d = Diagram("Fig. 15 roles of language models")
    rows = [
        ("R1 Transferable<br>item representations",
         [("neu", "item text<br>(title, attributes)"), ("shr", "pre-trained<br>language encoder"), ("shr", "item representation<br>(adaptor or codes)"),
          ("tgt", "sequence<br>recommender"), ("tgt", "new domain: zero-<br>shot or light tuning")], ["arr", "garr", "garr", "tarr"]),
        ("R2 Pre-train,<br>prompt and adapt",
         [("src", "multi-domain<br>interactions"), ("src", "pre-train<br>recommender"), ("neu", "frozen<br>backbone"),
          ("shr", "prompts or adapters<br>(few parameters)"), ("tgt", "target-domain<br>recommender")], ["sarr", "arr", "garr", "tarr"]),
        ("R3 Encoder or<br>knowledge source",
         [("neu", "item text,<br>user histories"), ("shr", "language model<br>(offline)"), ("shr", "embeddings, profiles,<br>pseudo interactions"),
          ("src", "conventional<br>CDR model"), ("tgt", "ranking")], ["arr", "garr", "garr", "tarr"]),
        ("R4 Recommender,<br>generator or agent",
         [("src", "history as text or<br>semantic identifiers"), ("neu", "prompt (+ candidates,<br>retrieved users)"),
          ("shr", "language model<br>(prompted or tuned)"), ("tgt", "generated or<br>ranked items"), ("tgt", "optional<br>explanation")],
         ["sarr", "arr", "garr", "tarr"]),
    ]
    for r, (title, boxes, arrows) in enumerate(rows):
        y = -r * 0.98
        d.text(-1.5, y, title, fs=9.9, color=INK, bold=True, anchor="E", align="left", w=2.75)
        ids = [d.box(i * 2.97, y, t, k, w=2.66, h=0.8, fs=9.9, dashed=False, fixed=True) for i, (k, t) in enumerate(boxes)]
        for a, c, k in zip(ids, ids[1:], arrows):
            d.edge(a, c, k, exit="E", entry="W")
    return d


# ====================================================================== Fig. 16
def fig16():
    d = Diagram("Fig. 16 federated CDR")
    sa = d.box(-1.4, 2.15, "server of domain A", "src", w=2.1)
    sb = d.box(1.4, 2.15, "server of domain B", "tgt", w=2.1)
    for i, x in enumerate((-2.5, 0, 2.5), 1):
        dev = d.box(x, 0, "", "neu", w=2.15, h=1.25)
        d.text(x, 0.42, f"device of user {i}")
        d.item(x - 0.4, -0.04, "src", d=0.24); d.item(x - 0.4, -0.36, "src", d=0.24)
        d.item(x + 0.4, -0.04, "tgt", d=0.24); d.item(x + 0.4, -0.36, "tgt", d=0.24)
        d.user(x, -0.2, "shr")
        d.edge(dev, sa, "darr", both=True, exit="N", entry="S")
        d.edge(dev, sb, "darr", both=True, exit="N", entry="S")
    d.text(0, 1.28, "protected updates only", bg=True)
    d.text(0, -0.98, "data of both domains meet only on the device;<br>user representation stays local")
    d.title(0, -1.8, "(a) User-level federation")
    o = 8.8
    srv = d.box(o, 2.15, "coordinator (or peer-to-peer)", "neu", w=2.9)
    d.frame(o - 3.55, -0.9, o - 0.65, 1.1, color="#082A54"); d.frame(o + 0.65, -0.9, o + 3.55, 1.1, color="#AE282C")
    d.text(o - 3.45, 0.82, "organisation A", anchor="W", color=DARK["src"])
    d.text(o + 3.45, 0.82, "organisation B", anchor="E", color=DARK["tgt"])
    d.box(o - 2.8, 0.25, f"specific<br>{v('z', 'A')}", "src", w=1.15)
    qa = d.box(o - 1.4, 0.25, f"shared<br>{v('z', 'sh')}", "shr", w=1.15)
    qb = d.box(o + 1.4, 0.25, f"shared<br>{v('z', 'sh')}", "shr", w=1.15)
    d.box(o + 2.8, 0.25, f"specific<br>{v('z', 'B')}", "tgt", w=1.15)
    d.text(o - 2.1, -0.55, f"raw data {v('R', 'A')} stays here"); d.text(o + 2.1, -0.55, f"raw data {v('R', 'B')} stays here")
    d.edge(qa, srv, "garr", both=True, exit="N", entry=(0.5 - 1.4 / d.geo[srv][2], 1))
    d.edge(qb, srv, "garr", both=True, exit="N", entry=(0.5 + 1.4 / d.geo[srv][2], 1))
    d.text(o - 1.5, 1.48, "+ noise", anchor="E", color=DARK["shr"]); d.text(o + 1.5, 1.48, "+ noise", anchor="W", color=DARK["shr"])
    d.text(o, -1.25, "exchanged: shared factors, prototypes or prompts;<br>kept local: raw data and domain-specific parts")
    d.title(o, -1.8, "(b) Domain-level federation")
    return d


# ====================================================================== Fig. 18
def fig18():
    d = Diagram("Fig. 18 open challenges")
    W, G = 3.3, 0.12
    X = {"a": 0, "b": 3.58, "c": 7.16, "d": 10.74, "e": 10.74 + W + G}
    st = [d.box(X[k], 0, t, kind, w=W, h=0.7, bold=True, dashed=False)
          for k, t, kind in (("a", "Data and bridge", "shr"), ("b", "Model", "src"), ("c", "Evaluation", "tgt"))]
    st.append(d.box((X["d"] + X["e"]) / 2, 0, "Deployment and society", "obj", w=2 * W + G, h=0.7, bold=True, dashed=False))
    for a, c in zip(st, st[1:]):
        d.edge(a, c)
    ch = {}
    for key, col, r, t, k in (("a1", "a", 1, "<b>C1</b> Predict transferability before training", "shr"),
                              ("a2", "a", 2, "<b>C2</b> Partial, noisy and unknown overlap", "shr"),
                              ("b1", "b", 1, "<b>C3</b> Verifiable selectivity (disentanglement)", "src"),
                              ("b2", "b", 2, "<b>C4</b> What language models transfer", "src"),
                              ("b3", "b", 3, "<b>C8</b> Theory of transfer gain", "src"),
                              ("c1", "c", 1, "<b>C5</b> Evaluation that measures transfer", "tgt"),
                              ("d1", "d", 1, "<b>C6</b> Privacy, security, fairness jointly", "obj"),
                              ("d2", "e", 1, "<b>C7</b> New and drifting domains", "obj"),
                              ("d3", "d", 2, "<b>C9</b> Scale and efficiency", "obj"),
                              ("d4", "e", 2, "<b>C10</b> Explanation, control, consent", "obj")):
        ch[key] = d.box(X[col], -0.05 - 0.92 * r, t, k, w=W, h=0.8, align="left", dashed=False)
    d.text((X["c"] + X["e"]) / 2, -2.8, "negative transfer connects C1, C4, C5 and C6", color=DARK["obj"])
    return d


FIGS = {1: ("fig01_motivation", fig01), 2: ("fig02_roadmap", fig02), 3: ("fig03_prisma", fig03),
        5: ("fig05_overlap", fig05), 6: ("fig06_tasks", fig06), 7: ("fig07_anatomy", fig07),
        8: ("fig08_taxonomy", fig08), 10: ("fig10_classical", fig10), 11: ("fig11_mapping", fig11),
        12: ("fig12_sharedgraph", fig12), 13: ("fig13_alignment", fig13), 14: ("fig14_cdsr_star", fig14),
        15: ("fig15_llm", fig15), 16: ("fig16_federated", fig16), 18: ("fig18_challenges", fig18)}


def find_drawio() -> Path:
    """draw.io desktop: the DRAWIO variable, the usual folder, or the installed Microsoft Store version."""
    for p in (os.environ.get("DRAWIO"), r"C:\Program Files\draw.io\draw.io.exe"):
        if p and Path(p).exists():
            return Path(p)
    r = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-AppxPackage draw.io.draw.ioDiagrams).InstallLocation"],
                       capture_output=True, text=True, timeout=60)
    exe = Path(r.stdout.strip()) / "app" / "draw.io.exe"
    if not r.stdout.strip() or not exe.exists():
        raise SystemExit("draw.io desktop not found; set the DRAWIO variable to draw.io.exe")
    return exe



def export(src: Path, out: Path, fmt: str, scale: float = 1.0):
    cmd = [str(DRAWIO), "-x", "-f", fmt, "--crop", "-b", "4", "-o", str(out), str(src)]
    if fmt == "png":
        cmd[5:5] = ["--scale", str(scale)]
    subprocess.run(cmd, check=True, capture_output=True, timeout=300)


if __name__ == "__main__":
    DRAWIO = find_drawio()
    only = {int(a) for a in sys.argv[1:]}
    for num, (name, fn) in FIGS.items():
        if only and num not in only:
            continue
        f = HERE / f"{name}.drawio"
        f.write_text(fn().xml(), encoding="utf-8")
        export(f, ROOT / "figures" / f"{name}.pdf", "pdf")
        print(f"{name}.drawio -> {name}.pdf")
