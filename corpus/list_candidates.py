"""Print compact candidate lists (title + truncated abstract) for selecting cited works.

  python corpus/list_candidates.py surveys
  python corpus/list_candidates.py recent <family|scenario|concern> [k] [chars]
  python corpus/list_candidates.py find "<regex on title>"
"""
import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
csv.field_size_limit(10**9)


def rows(name):
    return list(csv.DictReader(open(HERE / name, encoding="utf-8")))


mode = sys.argv[1]
if mode == "surveys":
    for r in sorted(rows("surveys.csv"), key=lambda r: -int(r["citations"]))[:32]:
        print(f"{r['rid']} {r['year']} c={r['citations']} | {r['title'][:120]} | {r['venue'][:40]}")
elif mode == "find":
    rx = re.compile(sys.argv[2], re.I)
    for r in rows("dedup.csv"):
        if rx.search(r["title"]):
            print(f"{r['rid']} {r['year']} c={r['citations']} | {r['title'][:110]} | {r['venue'][:40]} | {r['doi']}")
else:
    key, k = sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 12
    chars = int(sys.argv[4]) if len(sys.argv) > 4 else 420
    inc = {r["rid"]: r for r in rows("included.csv")}
    cs = rows("coding_sheet.csv")
    lo = 2024 if mode == "recent" else 2008
    sel = [r for r in cs if int(r["year"]) >= lo and (r["family"] == key or key in r["scenario"].split("|") or key in r["concerns"].split("|")) and r["has_abstract"] == "1"]
    sel.sort(key=lambda r: -int(r["citations"]))
    cue = re.compile(r"(?:to this end|in this (?:paper|work|study)|this (?:paper|work|study)|we (?:propose|present|introduce|develop|design)|to (?:address|tackle|solve|overcome|bridge))", re.I)
    skip = set(sys.argv[5].split(",")) if len(sys.argv) > 5 else set()
    for r in [x for x in sel if x["rid"] not in skip][:k]:
        a = inc[r["rid"]]["abstract"]
        m = cue.search(a)
        a = a[m.start():] if m else a
        print(f"{r['rid']} {r['year']} c={r['citations']} [{r['venue_short']}] {r['title'][:120]}\n   {a[:chars]}")
