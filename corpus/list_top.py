"""Titles of the most-cited included studies in a year range (titles only).

  python corpus/list_top.py 2008 2016 60
"""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
csv.field_size_limit(10**9)
lo, hi, k = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
rows = [r for r in csv.DictReader(open(HERE / "coding_sheet.csv", encoding="utf-8")) if lo <= int(r["year"]) <= hi]
rows.sort(key=lambda r: -int(r["citations"]))
for r in rows[:k]:
    print(f"{r['rid']} {r['year']} c={r['citations']} [{r['venue_short']}|{r['family'][:6]}] {r['title'][:118]}")
