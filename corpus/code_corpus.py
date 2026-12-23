"""Rule-based coding of the included studies (title + abstract).

Produces corpus/coding_sheet.csv (one row per included study) and
corpus/coding_summary.json (aggregates used by the figures and tables).

The coding scheme mirrors the taxonomy axes of the paper:
  family      primary transfer mechanism / architecture family
  families    all matching families (multi-label)
  scenario    task settings and overlap conditions (multi-label)
  concerns    trustworthiness concerns (multi-label)
  datasets    dataset names mentioned in the abstract
  venue_short normalised venue
"""
from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
csv.field_size_limit(10**9)

# ordered: the first matching family becomes the primary family
FAMILIES: list[tuple[str, str]] = [
    ("llm", r"large language model|\bllms?\b|chatgpt|\bgpt-?\d|pre-?trained (?:language )?models?|foundation model|"
            r"prompt(?:ing|s|[\s-]tuning| learning|[\s-]enhanced|[\s-]based)?\b|semantic ids?\b|in-context|language model|"
            r"universal (?:sequence |item |user )?representation|generative recommendation"),
    ("generative", r"diffusion|variational|\bvaes?\b|generative model|score-based|flow matching|normalizing flow"),
    ("causal", r"causal|counterfactual|confound|debias|invariant (?:learning|preference|interest)|"
               r"out-of-distribution|selection bias|popularity bias"),
    ("meta", r"meta-?learning|meta-?network|\bmaml\b|few-shot|hypernetwork|learning to learn"),
    ("disentangled_contrastive", r"disentangl|contrastive|self-supervised|information bottleneck|"
                                 r"mutual information|domain-(?:shared|specific|invariant) (?:and|representation|feature|preference)"),
    ("adversarial", r"adversarial|domain adaptation|domain-invariant|discriminator|\bgans?\b|optimal transport|"
                    r"distribution alignment|gradient reversal"),
    ("graph", r"graph neural|\bgnns?\b|\bgcns?\b|graph convolution|heterogeneous graph|hypergraph|"
              r"knowledge graph|graph attention|bipartite graph|graph-based|graph learning|random walk"),
    ("mapping", r"embedding[\s-]and[\s-]mapping|mapping function|\bbridge\b|bridging|linear mapping|"
                r"cross-domain mapping|latent space mapping|\bemcdr\b|translation"),
    ("shared_deep", r"multi-?task|shared (?:bottom|embedding|representation|parameter)|cross-?stitch|"
                    r"mixture[\s-]of[\s-]experts|\bmmoe\b|\bple\b|star topology|gating|dual (?:transfer|learning)|"
                    r"neural|deep learning|deep (?:model|network)|attention|transformer|autoencoder|"
                    r"\bmlp\b|\brnn\b|\blstm\b|\bgru\b|embedding"),
    ("classical", r"matrix (?:tri-?)?factori[sz]ation|tensor|codebook|co-?clustering|collective|latent factor|"
                  r"probabilistic|bayesian|neighbo(?:u)?rhood|nearest neighbo|tag-based|\btags?\b|ontology|"
                  r"linked data|semantic web|knowledge-based|fuzzy|topic model|\blda\b|rating pattern|"
                  r"association rule|kernel|collaborative filtering"),
]
SCENARIOS: dict[str, str] = {
    "sequential": r"sequential|session-based|next-item|next item|sequence",
    "multi_domain": r"multi-?domain|multi-?scenario|multi-?target|multiple scenarios",   # and TITLE_ONLY
    "dual_target": r"dual-?target|bi-?directional|both domains|mutual(?:ly)? (?:improve|enhance|benefit)",
    "cold_start": r"cold[\s-]start|new users?|new items?|zero-shot|few-shot",
    "non_overlap": r"non-?overlap|without overlap|no overlap|overlap-free|disjoint (?:users|domains)|"
                   r"non-?overlapped|zero-shot",
    "partial_overlap": r"partial(?:ly)?[\s-]overlap|few overlap|limited overlap|sparse overlap|overlap ratio",
    "ctr": r"click[\s-]through|\bctr\b|conversion rate|\bcvr\b|advertis",
    "cross_market": r"cross-?market|cross-?country|cross-?lingual|cross-?region|cross-?city",
    "multimodal": r"multi-?modal|visual|image|textual (?:content|feature)|review text|reviews",
    # not general remarks ("recommender systems are widely deployed", "industrial recommender systems")
    "industrial": r"online a/b|a/b test|(?<!widely )deployed (?:\w+ ){0,3}(?:in|on)\b|\bproduction\b|"
                  r"industrial(?![- ](?:recommend|scale))|billion|online experiment",
}
# in an abstract "multiple domains" is mostly a general remark; in a title it names the setting
TITLE_ONLY: dict[str, str] = {"multi_domain": r"multiple domains"}
CONCERNS: dict[str, str] = {
    "privacy": r"privacy|federated|differential(?:ly)? priva|encrypt|secure",
    "fairness": r"fairness|\bfair\b|unfair|bias(?:es)?\b|debias",
    "robustness": r"robust|attack|poison|adversarial attack|noise|noisy|denois",
    "explainability": r"explainab|interpretab|explanation",
    "negative_transfer": r"negative transfer|negative knowledge|harmful transfer|seesaw|"
                         r"domain conflict|gradient conflict",
}
DATASETS: dict[str, str] = {
    "Amazon": r"\bamazon\b",
    "Douban": r"\bdouban\b",
    "MovieLens": r"movielens",
    "Netflix": r"\bnetflix\b",
    "Yelp": r"\byelp\b",
    "Tenrec": r"\btenrec\b",
    "Alibaba/Taobao/Tmall": r"\btaobao\b|\balibaba\b|\btmall\b|\baliexpress\b|\balipay\b|\bali-ccp\b",
    "Tencent/WeChat": r"\btencent\b|\bwechat\b",
    "Kuaishou/KuaiRand": r"kuaishou|kuairand|kuairec",
    "Book-Crossing": r"book-?crossing",
    "Last.fm": r"last\.?fm",
    "Epinions": r"epinions",
    "Meituan": r"meituan",
    "XMarket": r"xmarket",
    "HVIDEO": r"hvideo",
}
VENUES: list[tuple[str, str]] = [
    ("SIGIR", r"\bsigir\b|research and development in information retrieval"),
    ("CIKM", r"\bcikm\b|information (?:and|&) knowledge management"),
    ("KDD", r"\bsigkdd\b|\bkdd\b|knowledge discovery (?:and|&) data mining(?! \(pakdd)"),
    ("WWW", r"web conference|world wide web conference|\bwww\b"),
    ("RecSys", r"recommender systems|\brecsys\b"),
    ("WSDM", r"\bwsdm\b|web search and data mining"),
    ("AAAI", r"\baaai\b"),
    ("IJCAI", r"\bijcai\b|joint conference on artificial intelligence"),
    ("ICDE", r"\bicde\b|conference on data engineering"),
    ("ICDM", r"\bicdm\b|conference on data mining"),
    ("NeurIPS/ICML/ICLR", r"neural information processing|\bneurips\b|machine learning research|\bicml\b|\biclr\b|learning representations"),
    ("TOIS", r"transactions on information systems"),
    ("TKDE", r"transactions on knowledge and data engineering"),
    ("TKDD", r"transactions on knowledge discovery"),
    ("ESWA", r"expert systems with applications"),
    ("KBS", r"knowledge-based systems"),
    ("IEEE Access", r"ieee access"),
    ("Inf. Sci.", r"^information sciences"),
    ("Neurocomputing", r"neurocomputing"),
    ("IPM", r"information processing (?:and|&) management"),
    ("LNCS", r"lecture notes in computer science"),
    ("arXiv", r"arxiv"),
]


