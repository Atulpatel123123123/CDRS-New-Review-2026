"""Generate the data-driven tables of the survey.

Inputs
  tables/methods.tsv          hand-written analytic columns (setting / what / how) for the compared methods
  refs/resolved.json          verified bibliographic metadata (year) for every cite key
  corpus/fulltext_audit.csv   full-text audit (data sets / metrics / code) of the open-access subset
  corpus/raw/*.json           raw search results with query metadata
  corpus/review_studies.csv   reviewed studies with taxonomy branch and leaf

Outputs (generated/)
  tab_methods_<name>.tex      longtables for classical / deep / scenario / llm / trust
  tab_search.tex              per-query, per-source record counts
  appendix_search.tex         exact query strings
  tab_family_era.tex          branch x period counts of the reviewed studies
"""
import csv
import json
import re
from collections import Counter, OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "generated"
GEN.mkdir(exist_ok=True)

R = json.loads((ROOT / "refs" / "resolved.json").read_text(encoding="utf-8"))
AUD = {r.get("key"): r for r in csv.DictReader((ROOT / "corpus" / "fulltext_audit.csv").open(encoding="utf-8"))
       if r.get("fulltext_ok") == "1"}

GROUPS = {
    "classical": [
        ("Early work and empirical studies",
         "berkovsky winoto cremonesi facebook_cd tango sparsity_overlap".split()),
        ("Shared latent factors and collective factorisation",
         "cmf cst tcf cdtf cdfm multi_domain_kdd app_crossplatform sahu_indep patel_sncs".split()),
        ("Cluster-level (codebook) transfer",
         "rmgm clfm talmud robust_tl nooverlap_myth mirbakhsh cdcf_time consistent_transfer".split()),
        ("Side information as a bridge",
         "tagcdcf metadata_mf enrich_tags social_transfer collab_rec sahu_profile".split()),
        ("Selective and active transfer",
         "selective_tl active_tl kernel_transfer".split()),
    ],
    "deep": [
        ("M1 Embedding mapping and bridge functions",
         "emcdr dcdcsr sscdr rcdfm catn tmcdr ptupcdr cdrnp mimnet jpedet udmcf silkroad etl itemset_map meta_adv dcdir insurance_hin".split()),
        ("M2 Shared and cross-connected networks",
         "mvdnn conet dtcdr ddtcdr dml gadtcdr contextual_inv cccfnet tmh acdn gadtcdr_unified dnn_ecommerce fashion_cd".split()),
        ("M3 Graph-based transfer",
         "ppgn bitgcf pcrec coast iihgcn anchor_link multilayer_graph app_mgnn chiasmal ckg_gat m2gnn progressive_align ftlgnn amazonkg ai_assistant".split()),
        ("M4 Adversarial and distribution alignment",
         "kanagawa darec recsysdan recguru gwcdr aft dadan ddan dual_adv domain_uncertainty obalign tckt".split()),
        ("M5 Disentanglement and contrastive learning",
         "disencdr cdrib ccdr unicdr vdea cfaa semi catart disco ddcdr sup_disent dida dr_mtcdr crossaug coherence_dis ucl_robust".split()),
        ("M6 Generative transfer",
         "savae dmcdr cdcdr diffmsr gmflow horizonrec".split()),
        ("M7 Causal inference and transfer control",
         "debias_cdr c2dr causal_ident cuttransfer transferability ctl_kdd autotransfer false_neg domain_gap aread causal_meta causal_ood cd2cdr".split()),
    ],
    "scenario": [
        ("Cross-domain sequential recommendation",
         "pinet psjnet dagcn mifn c2dsr tricdr man ddghm amid syncrec abxi cmvcdsr dream mgcl mimie rl_sa tiger_sa tl_cdsr hgn_cdsr hgtl image_fusion revisit_sa exhans partial_align".split()),
        ("Multi-domain and multi-scenario ranking",
         "star minet dasl hmoe m2m adasparse adin sassnet pepnet hamur m3oe mlora edda threemn hierrec d3 mmfi scenariowise".split()),
        ("Cross-market recommendation",
         "xmarket".split()),
    ],
    "llm": [
        ("R1 Transferable item representations",
         "unisrec vqrec recformer preprec zeroshot_kg".split()),
        ("R2 Pre-train, prompt and adapt",
         "peterrec plate mcrpl autoprompt_cdsr cgpt_prompt".split()),
        ("R3 Language model as encoder or knowledge source",
         "llmrec_agnostic unictr llm4msr llm4cdsr llmcdsr llmrecg".split()),
        ("R4 Language model as recommender, generator or agent",
         "llm4cdr llm_explain agentcfpp gencdr weaverec recgpt llm_bias".split()),
    ],
    "trust": [
        ("Restricted sharing and differential privacy",
         "natr pricdr dp_sparse ppgencdr distill_privacy wearables".split()),
        ("Federated cross-domain recommendation",
         "fedct fedcdr p2fcdr feddcsr fed_graph_tois fedgcdr p2dtr pfcr ffmsr fedctr fed_cocluster".split()),
        ("Security and fairness",
         "copyattack fair_nonoverlap fair_pathology copyattack_plus".split()),
    ],
}

