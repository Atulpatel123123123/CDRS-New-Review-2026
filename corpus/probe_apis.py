"""Probe: how does the arXiv API treat hyphenated phrases? (informs search.py)"""
import re
import time

import requests

UA = {"User-Agent": "cdr-survey-v2/0.1 (systematic review corpus builder)"}
VARIANTS = [
    'abs:"cross-domain recommendation"',
    'abs:"cross domain recommendation"',
    'abs:"cross-domain recommender"',
    'all:"cross-domain recommendation"',
    'abs:"cross-domain" AND abs:recommendation',
    'ti:"cross-domain" AND ti:recommendation',
]
for v in VARIANTS:
    r = requests.get(
        "http://export.arxiv.org/api/query",
        params={"search_query": v, "max_results": 1},
        headers=UA,
        timeout=60,
    )
    m = re.search(r"totalResults[^>]*>(\d+)<", r.text)
    print(f"{v!r:55} -> {m.group(1) if m else r.status_code}")
    time.sleep(3.2)
