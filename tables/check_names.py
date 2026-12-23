"""Check that every method name in tables/methods.tsv occurs in the verified title or abstract of its reference.
Names that cannot be confirmed are listed so that they can be replaced by a neutral descriptive label."""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = json.loads((ROOT / "refs" / "resolved.json").read_text(encoding="utf-8"))


def norm(s):
    s = re.sub(r"\\textbf|\\text|\$|\^|\{|\}|\\", "", s or "")
    return re.sub(r"[^a-z0-9+]", "", s.lower())


rows = [r for r in csv.reader((ROOT / "tables" / "methods.tsv").open(encoding="utf-8"), delimiter="\t")
        if r and not r[0].startswith("#") and r[0] != "table"]
bad = 0
for t, key, name, *_ in rows:
    e = R.get(key)
    if not e:
        print("MISSING KEY", key)
        bad += 1
        continue
    hay = norm(e.get("title", "")) + " " + norm(e.get("abstract") or "")
    n = norm(name.replace("$\\pi$", "pi"))
    if n and n in hay:
        continue
    bad += 1
    print(f"[{t}] {key:18s} name={name!r:16s} | {e.get('year')} | {e.get('title','')[:110]} | abs={'y' if e.get('abstract') else 'n'}")
print("unconfirmed:", bad, "of", len(rows))
