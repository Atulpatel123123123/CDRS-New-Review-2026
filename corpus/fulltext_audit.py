"""Full-text evaluation audit on the open-access subset of the reviewed studies.

For every reviewed study (corpus/review_studies.csv) that has an arXiv identifier we fetch the HTML rendering
(arxiv.org/html, falling back to ar5iv), strip the markup, and look for data-set
names, metrics and protocol descriptions. Text is cached in corpus/fulltext/.

Data-set families and metrics are counted from mentions. For everything else the patterns only find
the passages: which protocol elements a text describes, whether company data are used, whether only
shared users are kept, and whether several levels of overlap are tested was decided by reading these
passages. The decisions are in corpus/protocol_read.csv and corpus/overlap_levels.csv.

Outputs:
  corpus/fulltext_audit.csv    one row per audited study
  corpus/fulltext_audit.json   aggregate usage counts (feeds the evaluation figure)

Polite crawling: one request every 5 seconds, resumable from the cache.
"""
from __future__ import annotations

import csv
import html
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
FT = HERE / "fulltext"
FT.mkdir(exist_ok=True)
UA = {"User-Agent": "cdr-survey-v2/0.1 (systematic review; evaluation-protocol audit)"}
csv.field_size_limit(10**9)

DATASETS = {
    "Amazon": r"\bamazon\b",
    "Douban": r"\bdouban\b",
    "MovieLens": r"movielens|\bml-(?:1m|10m|20m|100k|25m)\b",
    "Netflix": r"\bnetflix\b",
    "Yelp": r"\byelp\b",
    "Tenrec": r"\btenrec\b",
    "Alibaba family": r"\btaobao\b|\btmall\b|\baliexpress\b|\bali-ccp\b|\balimama\b|\balipay\b",
    # company names also occur in author affiliations, so they must be followed by a data word
    "Tencent/WeChat": r"\bwechat\b|\btencent (?:video|dataset|data|news|music|platform|qq)|\bqq browser\b",
    "Kuaishou": r"kuairand|kuairec|kuaisar|kuaishou (?:dataset|data|app|platform|short)",
    "Book-Crossing": r"book-?crossing",
    "Last.fm": r"last\.?fm",
    "Epinions": r"epinions",
    "HVIDEO": r"hvideo",
    "XMarket": r"xmarket|\bxwrd\b",
    "Meituan": r"meituan (?:dataset|data|waimai|platform|app)",
}
COMPANY = "Company data"      # decided by reading (protocol_read.csv)
METRICS = {
    "HR/Hit@K": r"\bhr@|\bhit@|hit ratio|hit rate|\bhr\b",
    "NDCG": r"\bndcg\b",
    "Recall": r"\brecall@|\brecall\b(?! that| the fact)",
    "MRR": r"\bmrr\b|mean reciprocal rank",
    "Precision/MAP": r"\bprecision@|\bmap@|mean average precision",
    "AUC": r"\bauc\b|\bgauc\b",
    "LogLoss": r"log-?loss",
    "RMSE": r"\brmse\b",
    "MAE": r"\bmae\b",
    # plain words such as "diversity" are common English, so only metric-like uses count
    "Beyond-accuracy": r"\b(?:diversity|novelty|coverage|serendipity)@|\bild@|intra-list (?:diversity|distance)|"
                       r"\bgini\b|catalog coverage|item coverage|(?:diversity|novelty|coverage) metrics?",
}
# Patterns that find passages on the protocol. Alone they err in both directions (related work, general
# remarks, links to the code of others), so the labels used in the paper come from protocol_read.csv:
#   Leave-one-out split             the last or one interaction per user or sequence is held out
#   Ratio split without time order  random, or the order is not stated; includes cross-validation
#   Time-ordered split              by calendar time, or the latest share of each history is held out
#   Cold-start user split           overlapping users whose target history is hidden form the test set
#   Sampled negatives in the test   test items are ranked against sampled items
#   Full ranking                    test items are ranked against all items
#   Minimum-activity filter         users or items with few interactions are removed
#   Repeated runs or folds          results are averaged over runs, seeds or folds
#   Significance test               a test or its level is reported
#   Hyper-parameter search          a grid, range, validation set or tuning is stated
#   Link to own code                the authors link their own implementation
#   Own online A/B test             the authors report an online test of their method
#   Efficiency measured             time, latency, memory or model size is measured
PROTOCOLS = {
    "Leave-one-out split": r"leave-one-out|leave one out",
    "Ratio split without time order": r"randomly (?:split|divid|partition|select|sampl)\w*[^.]{0,80}(?:training|train|test|validation)|"
                          r"random(?:ly)? split|(?:8:1:1|7:1:2|8:2|7:3|6:2:2)",
    "Time-ordered split": r"chronological(?:ly)? (?:order|split|sort)|(?:split|divid|partition)\w*[^.]{0,60}(?:chronological|timestamp|temporal)|"
                      r"temporal split|time-based split",
    "Sampled negatives in the test": r"(?:99|100|999|1,?000|199|49|50) (?:randomly |random )?(?:sampled |selected )?(?:negative|un-?interacted|non-?interacted|unobserved)|"
                         r"randomly sampl\w+ (?:99|100|999|1,?000|199|49|50)\b|sampled negative items|"
                         r"(?:99|100|999|1,?000|199) (?:items|negatives)[^.]{0,60}(?:not interacted|un-?interacted|negative)",
    "Full ranking": r"full[\s-]rank|all-rank|rank\w* (?:over |among )?all (?:the )?(?:candidate |other )?items|"
                    r"whole item set|entire item set|full item set|all items as candidates",
    "Cold-start user split": r"\d0\s?% of (?:the )?overlapp\w+ users|overlapp\w+ users[^.]{0,60}(?:test|held[\s-]out|removed|validation)|"
                             r"cold-start users?[^.]{0,40}(?:test|evaluat)|"
                             r"(?:ratio|proportion|percentage|fraction)s? of (?:the )?(?:test|cold-start)[^.]{0,25}users",
    "Minimum-activity filter": r"\b(?:5|10|20)-core\b|(?:fewer|less) than \d+ (?:interactions|records|ratings|items)|"
                        r"at least \d+ (?:interactions|records|ratings|items)",
    "Significance test": r"t-test|significance test|statistically significant|p\s?<\s?0\.0\d|wilcoxon|p-value",
    "Repeated runs or folds": r"(?:five|5|ten|10|three|3) (?:different )?(?:random )?(?:seeds|runs|times|trials)|averaged? over|"
                      r"standard deviations?",
    "Hyper-parameter search": r"grid search|hyper-?parameters? (?:search|tuning)|tuned? (?:on|using|with) (?:the )?validation",
    "Link to own code": r"github\.com|gitee\.com|anonymous\.4open",
    "Own online A/B test": r"online a/b|a/b test",
    "Efficiency measured": r"training time|inference time|time complexity|computational cost|latency",
}
# Transfer-specific practices, searched only in the experimental part of the text (from the first
# "experiment"/"evaluation" after 35 % of the body), because introductions discuss them in general.
_U = r"(?:overlapp\w+|common|shared|overlap) users"
TRANSFER = {
    "Single-domain model": r"single[- ]domain (?:\w+ ){0,3}(?:baseline|method|model|approach|counterpart|recommender|algorithm|recommendation)",
    "Shared users only": r"(?:extract|retain|keep|only include|filter)(?:ed|ing|s)?(?! out)(?: \w+){0,1} (?:overlapp\w+|common) users|"
                         r"(?:extract|retain|keep|only include|select)(?:ed|ing|s)? (?:\w+ ){0,6}users (?:who|that|with|having) (?:\w+ ){0,6}(?:in|from|on|across) (?:both|all|the two|two)(?: the)?(?: \w+)? domains|"
                         r"only (?:from )?overlapping users present|with only the overlapping users|and full user overlap",
}
# "Several overlap levels" and "Shared users only" are decided by reading (overlap_levels.csv, protocol_read.csv).
LEVELS = {r["key"] for r in csv.DictReader(open(HERE / "overlap_levels.csv", encoding="utf-8"))}
READ = {r["key"]: r for r in csv.DictReader(open(HERE / "protocol_read.csv", encoding="utf-8"))}
EXP_START = re.compile(r"\bexperiment(?:s|al)?\b|\bempirical (?:study|evaluation)\b|\bevaluation\b", re.I)


