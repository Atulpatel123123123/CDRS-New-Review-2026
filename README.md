# What Is Actually Transferred in Cross-Domain Recommendation?

Data and scripts of the review article *What Is Actually Transferred in Cross-Domain Recommendation? A Systematic Critical Review of Mechanisms and Evidence*.

The search was run on 18 December 2026 on OpenAlex, Semantic Scholar, arXiv and Crossref. Of 12,588 records, 1,164 were eligible; 204 of them and 7 studies from citation searching were reviewed (211 studies).

## Contents

| Path | Content |
|---|---|
| `data/` | Data files D1-D7 of the supplementary material; start here |
| `corpus/raw/` | Raw results of each source and query, with retrieval time stamps |
| `corpus/` | Search, de-duplication, screening, eligibility, coding and full-text audit |
| `refs/` | Verification of the references against the record of each DOI |
| `tables/` | Description of each reviewed study (`methods.tsv`) and the table generator |
| `figures/` | Figures as PDF, their Python scripts and the editable draw.io files |
| `generated/` | Counts and table bodies written by the scripts |

## Running the scripts

Python 3 is needed; the figures need Matplotlib. Main steps, from this folder:

```
python corpus/build_corpus.py      # de-duplication, screening, eligibility
python corpus/code_corpus.py       # keyword codes
python figures/make_figures.py     # Figs. 4 and 17
```

- `corpus/search.py` and `refs/resolve_refs.py` query the online services again, so results can differ from the released ones.
- `corpus/review_set.py` and `corpus/export_numbers.py` also read the citations in the manuscript source, which is not part of this repository. Their outputs (`corpus/review_studies.csv`, `generated/`) are included.
- The full texts used by the audit are not redistributed; `corpus/fulltext_audit.py` retrieves them from arXiv.

## Sources and use of AI tools

Bibliographic metadata and abstracts come from OpenAlex, Semantic Scholar, arXiv and Crossref and remain subject to the terms of these services and of the publishers.

The scripts were written with Claude (Anthropic) as an assistant, which also labelled the passages of the full-text audit; the article describes this use.
