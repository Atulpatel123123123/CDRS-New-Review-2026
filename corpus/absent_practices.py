"""Text searches behind the statements that a practice was not found in the audited full texts.

Prints every match with its context, so that the passages can be read. Input: corpus/review_studies.csv,
fulltext_audit.csv and the cached texts in corpus/fulltext/ (written by fulltext_audit.py).
"""
import csv
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEARCH = {
    "contamination": (lambda r: r["branch"] == "llm",
                      r"contaminat|memori[sz]|data leakage|(?:knowledge|training)[- ]cut-?off|seen during (?:pre-?)?training"),
    "attack": (lambda r: "privacy" in r["concerns"].split("|") or r["leaf"].startswith(("Restricted", "Federated")),
               r"(?:membership|attribute|property|feature|gradient)[- ](?:inference|inversion|leakage)|inference attack|inversion attack|reconstruction attack|model inversion|attack"),
    "user perception": (lambda r: True, r"user stud(?:y|ies)|questionnaire|human evaluat|participants"),
    # candidates for overlap_levels.csv
    "overlap levels": (lambda r: True, r"overlap\w*[^.]{0,60}(?:ratio|proportion|percentage|scale|\d0 ?%)|(?:number|ratio|proportion|percentage)s? of (?:the )?(?:overlap\w*|bridge|test|cold-start)[^.]{0,25}users"),
}


def texts():
    ok = {r["key"]: r for r in csv.DictReader(open(HERE / "fulltext_audit.csv", encoding="utf-8")) if r["fulltext_ok"] == "1"}
    for r in csv.DictReader(open(HERE / "review_studies.csv", encoding="utf-8")):
        if r["key"] in ok:
            yield {**ok[r["key"]], **r}, (HERE / "fulltext" / (r["arxiv_id"].replace("/", "_") + ".txt")).read_text(encoding="utf-8")


def main(limit=6, width=110):
    data = list(texts())
    for name, (keep, pattern) in SEARCH.items():
        sub = [(r, t) for r, t in data if keep(r)]
        print(f"\n===== {name}: {len(sub)} texts: {' '.join(r['key'] for r, _ in sub) if len(sub) < 30 else ''}")
        for r, t in sub:
            hits = list(re.finditer(pattern, t, re.I))
            for h in hits[:limit]:
                print(f"[{r['key']} {len(hits)}] ...{' '.join(t[max(0, h.start() - width):h.end() + width].split())}...")


if __name__ == "__main__":
    main()
