"""Merge raw search results, de-duplicate, screen, and apply eligibility rules.

Outputs (all in corpus/):
  dedup.csv          one row per unique record after de-duplication
  screening.csv      every unique record with its screening / eligibility decision
  included.csv       records that pass both stages (primary studies)
  surveys.csv        secondary studies set aside for the related-surveys comparison
  prisma_counts.json every number shown in the PRISMA flow diagram

All rules are deterministic, so the counts are reproducible from corpus/raw/.
"""
from __future__ import annotations

import csv
import html
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
CURRENT_YEAR = 2026

PREPRINT_VENUES = re.compile(
    r"arxiv|corr\b|research square|ssrn|techrxiv|preprints|biorxiv|medrxiv|openreview|zenodo|hal \(|"
    r"authorea|figshare|osf|qeios|doaj|pubmed|europe pmc|scholarworks|repository|digital library of",
    re.I,
)


# --------------------------------------------------------------------------- normalisation
def norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (t or "").lower())


def clean(s) -> str:
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    return " ".join(s.split())


def norm_doi(d: str) -> str:
    d = (d or "").strip().lower()
    d = re.sub(r"^https?://(dx\.)?doi\.org/", "", d)
    return d


def arxiv_from_doi(d: str) -> str:
    m = re.match(r"10\.48550/arxiv\.(.+)$", d)
    return m.group(1) if m else ""


def from_openalex(r: dict) -> dict:
    inv = r.get("abstract_inverted_index") or {}
    words = sorted(((p, w) for w, ps in inv.items() for p in ps))
    loc = r.get("primary_location") or {}
    src = loc.get("source") or {}
    arx = ""
    for l in r.get("locations") or []:
        m = re.search(r"arxiv\.org/(?:abs|pdf)/([\w.\-/]+?)(?:v\d+)?(?:\.pdf)?$", (l or {}).get("landing_page_url") or "")
        if m:
            arx = m.group(1)
            break
    doi = norm_doi(r.get("doi"))
    return {
        "doi": "" if arxiv_from_doi(doi) else doi,
        "arxiv_id": arx or arxiv_from_doi(doi),
        "title": clean(r.get("title")),
        "year": r.get("publication_year"),
        "venue": clean(src.get("display_name")),
        "type": r.get("type") or "",
        "language": r.get("language") or "",
        "authors": [a["author"]["display_name"] for a in (r.get("authorships") or []) if a.get("author")],
        "abstract": clean(" ".join(w for _, w in words)),
        "citations": r.get("cited_by_count") or 0,
        "volume": (r.get("biblio") or {}).get("volume") or "",
        "issue": (r.get("biblio") or {}).get("issue") or "",
        "pages": "--".join(x for x in [(r.get("biblio") or {}).get("first_page"), (r.get("biblio") or {}).get("last_page")] if x),
        "ids": {"openalex": r.get("id", "").rsplit("/", 1)[-1]},
    }


def from_s2(r: dict) -> dict:
    ext = r.get("externalIds") or {}
    doi = norm_doi(ext.get("DOI"))
    types = r.get("publicationTypes") or []
    j = r.get("journal") or {}
    return {
        "doi": "" if arxiv_from_doi(doi) else doi,
        "arxiv_id": ext.get("ArXiv") or arxiv_from_doi(doi),
        "title": clean(r.get("title")),
        "year": r.get("year"),
        "venue": clean((r.get("publicationVenue") or {}).get("name") or r.get("venue")),
        "type": "review" if "Review" in types else ("article" if types else ""),
        "language": "",
        "authors": [a.get("name", "") for a in (r.get("authors") or [])],
        "abstract": clean(r.get("abstract")),
        "citations": r.get("citationCount") or 0,
        "volume": j.get("volume") or "",
        "issue": "",
        "pages": (j.get("pages") or "").replace(" ", ""),
        "ids": {"s2": r.get("paperId", ""), "dblp": ext.get("DBLP", "")},
    }


def from_arxiv(r: dict) -> dict:
    return {
        "doi": norm_doi(r.get("doi")),
        "arxiv_id": r["arxiv_id"],
        "title": clean(r["title"]),
        "year": int(r["published"][:4]),
        "venue": "arXiv",
        "type": "preprint",
        "language": "en",
        "authors": r.get("authors") or [],
        "abstract": clean(r["abstract"]),
        "citations": 0,
        "volume": "",
        "issue": "",
        "pages": "",
        "ids": {"arxiv_journal_ref": r.get("journal_ref", ""), "arxiv_comment": r.get("comment", "")},
    }


