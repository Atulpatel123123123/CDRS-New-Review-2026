"""Resolve and verify every reference, then write references.bib.

For each row of refs/key_papers.tsv (key, year hint, title as we believe it to be):
  1. locate the work: corpus/dedup.csv -> Crossref title search -> arXiv title search
  2. fetch authoritative metadata (Crossref by DOI, or the arXiv record)
  3. accept only if the authoritative title matches (similarity >= 0.90) and the
     year is within 2 of the hint
  4. emit a BibTeX entry built purely from the authoritative metadata

Entries that fail are listed in refs/unresolved.txt and are NOT written to
references.bib, so an unverifiable reference can never be cited.

Outputs: references.bib, refs/resolved.json, refs/unresolved.txt, refs/verification_report.csv
"""
from __future__ import annotations

import csv
import difflib
import html
import json
import re
import sys
import time
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE_P = HERE / "cache.json"
UA = {"User-Agent": "cdr-survey-v2/0.1 (reference verification)"}
csv.field_size_limit(10**9)
CACHE: dict = json.loads(CACHE_P.read_text(encoding="utf-8")) if CACHE_P.exists() else {}
ATOM = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}


def nt(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "").lower()
    t = t.replace("π", "pi").replace("²", "2")
    return re.sub(r"[^a-z0-9]+", "", t)


MIN_SIM = 0.96


def sim(a: str, b: str) -> float:
    """Title similarity on normalised strings (1.0 = identical). No prefix/subtitle
    shortcut: 'Cross-Domain Recommendation' must not match every title that starts with it."""
    na, nb = nt(a), nt(b)
    if not na or not nb:
        return 0.0
    return 1.0 if na == nb else difflib.SequenceMatcher(None, na, nb).ratio()


def full_title(m: dict) -> str:
    """Crossref stores 'Main: Subtitle' as two fields for many publishers (e.g. ACM)."""
    t = clean(" ".join((m.get("title") or [])[:1]))
    s = clean(" ".join((m.get("subtitle") or [])[:1]))
    return f"{t}: {s}" if s and nt(s) not in nt(t) else t


VENUE_NAMES = {  # OpenAlex source names -> conventional proceedings titles (formatting only)
    "neural information processing systems": "Advances in Neural Information Processing Systems",
    "international conference on machine learning": "Proceedings of the International Conference on Machine Learning",
    "international joint conference on artificial intelligence": "Proceedings of the International Joint Conference on Artificial Intelligence",
    "uncertainty in artificial intelligence": "Proceedings of the Conference on Uncertainty in Artificial Intelligence",
    "international world wide web conference (www)": "Proceedings of the International Conference on World Wide Web",
    "acm sigkdd conference on knowledge discovery and data mining (kdd)": "Proceedings of the ACM SIGKDD International Conference on Knowledge Discovery and Data Mining",
    "international conference on artificial intelligence and statistics": "Proceedings of the International Conference on Artificial Intelligence and Statistics",
}


def split_name(n: str) -> tuple[str, str]:
    parts = n.split()
    if len(parts) < 2:
        # OpenAlex occasionally stores 'FamilyGiven' as one token
        m = re.fullmatch(r"([A-Z][a-z]+)([A-Z][a-z]+)", n)
        return (m.group(1), m.group(2)) if m else (n, "")
    k = len(parts) - 1
    while k > 1 and parts[k - 1].lower() in {"de", "van", "von", "der", "den", "di", "da", "del", "la", "le", "dos", "ten"}:
        k -= 1
    return (" ".join(parts[k:]), " ".join(parts[:k]))


def clean(s) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", s or "")).split())


class LookupFailed(Exception):
    """The service could not be reached (as opposed to 'the work does not exist')."""


FAILED_LOOKUPS: list[str] = []


def http(url: str, params: dict | None = None) -> requests.Response | None:
    """Return the response, None for a definitive 404, or raise LookupFailed."""
    last = ""
    for i in range(7):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=60)
            if r.status_code == 200:
                time.sleep(0.4)  # stay well inside the public rate limits
                return r
            if r.status_code == 404:
                return None
            last = f"HTTP {r.status_code}"
            wait = float(r.headers.get("Retry-After", 0) or 0)
        except requests.RequestException as e:
            last, wait = type(e).__name__, 0
        time.sleep(max(wait, 3 * (i + 1)))
    raise LookupFailed(f"{url} {params or ''} -> {last}")


def cached(key: str, fn):
    """Cache successful lookups only; a service failure is never stored as 'not found'."""
    if key not in CACHE:
        try:
            CACHE[key] = fn()
        except LookupFailed as e:
            FAILED_LOOKUPS.append(str(e)[:160])
            return None
        CACHE_P.write_text(json.dumps(CACHE, ensure_ascii=False), encoding="utf-8")
    return CACHE[key]


