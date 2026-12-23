"""Export every corpus-derived number used in the paper as LaTeX macros / table bodies.

Reads:  corpus/prisma_counts.json, review_summary.json, review_studies.csv,
        coding_summary.json (eligible records), fulltext_audit.json, refs/resolved.json
Writes: generated/numbers.tex          (\\newcommand macros, \\input by main.tex)
        generated/tab_audit_datasets.tex, tab_audit_protocol.tex (table bodies)
        corpus/citation_stream.json    (how cited works relate to the corpus)

Re-run after any change to the corpus so that text, tables and figures stay in sync.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GEN = ROOT / "generated"
GEN.mkdir(exist_ok=True)
csv.field_size_limit(10**9)

# cited works that are general background, not cross-domain recommendation studies
BACKGROUND = {
    "prisma", "kitchenham", "wohlin", "mf", "bpr", "ncf", "lightgcn", "sasrec", "bert4rec", "din",
    "crossstitch", "mmoe", "ple", "dann", "ddpm", "maml", "neg_transfer_cv", "pcgrad", "fedavg",
    "sv_dlrs", "sv_llmrec", "sv_llmera", "sv_transfer", "sv_gnnrec", "amazon18", "amazon14",
    "movielens", "tenrec", "kuairand", "amazon23", "sampled_metrics", "progress", "rigorous",
    "recbole", "leakage", "dataproc_survey", "p5", "tiger", "tallrec", "m6rec", "llmrank", "idvsmod",
}


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def num(n: int) -> str:
    return f"{n:,}".replace(",", "{,}")


def pct(a: int, b: int, digits: int = 0) -> str:
    return f"{100 * a / b:.{digits}f}\\%"


def main() -> None:
    P, C, A, S = (load(f) for f in ("prisma_counts.json", "coding_summary.json", "fulltext_audit.json", "review_summary.json"))
    resolved = json.loads((ROOT / "refs" / "resolved.json").read_text(encoding="utf-8"))
    studies = list(csv.DictReader(open(HERE / "review_studies.csv", encoding="utf-8")))
    import re
    cited = set()
    for p in list((ROOT / "sections").glob("*.tex")) + list(GEN.glob("tab_methods_*.tex")):
        for grp in re.findall(r"\\cite[tp]?\{([^}]*)\}", p.read_text(encoding="utf-8")):
            cited.update(k.strip() for k in grp.split(","))
    unknown = sorted(cited - set(resolved))
    if unknown:
        raise SystemExit(f"cited but not in the verified bibliography: {unknown}")
    reviewed = {r["key"] for r in studies}
    (HERE / "citation_stream.json").write_text(json.dumps({
        "cited_total": len(cited), "background": sorted(k for k in cited if k in BACKGROUND),
        "secondary": sorted(k for k in cited if k.startswith("sv_") and k not in BACKGROUND),
        "reviewed_from_databases": sorted(r["key"] for r in studies if r["found_by"] == "database search"),
        "reviewed_from_citation_searching": sorted(r["key"] for r in studies if r["found_by"] != "database search")},
        indent=1), encoding="utf-8")
    if len(cited) != len(reviewed) + sum(k in BACKGROUND or k.startswith("sv_") for k in cited):
        raise SystemExit("a cited study is missing in review_studies.csv: run corpus/review_set.py")

    se, qe = P["screen_excluded"], P["eligibility_excluded"]
    get = lambda d, prefix: sum(v for k, v in d.items() if k.startswith(prefix))
    n, na = S["n"], A["audited_fulltext"]
    leaf, branch, scn, con = S["leaf"], S["branch"], S["scenario"], S["concerns"]
    per_year = {int(k): v for k, v in S["per_year"].items()}
    elig_year = {int(k): v for k, v in C["per_year"].items()}
    m: dict[str, str] = {
        "nIdentified": num(P["identified_total"]),
        "nOpenAlex": num(P["identified_per_source"]["openalex"]),
        "nSemanticScholar": num(P["identified_per_source"]["s2"]),
        "nArxiv": num(P["identified_per_source"]["arxiv"]),
        "nCrossref": num(P["identified_per_source"]["crossref"]),
        "nDuplicates": num(P["duplicates_removed"]),
        "nScreened": num(P["screened"]),
        "nExclLanguage": num(get(se, "S2")),
        "nExclNonPaper": num(get(se, "S3")),
        "nExclOffTopic": num(get(se, "S4")),
        "nSecondary": num(get(se, "S5")),
        "nScreenExcluded": num(P["screen_excluded_total"]),
        "nAssessed": num(P["assessed_for_eligibility"]),
        "nExclPreprint": num(get(qe, "Q1")),
        "nExclLowCite": num(get(qe, "Q2")),
        "nEligExcluded": num(P["eligibility_excluded_total"]),
        "nEligible": num(S["eligible"]),
        "nNoDoi": num(S["eligible_without_doi"]),
        "nNotSelected": num(S["not_selected"]),
        "nNotReviewed": num(S["eligible_without_doi"] + S["not_selected"]),
        "nReviewedDB": num(S["from_databases"]),
        "nSnowball": num(S["from_citation_searching"]),
        "nReviewed": num(n),
        "pctCiteShare": pct(round(1e4 * S["citation_share"]), 10**4),
        "nTopFifty": num(S["of_top50_cited"]),
        "pctRecentEligible": pct(sum(v for y, v in elig_year.items() if y >= 2023), C["n"]),
        "pctMarketEligible": pct(C["scenario"].get("cross_market", 0), C["n"]),
        "nWithAbstract": num(S["n_with_abstract"]),
        "pctRecentReviewed": pct(sum(v for y, v in per_year.items() if y >= 2023), n),
        "nReviewedBeforeDeep": num(sum(v for y, v in per_year.items() if y <= 2015)),
        "nReviewedLastThree": num(sum(v for y, v in per_year.items() if y >= 2024)),
        "nCited": num(len(cited)),
        "nCitedOther": num(len(cited) - n),
        "nAuditCandidates": num(A["candidates_with_arxiv_id"]),
        "nAudited": num(na),
        "pctAudited": pct(na, n),
    }
    for k, name in [("classical", "Classical"), ("deep", "Deep"), ("scenario", "Scenario"), ("llm", "Llm"), ("trust", "Trust")]:
        m[f"nFam{name}"], m[f"pctFam{name}"] = num(branch[k]), pct(branch[k], n)
    names = ["Early", "Latent", "Cluster", "Side", "Selective", "Mapping", "SharedDeep", "Graph", "Adversarial", "Disentangled",
             "Generative", "Causal", "Sequential", "Multi", "Market", "Rone", "Rtwo", "Rthree", "Rfour", "Dp", "Federated", "Security"]
    for (k, v), name in zip(leaf.items(), names, strict=True):
        m[f"nFam{name}"], m[f"pctFam{name}"] = num(v), pct(v, n)
    for k, name in [("cold_start", "ColdStart"), ("multi_domain", "MultiDomain"), ("sequential", "Sequential"),
                    ("non_overlap", "NonOverlap"), ("partial_overlap", "PartialOverlap"), ("dual_target", "DualTarget"),
                    ("ctr", "Ctr"), ("cross_market", "CrossMarket"), ("multimodal", "Multimodal"), ("industrial", "Industrial")]:
        m[f"nScn{name}"], m[f"pctScn{name}"] = num(scn.get(k, 0)), pct(scn.get(k, 0), n)
    for k, name in [("privacy", "Privacy"), ("fairness", "Fairness"), ("robustness", "Robustness"),
                    ("explainability", "Explain"), ("negative_transfer", "NegTransfer")]:
        m[f"nCon{name}"], m[f"pctCon{name}"] = num(con.get(k, 0)), pct(con.get(k, 0), n)
    for k, name in [("Amazon", "Amazon"), ("Douban", "Douban"), ("MovieLens", "MovieLens"), ("Company data", "Proprietary"),
                    ("HVIDEO", "Hvideo"), ("Tenrec", "Tenrec"), ("XMarket", "Xmarket"), ("Kuaishou", "Kuaishou"),
                    ("Alibaba family", "Alibaba")]:
        m[f"nAud{name}"], m[f"pctAud{name}"] = num(A["datasets"].get(k, 0)), pct(A["datasets"].get(k, 0), na)
    for k, name in [("NDCG", "Ndcg"), ("HR/Hit@K", "Hr"), ("MRR", "Mrr"), ("Recall", "Recall"), ("AUC", "Auc"),
                    ("RMSE", "Rmse"), ("MAE", "Mae"), ("Beyond-accuracy", "Beyond")]:
        m[f"nAud{name}"], m[f"pctAud{name}"] = num(A["metrics"].get(k, 0)), pct(A["metrics"].get(k, 0), na)
    for k, name in [("Link to own code", "Code"), ("Significance test", "Signif"), ("Repeated runs or folds", "Seeds"),
                    ("Sampled negatives in the test", "Sampled"), ("Full ranking", "FullRank"), ("Leave-one-out split", "Loo"),
                    ("Own online A/B test", "Online"), ("Efficiency measured", "Efficiency"), ("Time-ordered split", "Temporal"),
                    ("Hyper-parameter search", "Hpo"), ("Minimum-activity filter", "Kcore"),
                    ("Ratio split without time order", "RandomSplit"), ("Cold-start user split", "ColdSplit")]:
        m[f"nAud{name}"], m[f"pctAud{name}"] = num(A["protocol"][k]), pct(A["protocol"][k], na)
    for k, name in [("Single-domain model", "SingleDomain"), ("Several overlap levels", "OverlapRatios"),
                    ("Shared users only", "SharedOnly")]:
        m[f"nAud{name}"], m[f"pctAud{name}"] = num(A["transfer"][k]), pct(A["transfer"][k], na)
    ok = {r["key"] for r in csv.DictReader(open(HERE / "fulltext_audit.csv", encoding="utf-8")) if r["fulltext_ok"] == "1"}
    audited = [r for r in studies if r["key"] in ok]
    m["nAudLlm"] = num(sum(r["branch"] == "llm" for r in audited))
    m["nAudPrivacy"] = num(sum("privacy" in r["concerns"].split("|") or r["leaf"].startswith(("Restricted", "Federated")) for r in audited))
    for name, e in zip(("One", "Two", "Three"), A["by_era"]):
        m[f"nAudEra{name}"] = num(A["by_era"][e]["n"])
    nd = {int(k): v for k, v in A["n_public_dataset_families_per_paper"].items()}
    m["pctAudNoPublic"] = pct(nd.get(0, 0), na)
    m["pctAudOneFamily"] = pct(nd.get(1, 0), na)
    m["pctAudTwoPlus"] = pct(sum(v for k, v in nd.items() if k >= 2), na)
    m["pctCodeAbstract"] = pct(S["code_mentioned_in_abstract"], S["n_with_abstract"])

    lines = ["% Generated by corpus/export_numbers.py -- do not edit by hand."]
    lines += [f"\\newcommand{{\\{k}}}{{{v}}}" for k, v in m.items()]
    (GEN / "numbers.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # table bodies ------------------------------------------------------------
    def body(d: dict, top: int) -> str:
        return "\n".join(f"{k.replace('&', chr(92) + '&')} & {v} & {100 * v / na:.0f} \\\\" for k, v in list(d.items())[:top])

    (GEN / "tab_audit_datasets.tex").write_text(body(A["datasets"], 12) + "\n", encoding="utf-8")
    eras = A["by_era"]
    for part in ("metrics", "protocol", "transfer"):
        rows = []
        for k, v in A[part].items():
            cells = " & ".join(f"{100 * eras[e][part].get(k, 0) / max(1, eras[e]['n']):.0f}" for e in eras)
            rows.append(f"{k} & {v} & {100 * v / na:.0f} & {cells} \\\\")
        (GEN / f"tab_audit_{part}.tex").write_text("\n".join(rows) + "\n", encoding="utf-8")
    m["_eras"] = {e: eras[e]["n"] for e in eras}
    print(json.dumps(m, indent=0)[:6000])


if __name__ == "__main__":
    main()