CAPTIONS = {
    "classical": ("Classical (pre-deep-learning) cross-domain recommendation methods, grouped by the transfer "
                  "style of Section~\\ref{sec:classical}.", "tab:classical"),
    "deep": ("Comparison of deep cross-domain recommendation methods, grouped by the transfer mechanism "
             "of Section~\\ref{sec:deep}.", "tab:deep"),
    "scenario": ("Scenario-driven architectures: cross-domain sequential, multi-domain and multi-scenario, and "
                 "cross-market recommendation (Section~\\ref{sec:scenarios}).", "tab:scenario"),
    "llm": ("Pre-trained, language-model and foundation-model approaches, grouped by the role the model plays "
            "(Section~\\ref{sec:llm}).", "tab:llm"),
    "trust": ("Privacy-preserving, federated, secure and fair cross-domain recommendation "
              "(Section~\\ref{sec:trust}).", "tab:trust"),
}

LEGEND = ("\\emph{Setting}: ST single-target, DT dual-target, MT multi-target or multi-domain, CS cold-start "
          "users, Seq sequential; overlap needed: U users, I items, P partial overlap suffices, N none, n.s. not stated in the abstract, "
          "X side information acts as the bridge. \\emph{Evaluation} and \\emph{Code} come from the "
          "full-text audit of Section~\\ref{sec:method-audit} and are shown only for studies with an open "
          "full text (``--'' otherwise); they report what the text mentions; no experiment was repeated. "
          "\\emph{Code}: \\cmark~the text links the authors' own code, \\pmark~no such link was found.")

DS_SHORT = OrderedDict([("Amazon", "Amazon"), ("Douban", "Douban"), ("MovieLens", "MovieLens"), ("Netflix", "Netflix"),
                        ("HVIDEO", "HVIDEO"), ("Alibaba family", "Alibaba"), ("Tencent/WeChat", "Tencent"),
                        ("Kuaishou", "Kuaishou"), ("Meituan", "Meituan"), ("Tenrec", "Tenrec"), ("Yelp", "Yelp"),
                        ("Epinions", "Epinions"), ("XMarket", "XMarket"), ("Book-Crossing", "Book-Crossing"),
                        ("Company data", "company data")])
MT_SHORT = OrderedDict([("NDCG", "NDCG"), ("HR/Hit@K", "HR"), ("MRR", "MRR"), ("Recall", "Recall"), ("AUC", "AUC"),
                        ("LogLoss", "LogLoss"), ("RMSE", "RMSE"), ("MAE", "MAE"), ("Precision/MAP", "Prec."),
                        ("Beyond-accuracy", "beyond-acc.")])


def esc(s):
    return s.replace("&", "\\&").replace("%", "\\%").replace("#", "\\#")


def load_methods():
    out = {}
    for r in csv.reader((ROOT / "tables" / "methods.tsv").open(encoding="utf-8"), delimiter="\t"):
        if not r or r[0].startswith("#") or r[0] == "table":
            continue
        t, key, name, setting, what, how = r[:6]
        out[(t, key)] = dict(name=name, setting=setting, what=what, how=how)
    return out


def audit_cells(key):
    a = AUD.get(key)
    if not a:
        return "--", "--"
    ds = [DS_SHORT[d] for d in DS_SHORT if d in (a["datasets"] or "").split("|")]
    ms = [MT_SHORT[m] for m in MT_SHORT if m in (a["metrics"] or "").split("|")]
    ev = "; ".join(x for x in (", ".join(ds), ", ".join(ms)) if x) or "n/a"
    code = "\\cmark" if "Link to own code" in (a["protocol"] or "") else "\\pmark"
    return ev, code