# --------------------------------------------------------------------------- locate
def corpus_index() -> list[dict]:
    return list(csv.DictReader(open(ROOT / "corpus" / "dedup.csv", encoding="utf-8")))


def find_in_corpus(title: str, corpus: list[dict]) -> dict | None:
    q = nt(title)
    best, best_s = None, 0.0
    for r in corpus:
        t = nt(r["title"])
        if t == q or (len(t) >= 40 and q.startswith(t)):  # corpus title may lack the subtitle
            return r
        if t[:12] == q[:12] or q[:30] in t:
            s = sim(title, r["title"])
            if s > best_s:
                best, best_s = r, s
    return best if best_s >= 0.92 else None


TYPE_RANK = {"journal-article": 0, "proceedings-article": 0, "book-chapter": 1, "posted-content": 3}


def crossref_search(title: str, year: int) -> str:
    def run():
        r = http("https://api.crossref.org/works", {"query.bibliographic": title, "rows": 20,
                                                    "select": "DOI,title,subtitle,type,issued,container-title"})
        return (r.json()["message"]["items"] if r else [])

    cands = []
    for it in cached("cr_search2:" + nt(title), run) or []:
        s = max(sim(title, full_title(it)), sim(title, clean(" ".join((it.get("title") or [])[:1]))))
        y = ((it.get("issued") or {}).get("date-parts") or [[None]])[0][0]
        if s >= MIN_SIM and y and abs(y - year) <= 2:
            cands.append((TYPE_RANK.get(it.get("type"), 2), abs(y - year), -s, it["DOI"].lower()))
    return sorted(cands)[0][3] if cands else ""


def arxiv_search(title: str) -> str:
    def run():
        q = re.sub(r"[^\w\s]", " ", title)
        r = http("http://export.arxiv.org/api/query", {"search_query": f'ti:"{q}"', "max_results": 5})
        time.sleep(3.1)
        out = []
        if r:
            for e in ET.fromstring(r.text).findall("a:entry", ATOM):
                out.append({"id": re.sub(r"v\d+$", "", e.find("a:id", ATOM).text.rsplit("/abs/", 1)[-1]),
                            "title": " ".join(e.find("a:title", ATOM).text.split())})
        return out

    for c in cached("ax_search:" + nt(title), run) or []:
        if sim(title, c["title"]) >= MIN_SIM:
            return c["id"]
    return ""


# --------------------------------------------------------------------------- authoritative metadata
def crossref_by_doi(doi: str) -> dict | None:
    def run():
        r = http(f"https://api.crossref.org/works/{doi}")
        return r.json()["message"] if r else None

    m = cached("cr_doi:" + doi, run)
    if not m:
        return None
    dp = None
    for k in ("issued", "published", "published-print", "published-online"):
        dp = ((m.get(k) or {}).get("date-parts") or [[None]])[0][0]
        if dp:
            break
    authors = [(a.get("family", ""), a.get("given", "")) for a in (m.get("author") or []) if a.get("family") or a.get("name")]
    if not authors:
        authors = [(a.get("name", ""), "") for a in (m.get("author") or [])]
    return {
        "source": "crossref", "doi": doi, "title": full_title(m),
        "authors": authors, "year": dp, "container": clean(" ".join((m.get("container-title") or [])[:1])),
        "type": m.get("type", ""), "volume": m.get("volume", ""), "issue": m.get("issue", ""),
        "pages": (m.get("page") or "").replace("-", "--").replace("----", "--"),
        "publisher": m.get("publisher", ""), "arxiv_id": "",
    }


def arxiv_by_id(aid: str) -> dict | None:
    def run():
        r = http("http://export.arxiv.org/api/query", {"id_list": aid})
        time.sleep(3.1)
        if not r:
            return None
        e = ET.fromstring(r.text).find("a:entry", ATOM)
        if e is None or e.find("a:title", ATOM) is None:
            return None
        return {"title": " ".join(e.find("a:title", ATOM).text.split()),
                "authors": [" ".join(a.find("a:name", ATOM).text.split()) for a in e.findall("a:author", ATOM)],
                "year": int(e.find("a:published", ATOM).text[:4])}

    m = cached("ax_id:" + aid, run)
    if not m:
        return None
    authors = [split_name(n) for n in m["authors"]]
    return {"source": "arxiv", "doi": "", "title": m["title"], "authors": authors, "year": m["year"],
            "container": f"arXiv preprint arXiv:{aid}", "type": "preprint", "volume": "", "issue": "",
            "pages": "", "publisher": "", "arxiv_id": aid}


REPO_VENUE = re.compile(r"arxiv|ssrn|zenodo|research square|researchgate|repository|preprint|hal \(|figshare|osf|"
                        r"university|pubmed|doaj|citeseer|semantic scholar|dblp|springer link|ieee xplore", re.I)