def compile_all(d):
    return {k: re.compile(v, re.I) for k, v in (d.items() if isinstance(d, dict) else d)}


FAM_RE = [(k, re.compile(v, re.I)) for k, v in FAMILIES]
SCN_RE, CON_RE, DS_RE = compile_all(SCENARIOS), compile_all(CONCERNS), compile_all(DATASETS)
TITLE_RE = compile_all(TITLE_ONLY)
VEN_RE = [(k, re.compile(v, re.I)) for k, v in VENUES]
CODE_RE = re.compile(r"github\.com|gitee\.com|code (?:is|are|will be) (?:publicly )?(?:available|released)|"
                     r"open-?source|source code", re.I)


def venue_short(v: str) -> str:
    for k, rx in VEN_RE:
        if rx.search(v or ""):
            return k
    return "Other"


def code_one(r: dict) -> dict:
    text = f"{r['title']}. {r['abstract']}"
    fams = [k for k, rx in FAM_RE if rx.search(text)]
    # title evidence outranks abstract evidence for the primary family
    title_fams = [k for k, rx in FAM_RE if rx.search(r["title"])]
    specific = [f for f in title_fams if f not in ("shared_deep", "classical")]
    primary = (specific or [f for f in fams if f not in ("shared_deep", "classical")] or fams or ["unspecified"])[0]
    # before 2016 a study is classical unless it explicitly uses neural models
    if int(r["year"]) <= 2015 and not re.search(r"neural|deep learning|deep (?:model|network)", text, re.I):
        primary = "classical"
    elif primary == "unspecified" and int(r["year"]) <= 2016:
        primary = "classical"
    return {
        "family": primary,
        "families": "|".join(fams),
        "scenario": "|".join(k for k, rx in SCN_RE.items()
                             if rx.search(text) or (k in TITLE_RE and TITLE_RE[k].search(r["title"]))),
        "concerns": "|".join(k for k, rx in CON_RE.items() if rx.search(text)),
        "datasets_in_abstract": "|".join(k for k, rx in DS_RE.items() if rx.search(r["abstract"])),
        "code_mentioned": int(bool(CODE_RE.search(r["abstract"]))),
        "venue_short": venue_short(r["venue"]),
        "has_abstract": int(bool(r["abstract"])),
    }


