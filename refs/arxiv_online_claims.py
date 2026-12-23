"""Fetch arXiv abstracts by exact title and print the sentences that report deployment / online results.

Used to verify, against the authors' own abstract, every online figure quoted in the
industrial-practice table. Results are stored in refs/online_claims.json.
"""
import json
import re
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
R = json.loads((HERE / "resolved.json").read_text(encoding="utf-8"))
ATOM = {"a": "http://www.w3.org/2005/Atom"}
norm = lambda t: re.sub(r"[^a-z0-9]+", "", t.lower())
out_p = HERE / "online_claims.json"
out = json.loads(out_p.read_text(encoding="utf-8")) if out_p.exists() else {}
for k in sys.argv[1].split(","):
    title = R[k]["title"]
    if k not in out:
        q = re.sub(r"[^\w\s]", " ", title)
        r = requests.get("http://export.arxiv.org/api/query", params={"search_query": f'ti:"{q}"', "max_results": 5}, timeout=60)
        time.sleep(3.2)
        abstract = ""
        for e in ET.fromstring(r.text).findall("a:entry", ATOM):
            if norm(e.find("a:title", ATOM).text) == norm(title):
                abstract = " ".join(e.find("a:summary", ATOM).text.split())
                break
        out[k] = {"title": title, "arxiv_abstract": abstract}
        out_p.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    a = out[k]["arxiv_abstract"]
    sents = [s for s in re.split(r"(?<=[.!?])\s+", a) if re.search(r"online|a/b|\d\s?%|deployed|billion|million", s, re.I)]
    print(f"[{k}] " + (" ".join(sents)[:520] if a else "NO ARXIV ABSTRACT FOUND"))