def openalex_lookup(title: str, year: int) -> dict | None:
    """Third authority, used for works without a Crossref record (older IJCAI/AAAI/UAI,
    NeurIPS, ICML, JMLR, CEUR workshops). Only records with a real (non-repository) venue count."""
    def run():
        q = " ".join(re.sub(r"[^\w\s]", " ", title).split())
        r = http("https://api.openalex.org/works", {
            "filter": f"title.search:{q}", "per-page": 10,
            "select": "id,doi,title,publication_year,type,primary_location,locations,authorships,biblio"})
        return r.json()["results"] if r else []

    best = None
    for w in cached("oa_title:" + nt(title), run) or []:
        if sim(title, w.get("title") or "") < MIN_SIM:
            continue
        for loc in [w.get("primary_location")] + (w.get("locations") or []):
            src = (loc or {}).get("source") or {}
            name = src.get("display_name") or ""
            y = w.get("publication_year")
            if not name or REPO_VENUE.search(name) or not y or abs(y - year) > 2:
                continue
            authors = [split_name(a["author"]["display_name"]) for a in (w.get("authorships") or []) if a.get("author")]
            if not authors:
                continue
            b = w.get("biblio") or {}
            doi = re.sub(r"^https?://doi\.org/", "", (w.get("doi") or "").lower())
            cand = {"source": "openalex", "doi": "" if doi.startswith("10.48550") else doi, "title": clean(w["title"]),
                    "authors": authors, "year": y, "container": VENUE_NAMES.get(clean(name).lower(), clean(name)),
                    "type": "journal-article" if src.get("type") == "journal" else "proceedings-article",
                    "volume": b.get("volume") or "", "issue": b.get("issue") or "",
                    "pages": "--".join(x for x in [b.get("first_page"), b.get("last_page")] if x),
                    "publisher": "", "arxiv_id": "", "openalex_id": w["id"].rsplit("/", 1)[-1]}
            if best is None or abs(y - year) < abs(best["year"] - year):
                best = cand
            break
    return best


# --------------------------------------------------------------------------- BibTeX
ACCENTS = {"\u0301": "'", "\u0300": "`", "\u0302": "^", "\u0308": '"', "\u0303": "~", "\u030c": "v ",
           "\u0327": "c ", "\u030a": "r ", "\u0304": "=", "\u0306": "u ", "\u0328": "k ", "\u0307": ".", "\u030b": "H "}
SPECIAL = {"ø": r"{\o}", "Ø": r"{\O}", "ß": r"{\ss}", "ł": r"{\l}", "Ł": r"{\L}", "æ": r"{\ae}", "œ": r"{\oe}",
           "đ": "d", "ı": r"{\i}", "π": r"$\pi$", "²": r"$^2$", "–": "--", "—": "---", "’": "'", "‘": "`",
           "“": "``", "”": "''", "‐": "-", "‑": "-", "\u00a0": " ", "×": r"$\times$", "…": "..."}


def tex(s: str) -> str:
    out = []
    for ch in unicodedata.normalize("NFC", s or ""):
        if ch in SPECIAL:
            out.append(SPECIAL[ch])
        elif ord(ch) < 128:
            out.append({"&": r"\&", "%": r"\%", "_": r"\_", "#": r"\#", "$": r"\$", "{": "", "}": "", "~": " ", "^": "", "\\": ""}.get(ch, ch))
        else:
            d = unicodedata.normalize("NFD", ch)
            if len(d) == 2 and d[1] in ACCENTS and ord(d[0]) < 128:
                out.append("{\\" + ACCENTS[d[1]] + d[0] + "}")
            # anything else (e.g. CJK) is dropped
    return " ".join("".join(out).split())


def bibtex(key: str, m: dict) -> str:
    authors = " and ".join(f"{tex(f)}, {tex(g)}" if g else "{" + tex(f) + "}" for f, g in m["authors"]) or "{Anonymous}"
    title = tex(m["title"]).rstrip(". ")   # some sources store a trailing full stop
    f = {"author": authors, "title": "{" + title + "}", "year": str(m["year"])}
    if m["source"] == "arxiv":
        kind = "article"
        f["journal"] = m["container"]
    elif m["type"] == "journal-article":
        kind = "article"
        f["journal"] = tex(m["container"])
        f.update({k: m[k] for k in ("volume", "pages") if m[k]})
        if m["issue"]:
            f["number"] = m["issue"]
    elif m["type"] in ("proceedings-article",):
        kind = "inproceedings"
        f["booktitle"] = tex(m["container"])
        if m["pages"]:
            f["pages"] = m["pages"]
        if m["publisher"]:
            f["publisher"] = tex(m["publisher"])
    elif m["type"] in ("book-chapter", "reference-entry"):
        kind = "incollection"
        f["booktitle"] = tex(m["container"])
        if m["pages"]:
            f["pages"] = m["pages"]
        f["publisher"] = tex(m["publisher"])
    else:  # posted-content, report, ...
        kind = "misc"
        f["howpublished"] = tex(m["container"] or m["publisher"])
    if m["doi"]:
        f["doi"] = m["doi"]
    body = ",\n".join(f"  {k} = {{{v}}}" for k, v in f.items())
    return f"@{kind}{{{key},\n{body}\n}}\n"