def from_crossref(r: dict) -> dict:
    dp = ((r.get("issued") or {}).get("date-parts") or [[None]])[0]
    return {
        "doi": norm_doi(r.get("DOI")),
        "arxiv_id": "",
        "title": clean(" ".join(r.get("title") or [])),
        "year": dp[0] if dp else None,
        "venue": clean(" ".join((r.get("container-title") or [])[:1])),
        "type": {"journal-article": "article", "proceedings-article": "article"}.get(r.get("type"), r.get("type") or ""),
        "language": "",
        "authors": [" ".join(x for x in [a.get("given"), a.get("family")] if x) for a in (r.get("author") or [])],
        "abstract": clean(r.get("abstract")),
        "citations": r.get("is-referenced-by-count") or 0,
        "volume": r.get("volume") or "",
        "issue": r.get("issue") or "",
        "pages": (r.get("page") or "").replace("-", "--"),
        "ids": {"crossref_type": r.get("type", "")},
    }


PARSERS = {"openalex": from_openalex, "s2": from_s2, "arxiv": from_arxiv, "crossref": from_crossref}
PRIORITY = {"crossref": 0, "openalex": 1, "s2": 2, "arxiv": 3}


# --------------------------------------------------------------------------- load + dedup
def load() -> tuple[list[dict], dict]:
    rows, per_source = [], Counter()
    for p in sorted(RAW.glob("*.json")):
        src, qid = p.stem.split("_", 1)
        if src not in PARSERS:
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        for r in data["records"]:
            try:
                rec = PARSERS[src](r)
            except Exception:  # malformed record
                continue
            if not rec["title"]:
                continue
            rec["source"], rec["qid"] = src, qid
            rows.append(rec)
            per_source[src] += 1
    return rows, dict(per_source)


class UF:
    def __init__(self):
        self.p = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def dedup(rows: list[dict]) -> list[dict]:
    uf = UF()
    for i, r in enumerate(rows):
        node = ("row", i)
        if r["doi"]:
            uf.union(node, ("doi", r["doi"]))
        if r["arxiv_id"]:
            uf.union(node, ("arx", r["arxiv_id"].lower()))
        nt = norm_title(r["title"])
        if len(nt) >= 25:
            uf.union(node, ("ttl", nt))
        uf.find(node)
    groups = defaultdict(list)
    for i, r in enumerate(rows):
        groups[uf.find(("row", i))].append(r)

    merged = []
    for g in groups.values():
        g.sort(key=lambda r: PRIORITY[r["source"]])
        pub = [r for r in g if r["venue"] and not PREPRINT_VENUES.search(r["venue"])]
        best = pub[0] if pub else g[0]
        years = [r["year"] for r in pub if r["year"]] or [r["year"] for r in g if r["year"]]
        ids = {}
        for r in g:
            ids.update({k: v for k, v in r["ids"].items() if v})
        types = {r["type"] for r in g if r["type"]}
        merged.append(
            {
                "title": best["title"],
                "year": min(years) if years else "",
                "venue": best["venue"] if pub else (g[0]["venue"] or "arXiv"),
                "peer_reviewed": int(bool(pub)),
                "doi": next((r["doi"] for r in pub if r["doi"]), next((r["doi"] for r in g if r["doi"]), "")),
                "arxiv_id": next((r["arxiv_id"] for r in g if r["arxiv_id"]), ""),
                "authors": "; ".join(max((r["authors"] for r in g), key=len)),
                "abstract": max((r["abstract"] for r in g), key=len),
                "citations": max(r["citations"] for r in g),
                "language": next((r["language"] for r in g if r["language"]), ""),
                "types": "|".join(sorted(types)),
                "volume": next((r["volume"] for r in g if r["volume"]), ""),
                "issue": next((r["issue"] for r in g if r["issue"]), ""),
                "pages": next((r["pages"] for r in g if r["pages"]), ""),
                "sources": "|".join(sorted({r["source"] for r in g})),
                "qids": "|".join(sorted({r["qid"] for r in g})),
                "openalex_id": ids.get("openalex", ""),
                "s2_id": ids.get("s2", ""),
                "dblp_key": ids.get("dblp", ""),
                "n_raw": len(g),
                "n_titles": len({norm_title(r["title"]) for r in g}),
            }
        )
    merged.sort(key=lambda r: (-(r["citations"] or 0), r["title"]))
    for i, r in enumerate(merged, 1):
        r["rid"] = f"R{i:05d}"
    return merged


