"""python corpus/find_record.py "regex" -> show screening/eligibility decision of matching records."""
import csv
import re
import sys
from pathlib import Path

csv.field_size_limit(10**9)
rx = re.compile(sys.argv[1], re.I)
for r in csv.DictReader((Path(__file__).resolve().parent / "screening.csv").open(encoding="utf-8")):
    if rx.search(r["title"]):
        print({k: r[k] for k in ("rid", "title", "year", "venue", "peer_reviewed", "citations", "doi", "arxiv_id", "sources", "stage1", "stage1_reason", "stage2", "stage2_reason")})
