import csv
from collections import Counter
from pathlib import Path

csv.field_size_limit(10**9)
rows = list(csv.DictReader((Path(__file__).resolve().parent / "screening.csv").open(encoding="utf-8")))
q1 = [r for r in rows if r["stage2_reason"].startswith("Q1")]
print("Q1 excluded:", len(q1))
print("by sources:", Counter(r["sources"] for r in q1).most_common())
print("arxiv-only by year:", sorted(Counter(r["year"] for r in q1 if r["sources"] == "arxiv").items()))
print("stage counts:", Counter((r["stage1"], r["stage2"]) for r in rows))
