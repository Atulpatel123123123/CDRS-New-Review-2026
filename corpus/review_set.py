"""The reviewed studies: every primary study that the article discusses, one row per study.

Reads   corpus/included.csv (eligible records), coding rules of code_corpus.py, refs/resolved.json,
        the \\cite commands of the sections, the groups of tables/make_tables.py
Writes  corpus/review_studies.csv   key, bibliographic data, taxonomy branch and leaf, settings, concerns
        corpus/review_summary.json  counts used by export_numbers.py, make_figures.py and make_diagrams.py

The branch of a study is the part of the taxonomy in which the article analyses it, which is the group
of its comparison table (GROUPS in tables/make_tables.py). Settings and concerns are keyword codes from
title and abstract (code_corpus.py).
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / "tables")]
csv.field_size_limit(10**9)
from code_corpus import code_one, venue_short  # noqa: E402
from export_numbers import BACKGROUND  # noqa: E402
from make_tables import GROUPS  # noqa: E402

LEAVES = {t: [g for g, _ in gs] for t, gs in GROUPS.items()}     # branch -> leaves, in the order of the taxonomy


def cited_keys() -> set[str]:
    out: set[str] = set()
    for p in (ROOT / "sections").glob("*.tex"):
        for grp in re.findall(r"\\cite[tp]?\{([^}]*)\}", p.read_text(encoding="utf-8")):
            out.update(k.strip() for k in grp.split(","))
    return out


def main() -> None:
    R = json.loads((ROOT / "refs" / "resolved.json").read_text(encoding="utf-8"))
    eligible = {r["rid"]: r for r in csv.DictReader(open(HERE / "included.csv", encoding="utf-8"))}
    leaf = {k: g for t in GROUPS.values() for g, ks in t for k in ks}
    assert len(leaf) == sum(len(ks) for t in GROUPS.values() for _, ks in t), "a study is in two groups"
    branch = {g: b for b, gs in LEAVES.items() for g in gs}
    arx_file = HERE / "review_arxiv_ids.json"     # versions found by exact title and author
    arx = json.loads(arx_file.read_text(encoding="utf-8")) if arx_file.exists() else {}
    cited = cited_keys()
    keys = sorted(k for k in cited if k not in BACKGROUND and not k.startswith("sv_"))
    if set(keys) != set(leaf):
        raise SystemExit(f"no branch: {sorted(set(keys) - set(leaf))}; not cited: {sorted(set(leaf) - set(keys))}")
    rows = []
    for k in keys:
        v = R[k]
        e = eligible.get(v.get("rid") or "")
        rec = e or {"title": v["title"], "year": v["year"], "venue": v["container"], "abstract": v.get("abstract") or "",
                    "citations": "", "doi": v["doi"], "arxiv_id": v.get("arxiv_id") or "", "peer_reviewed": "1"}
        c = code_one(rec)
        rows.append({"key": k, "rid": v.get("rid") or "", "found_by": "database search" if e else "citation searching",
                     "title": v["title"], "year": rec["year"], "venue": v["container"] or rec["venue"],
                     "venue_short": venue_short(rec["venue"] or v["container"]), "doi": v["doi"],
                     "arxiv_id": rec["arxiv_id"] or arx.get(k, ""), "citations": rec["citations"],
                     "branch": branch[leaf[k]], "leaf": leaf[k], "scenario": c["scenario"], "concerns": c["concerns"],
                     "code_mentioned": c["code_mentioned"], "has_abstract": c["has_abstract"]})
    with open(HERE / "review_studies.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    def multi(col):
        c = Counter()
        for r in rows:
            c.update(x for x in r[col].split("|") if x)
        return dict(c.most_common())

    sel = {r["rid"] for r in rows if r["found_by"] == "database search"}
    cites = lambda rs: sum(int(r["citations"] or 0) for r in rs)  # noqa: E731
    top50 = sorted(eligible.values(), key=lambda r: -int(r["citations"] or 0))[:50]
    no_doi = [r for r in eligible.values() if not r["doi"]]
    summary = {
        "n": len(rows), "from_databases": len(sel), "from_citation_searching": len(rows) - len(sel),
        "eligible": len(eligible), "eligible_without_doi": len(no_doi),
        "not_selected": len(eligible) - len(no_doi) - len(sel),
        "citation_share": round(cites([eligible[r] for r in sel]) / cites(eligible.values()), 4),
        "of_top50_cited": sum(r["rid"] in sel for r in top50),
        "references": len(cited), "n_with_abstract": sum(r["has_abstract"] for r in rows),
        "branch": dict(Counter(r["branch"] for r in rows)), "leaf": {g: sum(r["leaf"] == g for r in rows) for g in branch},
        "scenario": multi("scenario"), "concerns": multi("concerns"),
        "venue_short": dict(Counter(r["venue_short"] for r in rows).most_common()),
        "code_mentioned_in_abstract": sum(r["code_mentioned"] for r in rows),
        "per_year": dict(sorted(Counter(int(r["year"]) for r in rows).items())),
    }
    (HERE / "review_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