# --------------------------------------------------------------------------- screening rules
DOM = re.compile(
    r"cross[\s-]?domains?\b|multi[\s-]?domains?\b|multiple domains|cross[\s-]?market|multi[\s-]?market|"
    r"multi[\s-]?scenario|cross[\s-]?platform|cross[\s-]?system|cross[\s-]?site|cross[\s-]?network|"
    r"source domains?\b|target domains?\b|auxiliary domains?\b|transfer learning|knowledge transfer|"
    r"multi[\s-]?behavior cross|inter[\s-]domain",
    re.I,
)
# title-level recommender term
REC = re.compile(
    r"recommendation|recommender|recommending|collaborative filtering|click[\s-]through|\bctr\b|"
    r"rating prediction|matrix factori[sz]ation",
    re.I,
)
# abstract-level terms that only occur in recommender-system research (the bare verb
# "recommend" is deliberately absent: it appears in policy and medical abstracts)
RS_CONTEXT = re.compile(
    r"recommender|recommendation (?:system|model|method|algorithm|task|performance|accuracy|scenario|quality)|"
    r"collaborative filtering|user[\s-]item|cold[\s-]start|click[\s-]through|\bctr\b|data sparsity|"
    r"implicit feedback|rating prediction|matrix factori[sz]ation|sequential recommendation|"
    r"cross[\s-]domain recommendation|multi[\s-]domain recommendation|top-[nk] recommendation",
    re.I,
)
PAPER_TYPES = {"article", "preprint", "conference-paper", "proceedings-article", "book-chapter", "review", "journal-article"}
# "review" alone is ambiguous in this field (review-based recommenders use review text),
# so only explicit literature-review phrasings count as secondary studies.
SECONDARY = re.compile(
    r"\bsurvey\b|\boverview\b|\btutorial\b|systematic mapping|literature study|"
    r"\b(?:systematic|literature|comprehensive|critical|scoping|brief|a|state[\s-]of[\s-]the[\s-]art) review\b|"
    r"\breview of\b|:\s*(?:a )?review\b(?![\s-](?:aware|based|text|driven|enhanced))|\breview$|"
    r"\bperspectives?\b.*\bchallenges\b",
    re.I,
)
NONPAPER_TITLE = re.compile(
    r"^(proceedings of|front ?matter|preface|editorial|correction to|corrigendum|erratum|retract|"
    r"withdrawn|table of contents|workshop on|.*\bworkshop summary\b|keynote|session details|"
    r"guest editorial|author index|message from)",
    re.I,
)
NON_REC_CONTEXT = re.compile(
    r"sentiment classification|image retrieval|person re-identification|object detection|"
    r"semantic segmentation|speech recognition|fault diagnosis|named entity|machine translation",
    re.I,
)


def load_overrides() -> list[tuple[re.Pattern, str]]:
    """Manual corrections of the rule-based decision, keyed by a title regex (documented in the CSV)."""
    p = HERE / "manual_overrides.csv"
    if not p.exists():
        return []
    out = []
    for row in csv.DictReader(open(p, encoding="utf-8")):
        out.append((re.compile(row["rid_title_regex"].replace("\\,", ","), re.I), row["decision"]))
    return out


OVERRIDES = load_overrides()


def screen(r: dict) -> tuple[str, str]:
    """Return (decision, reason). Stage 1 = title/abstract screening."""
    title, abstract = r["title"], r["abstract"]
    for rx_, decision in OVERRIDES:
        if rx_.search(title):
            if decision == "secondary":
                return "secondary", "S5 secondary study (kept for survey comparison)"
            if decision == "pass":
                return "pass", ""
            return "exclude", "S4 not about cross-domain recommendation"
    y = r["year"]
    if not y or not (2008 <= int(y) <= CURRENT_YEAR):
        return "exclude", "S1 outside 2008-2026"
    ascii_ratio = sum(c.isascii() for c in title) / max(1, len(title))
    if (r["language"] and r["language"] != "en") or ascii_ratio < 0.85:
        return "exclude", "S2 not English"
    types = {t for t in r["types"].split("|") if t}
    # a record is a non-paper only if none of its merged type labels is a paper type
    if NONPAPER_TITLE.search(title) or (types and not (types & PAPER_TYPES)):
        return "exclude", "S3 not a research paper"
    dom_t, rec_t = bool(DOM.search(title)), bool(REC.search(title))
    dom_a, rs_a = len(DOM.findall(abstract)), len(RS_CONTEXT.findall(abstract))
    if abstract:
        on_topic = (
            (dom_t and rec_t and rs_a >= 1)      # both terms in title, RS vocabulary in abstract
            or (dom_t and rs_a >= 2)             # domain term in title, RS paper by abstract
            or (rec_t and dom_a >= 2 and rs_a >= 1)  # RS title, cross-domain abstract
            or (dom_a >= 2 and rs_a >= 3)        # both only in abstract, but repeatedly
        )
    else:
        on_topic = dom_t and rec_t               # title-only records need both terms in the title
    if on_topic and NON_REC_CONTEXT.search(title) and not rec_t:
        on_topic = False
    if not on_topic:
        return "exclude", "S4 not about cross-domain recommendation"
    if SECONDARY.search(title):
        return "secondary", "S5 secondary study (kept for survey comparison)"
    return "pass", ""


