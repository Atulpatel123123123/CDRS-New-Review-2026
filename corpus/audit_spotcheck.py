"""Print audit rows for a few well-known papers so the extraction rules can be checked by hand."""
import csv
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = list(csv.DictReader(open(HERE / "fulltext_audit.csv", encoding="utf-8")))
pat = re.compile(r"^CoNet|Personalized Transfer of User Pref|^Contrastive Cross-Domain Sequential|Towards Universal Cross-Domain|"
                 r"^DisenCDR|Bi-directional Transfer Graph|^One Model to Serve All|^Mixed Attention Network|Variational Information Bottleneck|"
                 r"^Transfer-Meta|Triple Sequence|^Cross-Market Product", re.I)
for r in rows:
    if pat.search(r["title"]):
        print(f"{r['year']} {r['title'][:60]}\n   D: {r['datasets']}\n   M: {r['metrics']}\n   P: {r['protocol']}")
s = json.loads((HERE / "fulltext_audit.json").read_text(encoding="utf-8"))
for k in ("candidates_with_arxiv_id", "audited_fulltext", "datasets", "metrics", "protocol", "n_public_dataset_families_per_paper", "audited_per_year"):
    print(k, "=", s[k])
for era, v in s["by_era"].items():
    print(era, "n=", v["n"], "| protocol:", v["protocol"])