def main() -> None:
    rows = list(csv.DictReader(open(HERE / "included.csv", encoding="utf-8")))
    out = []
    for r in rows:
        out.append({**{k: r[k] for k in ("rid", "title", "year", "venue", "peer_reviewed", "citations", "doi", "arxiv_id")}, **code_one(r)})
    cols = list(out[0].keys())
    with open(HERE / "coding_sheet.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(out)

    def multi(col):
        c = Counter()
        for r in out:
            c.update(x for x in r[col].split("|") if x)
        return dict(c.most_common())

    fam_year = defaultdict(Counter)
    for r in out:
        fam_year[int(r["year"])][r["family"]] += 1
    scn_year = defaultdict(Counter)
    for r in out:
        scn_year[int(r["year"])].update(x for x in r["scenario"].split("|") if x)
    n = len(out)
    with_abs = [r for r in out if r["has_abstract"] == 1]
    summary = {
        "n": n,
        "n_with_abstract": len(with_abs),
        "family_primary": dict(Counter(r["family"] for r in out).most_common()),
        "family_multilabel": multi("families"),
        "scenario": multi("scenario"),
        "concerns": multi("concerns"),
        "datasets_in_abstract": multi("datasets_in_abstract"),
        "venue_short": dict(Counter(r["venue_short"] for r in out).most_common()),
        "code_mentioned_in_abstract": sum(r["code_mentioned"] for r in out),
        "family_by_year": {y: dict(c) for y, c in sorted(fam_year.items())},
        "scenario_by_year": {y: dict(c) for y, c in sorted(scn_year.items())},
        "per_year": dict(sorted(Counter(int(r["year"]) for r in out).items())),
        "share_2023_2026": round(sum(1 for r in out if int(r["year"]) >= 2023) / n, 4),
    }
    (HERE / "coding_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    for k in ("n", "n_with_abstract", "family_primary", "scenario", "concerns", "datasets_in_abstract", "venue_short", "code_mentioned_in_abstract", "share_2023_2026"):
        print(k, "=", summary[k])


if __name__ == "__main__":
    main()