def method_table(name, M):
    cap, lab = CAPTIONS[name]
    head = ("Method & Year & Setting & What is transferred & How (bridge and objective) & Evaluation & Code \\\\")
    L = ["% Generated by tables/make_tables.py -- do not edit by hand.",
         "\\begin{landscape}", "\\begingroup\\scriptsize\\setlength{\\tabcolsep}{3pt}",
         "\\renewcommand{\\arraystretch}{1.12}\\setlength{\\LTcapwidth}{\\linewidth}",
         "\\begin{longtable}{@{}L{2.7cm}cL{2.3cm}L{3.3cm}L{5.0cm}L{3.2cm}c@{}}",
         f"\\caption{{{cap} {LEGEND}}}\\label{{{lab}}}\\\\", "\\toprule", head, "\\midrule", "\\endfirsthead",
         f"\\multicolumn{{7}}{{@{{}}l}}{{\\emph{{Table~\\ref{{{lab}}} (continued)}}}}\\\\", "\\toprule", head,
         "\\midrule", "\\endhead", "\\midrule\\multicolumn{7}{r@{}}{\\emph{continued on next page}}\\\\", "\\endfoot",
         "\\bottomrule", "\\endlastfoot"]
    used, n_aud = set(), 0
    for gi, (title, keys) in enumerate(GROUPS[name]):
        if gi:
            L.append("\\addlinespace[2pt]")
        L.append(f"\\multicolumn{{7}}{{@{{}}l}}{{\\textbf{{{title}}}}}\\\\*")
        rows = []
        for k in keys:
            m = M.get((name, k))
            if m is None or k not in R:
                raise SystemExit(f"{name}: key {k} missing in methods.tsv or resolved.json")
            used.add(k)
            rows.append((int(R[k]["year"]), k, m))
        for year, k, m in rows:
            ev, code = audit_cells(k)
            n_aud += ev != "--"
            L.append(f"{m['name']}~\\cite{{{k}}} & {year} & {esc(m['setting'])} & {esc(m['what'])} & "
                     f"{esc(m['how'])} & {esc(ev)} & {code} \\\\")
    missing = {k for (t, k) in M if t == name} - used
    if missing:
        raise SystemExit(f"{name}: rows not placed in a group: {sorted(missing)}")
    L += ["\\end{longtable}", "\\endgroup", "\\end{landscape}"]
    (GEN / f"tab_methods_{name}.tex").write_text("\n".join(L) + "\n", encoding="utf-8")
    return len(used), n_aud


def search_tables():
    metas = {}
    for p in sorted((ROOT / "corpus" / "raw").glob("*_q*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        m = d.get("meta") if isinstance(d, dict) else None
        if m:
            metas[(m["source"], m["qid"])] = m
    srcs = ["openalex", "s2", "arxiv", "crossref"]
    qids = sorted({q for (_, q) in metas})
    rows, tot = [], Counter()
    for q in qids:
        ph = next(metas[(s, q)]["phrases"] for s in srcs if (s, q) in metas)
        label = " AND ".join(f"``{p}''" for p in ph)
        cells = []
        for s in srcs:
            n = metas.get((s, q), {}).get("n")
            tot[s] += n or 0
            cells.append(f"{n:,}".replace(",", "{,}") if n is not None else "--")
        rows.append(f"Q{int(q[1:])} & {label} & " + " & ".join(cells) + " \\\\")
    rows.append("\\midrule")
    rows.append("& \\textbf{Records identified} & " + " & ".join(f"\\textbf{{{tot[s]:,}}}".replace(",", "{,}") for s in srcs)
                + " \\\\")
    (GEN / "tab_search.tex").write_text("\n".join(rows) + "\n", encoding="utf-8")

    names = {"openalex": "OpenAlex (works endpoint, \\texttt{filter=})",
             "s2": "Semantic Scholar (bulk search endpoint, \\texttt{query=}, year 2008--2026)",
             "arxiv": "arXiv (API, \\texttt{search\\_query=}; year filter applied after retrieval)",
             "crossref": "Crossref (works endpoint, relevance order, first 2{,}000 records per query, kept only "
                         "when the title matches the cross-domain and recommendation patterns)"}
    L = []
    dates = sorted(m["retrieved"][:10] for m in metas.values())
    for s in srcs:
        L.append(f"\\paragraph{{{names[s]}}}")
        L.append("\\begin{itemize}[leftmargin=*,nosep]\\footnotesize")
        for q in qids:
            m = metas.get((s, q))
            if not m:
                continue
            qs = re.sub(r" \(top 2000.*\)$", "", m["query"])
            L.append(f"\\item[Q{int(q[1:])}] \\path|{qs}| [{m['n']}]")
        L.append("\\end{itemize}")
    (GEN / "appendix_search.tex").write_text("\n".join(L) + "\n", encoding="utf-8")
    return dates[0], dates[-1], dict(tot)


def family_era():
    rows = list(csv.DictReader((ROOT / "corpus" / "review_studies.csv").open(encoding="utf-8")))
    eras = [(2007, 2015), (2016, 2019), (2020, 2022), (2023, 2026)]
    heads = {"classical": "Classical transfer", "deep": "Deep transfer mechanisms", "scenario": "Scenario-driven architectures",
             "llm": "Pre-trained and language models", "trust": "Trustworthy CDR"}

    def line(label, ys, bold=False):
        cells = [str(sum(lo <= y <= hi for y in ys)) for lo, hi in eras] + [str(len(ys))]
        f = (lambda x: f"\\textbf{{{x}}}") if bold else (lambda x: x)
        return " & ".join(f(c) for c in [label] + cells) + " \\\\"

    L = []
    for b, gs in GROUPS.items():
        L.append(line(heads[b], [int(r["year"]) for r in rows if r["branch"] == b], True))
        L += [line("\\quad " + g, [int(r["year"]) for r in rows if r["leaf"] == g]) for g, _ in gs]
    L += ["\\midrule", line("All reviewed studies", [int(r["year"]) for r in rows], True)]
    (GEN / "tab_family_era.tex").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    M = load_methods()
    for name in GROUPS:
        n, na = method_table(name, M)
        print(f"{name:10s} rows={n:3d} with audit columns={na}")
    print("search:", search_tables())
    family_era()