def experimental_part(body: str) -> str:
    for m in EXP_START.finditer(body):
        if m.start() > 0.35 * len(body):
            return body[m.start():]
    return body[len(body) // 2:]


MIN_DATASET_MENTIONS, MIN_METRIC_MENTIONS = 3, 2


def rx(d):
    return {k: re.compile(v, re.I) for k, v in d.items()}


DS, MT, PR, TR = rx(DATASETS), rx(METRICS), rx(PROTOCOLS), rx(TRANSFER)
TAG = re.compile(r"<(script|style|math|svg)[\s\S]*?</\1>|<[^>]+>", re.I)


def fetch(aid: str) -> str:
    cache = FT / (aid.replace("/", "_") + ".txt")
    if cache.exists():
        return cache.read_text(encoding="utf-8")
    text = ""
    for url in (f"https://arxiv.org/html/{aid}", f"https://ar5iv.labs.arxiv.org/html/{aid}"):
        try:
            r = requests.get(url, headers=UA, timeout=60)
            if r.status_code == 200 and "ltx_document" in r.text:
                text = " ".join(html.unescape(TAG.sub(" ", r.text)).split())
                break
        except requests.RequestException:
            pass
        time.sleep(5)
    cache.write_text(text, encoding="utf-8")  # empty file = no HTML rendering available
    time.sleep(5)
    return text


def body_only(text: str) -> str:
    """Drop the reference list so that cited-paper titles do not count as usage."""
    m = list(re.finditer(r"\bReferences\b|\bBibliography\b", text))
    return text[: m[-1].start()] if m and m[-1].start() > len(text) * 0.5 else text




def main(limit: int | None) -> None:
    rows = [r for r in csv.DictReader(open(HERE / "review_studies.csv", encoding="utf-8")) if r["arxiv_id"]]
    if limit:
        rows = rows[:limit]
    out = []
    for i, r in enumerate(rows, 1):
        text = fetch(r["arxiv_id"])
        ok = len(text) > 8000
        rec = {"key": r["key"], "rid": r["rid"], "arxiv_id": r["arxiv_id"], "year": r["year"], "branch": r["branch"],
               "title": r["title"], "fulltext_ok": int(ok), "n_chars": len(text)}
        if ok:
            # A dataset / metric counts as used when it is named repeatedly in the body
            # (references removed); a single passing mention in related work does not count.
            body = body_only(text)
            if r["key"] not in READ:
                raise SystemExit(f"{r['key']}: read the text and add a row to protocol_read.csv")
            read = READ[r["key"]]
            rec["datasets"] = "|".join([k for k, p in DS.items() if len(p.findall(body)) >= MIN_DATASET_MENTIONS]
                                       + [COMPANY] * int(read["company_data"]))
            rec["metrics"] = "|".join(k for k, p in MT.items() if len(p.findall(body)) >= MIN_METRIC_MENTIONS)
            rec["protocol"] = read["protocol_elements_in_the_text"]
            exp = experimental_part(body)
            rec["transfer"] = "|".join(["Single-domain model"] * bool(TR["Single-domain model"].search(exp))
                                       + ["Several overlap levels"] * (r["key"] in LEVELS)
                                       + ["Shared users only"] * int(read["shared_users_only"]))
            rec["protocol_patterns"] = "|".join(k for k, p in PR.items() if p.search(body))
        else:
            rec.update({"datasets": "", "metrics": "", "protocol": "", "transfer": "", "protocol_patterns": ""})
        out.append(rec)
        if i % 20 == 0:
            print(f"{i}/{len(rows)} fetched", flush=True)
    with open(HERE / "fulltext_audit.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    ok = [r for r in out if r["fulltext_ok"]]
    bad = {x for r in ok for x in r["protocol"].split("|") if x and x not in PROTOCOLS}
    if bad:
        raise SystemExit(f"unknown labels in protocol_read.csv: {bad}")

    def multi(col, sub=ok):
        c = Counter()
        for r in sub:
            c.update(x for x in r[col].split("|") if x)
        return dict(c.most_common())

    def era(lo, hi):
        sub = [r for r in ok if lo <= int(r["year"]) <= hi]
        return {"n": len(sub), "datasets": multi("datasets", sub), "metrics": multi("metrics", sub), "protocol": multi("protocol", sub), "transfer": multi("transfer", sub)}

    cooc = Counter()
    for r in ok:
        for d in r["datasets"].split("|"):
            for m in r["metrics"].split("|"):
                if d and m:
                    cooc[f"{d}||{m}"] += 1
    n_ds = Counter(len([x for x in r["datasets"].split("|") if x and x != COMPANY]) for r in ok)
    summary = {
        "candidates_with_arxiv_id": len(out),
        "audited_fulltext": len(ok),
        "datasets": multi("datasets"),
        "metrics": multi("metrics"),
        "protocol": multi("protocol"),
        "transfer": multi("transfer"),
        "dataset_metric_cooccurrence": dict(cooc),
        "n_public_dataset_families_per_paper": dict(sorted(n_ds.items())),
        "by_era": {"2007-2019": era(2007, 2019), "2020-2022": era(2020, 2022), "2023-2026": era(2023, 2026)},
        "audited_per_year": dict(sorted(Counter(int(r["year"]) for r in ok).items())),
    }
    (HERE / "fulltext_audit.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("dataset_metric_cooccurrence", "by_era")}, indent=1))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
