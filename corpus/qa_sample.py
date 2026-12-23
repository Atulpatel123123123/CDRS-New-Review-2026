"""Draw fixed-seed samples from screening.csv for a manual precision check of the rules."""
import random
import sys
from collections import Counter

import pandas as pd

from pathlib import Path

HERE = Path(__file__).resolve().parent
df = pd.read_csv(HERE / "screening.csv").fillna("")
rng = random.Random(7)
n = int(sys.argv[1]) if len(sys.argv) > 1 else 40


def show(label, sub, k):
    idx = rng.sample(list(sub.index), min(k, len(sub)))
    print(f"\n=== {label} (n={len(sub)}, showing {len(idx)})")
    for i in idx:
        r = sub.loc[i]
        print(f"{r.rid} {r.year} c={r.citations} pr={r.peer_reviewed} | {r.title[:105]} | {str(r.venue)[:38]}")


show("S3 not a research paper", df[df.stage1_reason.str.startswith("S3")], n // 2)
show("S4 off-topic", df[df.stage1_reason.str.startswith("S4")], n)
show("INCLUDED", df[df.stage2 == "include"], n)
show("Q2 old low-cited", df[df.stage2_reason.str.startswith("Q2")], n // 4)
inc = df[df.stage2 == "include"]
print("\n=== top venues among included")
for v, c in Counter(inc.venue).most_common(30):
    print(f"{c:4d}  {v[:80]}")
print("\n=== types among S3:", Counter(df[df.stage1_reason.str.startswith('S3')].types).most_common(12))
