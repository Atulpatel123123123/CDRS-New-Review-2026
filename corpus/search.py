"""Database search for the CDR systematic review.

Sources (all queried through public, keyless APIs):
  openalex  - title/abstract phrase search, cursor paging
  s2        - Semantic Scholar bulk search
  arxiv     - title/abstract phrase search
  crossref  - bibliographic relevance search, top-N, title-filtered locally

Every raw response is cached in corpus/raw/ so the run is resumable and the
PRISMA identification counts can be recomputed from disk.

Usage:
  python corpus/search.py                 # all sources
  python corpus/search.py openalex arxiv  # selected sources
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
RAW.mkdir(exist_ok=True)
LOG = HERE / "search_log.json"

YEAR_FROM, YEAR_TO = 2008, 2026
UA = {"User-Agent": "cdr-survey-v2/0.1 (systematic review corpus builder)"}

# id, phrase list (AND-ed when more than one phrase)
QUERIES: list[tuple[str, list[str]]] = [
    ("q01", ["cross-domain recommendation"]),
    ("q02", ["cross-domain recommender"]),
    ("q03", ["cross-domain collaborative filtering"]),
    ("q04", ["cross-domain sequential recommendation"]),
    ("q05", ["multi-domain recommendation"]),
    ("q06", ["cross-domain CTR prediction"]),
    ("q07", ["cross-domain click-through rate"]),
    ("q08", ["cross-market recommendation"]),
    ("q09", ["multi-scenario recommendation"]),
    ("q10", ["dual-target cross-domain"]),
    ("q11", ["transfer learning", "collaborative filtering"]),
    ("q12", ["cross-domain", "cold-start recommendation"]),
    ("q13", ["cross-domain", "recommendation"]),  # broad recall query
]

# Local topical filter used only for Crossref (its search is relevance-ranked,
# not phrase-exact, so we keep records whose title carries a CDR term).
TITLE_RE = re.compile(
    r"cross[\s-]?domain|multi[\s-]?domain|cross[\s-]?market|multi[\s-]?scenario|"
    r"transfer learning|cross[\s-]?platform|cross[\s-]?system",
    re.I,
)
REC_RE = re.compile(r"recommend|collaborative filtering|click[\s-]through|\bctr\b", re.I)


def get(url: str, params: dict, tries: int = 9, base_sleep: float = 4.0) -> requests.Response:
    """GET with exponential backoff on 429/5xx/network errors."""
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=90)
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code}: {r.text[:200]}"
            if r.status_code not in (429, 500, 502, 503, 504):
                break
        except requests.RequestException as e:
            last = f"{type(e).__name__}: {e}"
        time.sleep(min(90, base_sleep * (1.7**i)))
    raise RuntimeError(f"GET failed for {url} -> {last}")


def save(name: str, records: list[dict], meta: dict) -> None:
    (RAW / f"{name}.json").write_text(
        json.dumps({"meta": meta, "records": records}, ensure_ascii=False), encoding="utf-8"
    )


def cached(name: str) -> dict | None:
    p = RAW / f"{name}.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return None


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------- OpenAlex
def openalex(qid: str, phrases: list[str]) -> dict:
    expr = " AND ".join(f'"{p}"' for p in phrases)
    flt = f"title_and_abstract.search:{expr},publication_year:{YEAR_FROM}-{YEAR_TO}"
    sel = (
        "id,doi,title,publication_year,publication_date,type,language,cited_by_count,"
        "primary_location,authorships,abstract_inverted_index,ids,open_access,biblio,locations"
    )
    # Keyless access: basic page= paging. With OPENALEX_API_KEY set: cursor paging.
    key = os.environ.get("OPENALEX_API_KEY")
    out, total, page, cursor = [], None, 1, "*"
    while True:
        params = {"filter": flt, "per-page": 200, "select": sel}
        if key:
            params.update({"cursor": cursor, "api_key": key})
        else:
            params["page"] = page
        j = get("https://api.openalex.org/works", params).json()
        total = j["meta"]["count"]
        out.extend(j["results"])
        if not j["results"] or len(out) >= total:
            break
        page += 1
        cursor = j["meta"].get("next_cursor")
        if key and not cursor:
            break
        time.sleep(0.5)
    return {"query": flt, "reported_total": total, "records": out}


# --------------------------------------------------------------------------- Semantic Scholar
def s2(qid: str, phrases: list[str]) -> dict:
    expr = " + ".join(f'"{p}"' for p in phrases)
    fields = (
        "title,year,venue,publicationVenue,externalIds,abstract,citationCount,"
        "publicationTypes,authors,publicationDate,openAccessPdf,journal"
    )
    out, token, total = [], None, None
    while True:
        params = {"query": expr, "fields": fields, "year": f"{YEAR_FROM}-{YEAR_TO}"}
        if token:
            params["token"] = token
        j = get("https://api.semanticscholar.org/graph/v1/paper/search/bulk", params).json()
        total = j.get("total", total)
        out.extend(j.get("data") or [])
        token = j.get("token")
        if not token:
            break
        time.sleep(3)
    return {"query": expr, "reported_total": total, "records": out}


# --------------------------------------------------------------------------- arXiv
ATOM = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}


def arxiv(qid: str, phrases: list[str]) -> dict:
    expr = " AND ".join(f'(ti:"{p}" OR abs:"{p}")' for p in phrases)
    out, start, total = [], 0, None
    while True:
        r = get(
            "http://export.arxiv.org/api/query",
            {
                "search_query": expr,
                "start": start,
                "max_results": 200,
                "sortBy": "submittedDate",
                "sortOrder": "ascending",
            },
        )
        root = ET.fromstring(r.text)
        tr = root.find("{http://a9.com/-/spec/opensearch/1.1/}totalResults")
        total = int(tr.text) if tr is not None else total
        entries = root.findall("a:entry", ATOM)
        if not entries:
            # arXiv occasionally returns an empty page; retry once before giving up
            if total and start < total:
                time.sleep(6)
                r = get("http://export.arxiv.org/api/query", {"search_query": expr, "start": start, "max_results": 200, "sortBy": "submittedDate", "sortOrder": "ascending"})
                entries = ET.fromstring(r.text).findall("a:entry", ATOM)
            if not entries:
                break
        for e in entries:
            def t(tag: str) -> str:
                el = e.find(tag, ATOM)
                return " ".join((el.text or "").split()) if el is not None else ""

            aid = t("a:id").rsplit("/abs/", 1)[-1]
            out.append(
                {
                    "arxiv_id": re.sub(r"v\d+$", "", aid),
                    "title": t("a:title"),
                    "abstract": t("a:summary"),
                    "published": t("a:published"),
                    "doi": t("x:doi"),
                    "journal_ref": t("x:journal_ref"),
                    "comment": t("x:comment"),
                    "authors": [
                        " ".join((a.find("a:name", ATOM).text or "").split())
                        for a in e.findall("a:author", ATOM)
                    ],
                    "primary_category": (e.find("x:primary_category", ATOM).attrib.get("term") if e.find("x:primary_category", ATOM) is not None else ""),
                }
            )
        start += len(entries)
        if total is not None and start >= total:
            break
        time.sleep(3.2)
    out = [o for o in out if YEAR_FROM <= int(o["published"][:4] or 0) <= YEAR_TO]
    return {"query": expr, "reported_total": total, "records": out}


# --------------------------------------------------------------------------- Crossref
CROSSREF_TOP_N = 2000


def crossref(qid: str, phrases: list[str]) -> dict:
    q = " ".join(phrases)
    # offset paging (not cursor): only offset paging keeps the relevance ordering
    out, total, seen = [], None, 0
    while seen < CROSSREF_TOP_N:
        j = get(
            "https://api.crossref.org/works",
            {
                "query.bibliographic": q,
                "filter": f"from-pub-date:{YEAR_FROM},until-pub-date:{YEAR_TO},type:journal-article,type:proceedings-article",
                "rows": 1000,
                "offset": seen,
                "sort": "relevance",
                "select": "DOI,title,author,issued,container-title,type,is-referenced-by-count,abstract,publisher,page,volume,issue",
            },
        ).json()["message"]
        total = j.get("total-results", total)
        items = j.get("items") or []
        if not items:
            break
        seen += len(items)
        for it in items:
            title = " ".join(it.get("title") or [])
            if TITLE_RE.search(title) and REC_RE.search(title):
                out.append(it)
        time.sleep(1)
    return {
        "query": f"query.bibliographic={q} (top {CROSSREF_TOP_N} by relevance, title-filtered)",
        "reported_total": total,
        "screened_top_n": seen,
        "records": out,
    }


SOURCES = {"openalex": openalex, "s2": s2, "arxiv": arxiv, "crossref": crossref}


def main(argv: list[str]) -> None:
    wanted = [a for a in argv if a in SOURCES] or list(SOURCES)
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {}
    for src in wanted:
        for qid, phrases in QUERIES:
            name = f"{src}_{qid}"
            if cached(name) is not None:
                print(f"[cache] {name}")
                continue
            try:
                res = SOURCES[src](qid, phrases)
            except Exception as e:  # noqa: BLE001
                print(f"[FAIL ] {name}: {e}")
                log[name] = {"status": "failed", "error": str(e)[:300], "when": now()}
                LOG.write_text(json.dumps(log, indent=1), encoding="utf-8")
                continue
            meta = {k: v for k, v in res.items() if k != "records"}
            meta.update({"source": src, "qid": qid, "phrases": phrases, "retrieved": now(), "n": len(res["records"])})
            save(name, res["records"], meta)
            log[name] = {"status": "ok", **meta}
            LOG.write_text(json.dumps(log, indent=1), encoding="utf-8")
            print(f"[ok   ] {name}: {len(res['records'])} records (reported total {res.get('reported_total')})")


if __name__ == "__main__":
    main(sys.argv[1:])
