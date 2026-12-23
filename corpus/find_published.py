"""Find peer-reviewed versions of the preprints that fail criterion E4.

For every record of screening.csv excluded as a preprint, Crossref is searched for the title. A match needs
the same normalised title and a proceedings, journal or chapter type; theses and posted content do not count.
Writes published_versions.csv, which build_corpus.py applies before the eligibility rules.
Delete published_versions.csv and re-run build_corpus.py first to repeat the search from scratch.
"""
import csv
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from build_corpus import norm_title

HERE = Path(__file__).resolve().parent
TYPES = {"journal-article", "proceedings-article", "book-chapter"}
UA = {"User-Agent": "systematic-review-check/0.1"}


def lookup(r: dict) -> list[dict]:
    for _ in range(3):
        try:
            q = requests.get("https://api.crossref.org/works", headers=UA, timeout=40,
                             params={"query.bibliographic": r["title"], "rows": 5})
            if q.status_code == 200:
                return [{"rid": r["rid"], "title": r["title"], "doi": x["DOI"].lower(),
                         "venue": (x.get("container-title") or [""])[0], "year": x["issued"]["date-parts"][0][0],
                         "pages": (x.get("page") or "").replace("-", "--"), "citations": x.get("is-referenced-by-count", 0)}
                        for x in q.json()["message"]["items"]
                        if x.get("type") in TYPES and norm_title(" ".join(x.get("title") or [])) == norm_title(r["title"])][:1]
        except requests.RequestException:
            pass
        time.sleep(2)
    print("not reachable:", r["title"])
    return []


if __name__ == "__main__":
    rows = [r for r in csv.DictReader(open(HERE / "screening.csv", encoding="utf-8")) if r["stage2_reason"].startswith("Q1")]
    with ThreadPoolExecutor(4) as pool:
        found = [v for vs in pool.map(lookup, rows) for v in vs]
    with open(HERE / "published_versions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["rid", "title", "doi", "venue", "year", "pages", "citations"])
        w.writeheader()
        w.writerows(found)
    print(len(rows), "preprints searched,", len(found), "published versions found")
