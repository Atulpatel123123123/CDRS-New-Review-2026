"""Stricter check: case-sensitive, token-boundary match of the method name in the raw title/abstract."""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = json.loads((ROOT / "refs" / "resolved.json").read_text(encoding="utf-8"))
rows = [r for r in csv.reader((ROOT / "tables" / "methods.tsv").open(encoding="utf-8"), delimiter="\t")
        if r and not r[0].startswith("#") and r[0] != "table"]
for t, key, name, *_ in rows:
    e = R.get(key) or {}
    raw = (e.get("title", "") + " . " + (e.get("abstract") or ""))
    raw = re.sub(r"\\textbf\{([^}]*)\}", r"\1", raw)
    plain = name.replace("$\\pi$", "π").replace("$^2$", "2").replace("$", "")
    pat = r"(?<![A-Za-z0-9])" + re.escape(plain) + r"(?![A-Za-z0-9])"
    alt = plain.replace("2", "$^2$") if "2" in plain else plain
    if re.search(pat, raw) or alt in raw or plain.replace("-", "") in raw.replace("-", "").replace(" ", "") and len(plain) > 6:
        continue
    m = re.search(r"[^.]*(?:named|called|termed|dubbed|propose[sd]?|present)[^.]*\.", e.get("abstract") or "")
    print(f"[{t}] {key:16s} {name!r:22s} | {e.get('title','')[:90]} || {(m.group(0)[:230] if m else '')}")