def load_published() -> dict[str, dict]:
    """Peer-reviewed versions of records that the four sources returned only as preprints.

    Found by an exact normalised-title search in Crossref (corpus/find_published.py); the record then
    takes the venue, DOI and year of the published version before E4/E5 are applied.
    """
    p = HERE / "published_versions.csv"
    if not p.exists():
        return {}
    return {norm_title(r["title"]): r for r in csv.DictReader(open(p, encoding="utf-8"))}


PREPRINT_MIN_CITES = 10
OLD_PAPER_MIN_CITES = 5  # applies to peer-reviewed records published <= CURRENT_YEAR - 3


def eligible(r: dict) -> tuple[str, str]:
    """Stage 2 = eligibility / quality rules on bibliographic metadata."""
    c, y = int(r["citations"] or 0), int(r["year"])
    if not r["peer_reviewed"] and c < PREPRINT_MIN_CITES:
        return "exclude", f"Q1 preprint with fewer than {PREPRINT_MIN_CITES} citations"
    if r["peer_reviewed"] and y <= CURRENT_YEAR - 3 and c < OLD_PAPER_MIN_CITES:
        return "exclude", f"Q2 published <= {CURRENT_YEAR - 3} with fewer than {OLD_PAPER_MIN_CITES} citations"
    if len(norm_title(r["title"])) < 15:
        return "exclude", "Q3 insufficient metadata"
    return "include", ""


FIELDS = [
    "rid", "title", "year", "venue", "peer_reviewed", "citations", "doi", "arxiv_id", "authors",
    "types", "language", "sources", "qids", "volume", "issue", "pages", "openalex_id", "s2_id",
    "dblp_key", "abstract",
]


def write(name: str, rows: list[dict], extra: list[str] = ()) -> None:
    with open(HERE / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=[*FIELDS[:-1], *extra, "abstract"], extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    rows, per_source = load()
    merged = dedup(rows)
    write("dedup.csv", merged)

    published = load_published()
    for r in merged:
        v = published.get(norm_title(r["title"]))
        if v and not r["peer_reviewed"]:
            r.update(peer_reviewed=1, venue=v["venue"], doi=v["doi"], year=int(v["year"]),
                     pages=v["pages"] or r["pages"], citations=max(int(r["citations"] or 0), int(v["citations"] or 0)))

    s_reason, q_reason = Counter(), Counter()
    included, surveys = [], []
    for r in merged:
        d, why = screen(r)
        r["stage1"], r["stage1_reason"] = d, why
        r["stage2"], r["stage2_reason"] = "", ""
        if d == "exclude":
            s_reason[why] += 1
        elif d == "secondary":
            s_reason[why] += 1
            surveys.append(r)
        else:
            d2, why2 = eligible(r)
            r["stage2"], r["stage2_reason"] = d2, why2
            if d2 == "include":
                included.append(r)
            else:
                q_reason[why2] += 1
    extra = ["stage1", "stage1_reason", "stage2", "stage2_reason"]
    write("screening.csv", merged, extra)
    write("included.csv", included, extra)
    write("surveys.csv", surveys, extra)

    counts = {
        "identified_total": len(rows),
        "identified_per_source": per_source,
        "duplicates_removed": len(rows) - len(merged),
        "screened": len(merged),
        "screen_excluded": dict(s_reason),
        "screen_excluded_total": sum(s_reason.values()),
        "assessed_for_eligibility": len(merged) - sum(s_reason.values()),
        "eligibility_excluded": dict(q_reason),
        "eligibility_excluded_total": sum(q_reason.values()),
        "included_from_databases": len(included),
        "secondary_studies": len(surveys),
        "included_per_year": dict(sorted(Counter(int(r["year"]) for r in included).items())),
        "included_peer_reviewed": sum(r["peer_reviewed"] for r in included),
        "included_with_abstract": sum(bool(r["abstract"]) for r in included),
        "included_with_arxiv": sum(bool(r["arxiv_id"]) for r in included),
    }
    (HERE / "prisma_counts.json").write_text(json.dumps(counts, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in counts.items() if k != "included_per_year"}, indent=1))
    # de-duplication sanity check: groups that merged several distinct titles
    odd = sorted(merged, key=lambda r: -r["n_titles"])[:6]
    print("merge groups with most distinct titles:", [(r["n_titles"], r["n_raw"], r["title"][:60]) for r in odd])


if __name__ == "__main__":
    main()