def main() -> None:
    corpus = corpus_index()
    rows = [l.rstrip("\n").split("\t") for l in open(HERE / "key_papers.tsv", encoding="utf-8")
            if l.strip() and not l.startswith("#") and not l.startswith("key\t")]
    resolved, unresolved, report, bib = {}, [], [], []
    for key, year, title in rows:
        year = int(year)
        hit = find_in_corpus(title, corpus)
        tried = []
        meta = None
        # candidate identifiers in order of preference
        cands: list[tuple[str, str]] = []
        if hit and hit["doi"]:
            cands.append(("doi", hit["doi"]))
        cands.append(("crossref_search", ""))
        if hit and hit["arxiv_id"]:
            cands.append(("arxiv", hit["arxiv_id"]))
        cands.append(("arxiv_search", ""))
        for kind, ident in cands:
            if kind == "crossref_search":
                ident = crossref_search(title, year)
                kind = "doi"
            elif kind == "arxiv_search":
                ident = arxiv_search(title)
                kind = "arxiv"
            if not ident:
                continue
            m = crossref_by_doi(ident) if kind == "doi" else arxiv_by_id(ident)
            tried.append(f"{kind}:{ident}")
            if m and m["year"] and sim(title, m["title"]) >= MIN_SIM and abs(int(m["year"]) - year) <= 2 and m["authors"]:
                # rank: published Crossref record (0) > published venue via OpenAlex (1)
                #       > arXiv record (2) > preprint-server DOI such as SSRN (3)
                rank = 2 if m["source"] == "arxiv" else (3 if m["type"] == "posted-content" else 0)
                if meta is None or rank < meta["_rank"]:
                    meta = {**m, "_rank": rank}
                if rank == 0:
                    break
        if meta is None or meta["_rank"] > 0:
            m = openalex_lookup(title, year)
            tried.append("openalex_title")
            if m:
                meta = {**m, "_rank": 1}
        if not meta:
            unresolved.append(f"{key}\t{year}\t{title}\ttried={';'.join(tried)}")
            continue
        meta["rid"] = hit["rid"] if hit else ""
        meta["in_database_search"] = bool(hit)
        meta["abstract"] = hit["abstract"] if hit else ""
        resolved[key] = meta
        bib.append(bibtex(key, meta))
        report.append({"key": key, "asked_title": title, "verified_title": meta["title"], "similarity": round(sim(title, meta["title"]), 3),
                       "year_hint": year, "verified_year": meta["year"], "source": meta["source"],
                       "id": meta["doi"] or meta["arxiv_id"], "venue": meta["container"], "in_database_search": int(bool(hit))})
    (ROOT / "references.bib").write_text("% Generated by refs/resolve_refs.py from Crossref / arXiv metadata. Do not edit by hand.\n\n" + "\n".join(bib), encoding="utf-8")
    (HERE / "resolved.json").write_text(json.dumps(resolved, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / "unresolved.txt").write_text("\n".join(unresolved), encoding="utf-8")
    with open(HERE / "verification_report.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(report[0].keys()))
        w.writeheader()
        w.writerows(report)
    n_db = sum(r["in_database_search"] for r in report)
    print(f"resolved {len(resolved)}/{len(rows)} | from database search: {n_db} | other sources (snowballing): {len(resolved) - n_db}")
    print(f"sources: crossref={sum(r['source'] == 'crossref' for r in report)} arxiv={sum(r['source'] == 'arxiv' for r in report)}")
    print(f"share 2023-2026: {sum(int(r['verified_year']) >= 2023 for r in report) / len(report):.2%}")
    print(f"service failures during this run (not cached, rerun to retry): {len(FAILED_LOOKUPS)}")
    for f_ in FAILED_LOOKUPS[:5]:
        print("  " + f_)
    print("UNRESOLVED:")
    for u in unresolved:
        print("  " + u[:150])
    low = [r for r in report if r["similarity"] < 1.0 or r["verified_year"] != r["year_hint"] or r["source"] == "arxiv"]
    print(f"entries to eyeball: title not identical, year differs from hint, or arXiv-only ({len(low)}):")
    for r in low:
        print(f"  {r['key']}: {r['year_hint']}->{r['verified_year']} s={r['similarity']} {r['source'][:2]} | {r['verified_title'][:70]} | {r['venue'][:34]}")


if __name__ == "__main__":
    main()
