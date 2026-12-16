#!/usr/bin/env python3
"""Deterministic synthetic bulk RNA-seq dataset for rna-de-enrichment.

30 genes x 12 samples (6 control, 6 disease). Eight inflammatory genes are
up-regulated ~3x and five cell-cycle genes down-regulated ~0.4x in disease;
the rest are unchanged. Counts include lognormal per-sample noise.
"""
import csv, json, math, random
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
ASSETS.mkdir(exist_ok=True)

GENES = [
    "IL6","TNF","IL1B","CXCL8","CXCL10","STAT1","IRF7","NFKB1","RELA","JAK2",
    "CDK1","CCNB1","CCNB2","TOP2A","MKI67","PCNA","BUB1","AURKA",
    "TP53","CDKN1A","MDM2","BAX","BBC3","GADD45A","FAS",
    "GAPDH","ACTB","PPIA","B2M","RPLP0",
]
UP = {"IL6":4.8,"TNF":4.6,"IL1B":4.4,"CXCL8":5.2,"CXCL10":4.9,"STAT1":4.3,"IRF7":4.5,"NFKB1":4.1}
DOWN = {"CDK1":0.24,"CCNB1":0.22,"TOP2A":0.27,"MKI67":0.25,"PCNA":0.30}
HOUSE = {"GAPDH","ACTB","PPIA","B2M","RPLP0"}
PATHWAYS = {
    "Inflammatory signaling": ["IL6","TNF","IL1B","CXCL8","CXCL10","STAT1","IRF7","NFKB1","RELA","JAK2"],
    "Cell cycle": ["CDK1","CCNB1","CCNB2","TOP2A","MKI67","PCNA","BUB1","AURKA"],
    "p53 pathway": ["TP53","CDKN1A","MDM2","BAX","BBC3","GADD45A","FAS"],
    "Housekeeping": ["GAPDH","ACTB","PPIA","B2M","RPLP0"],
}

random.seed(20261216)
samples = [f"C{i}" for i in range(1, 7)] + [f"D{i}" for i in range(1, 7)]
base = {}
for g in GENES:
    if g in HOUSE:
        base[g] = random.uniform(900, 1500)
    else:
        base[g] = random.uniform(120, 500)

cols = ["gene"] + samples
rows = []
for g in GENES:
    row = {"gene": g}
    for s in samples:
        disease = s.startswith("D")
        fc = UP.get(g, 1.0) if disease else 1.0
        if disease:
            fc = DOWN.get(g, fc)
        # per-sample library-size factor and gene-level noise
        lib = math.exp(random.gauss(0, 0.05))
        val = base[g] * fc * lib * math.exp(random.gauss(0, 0.07))
        row[s] = str(max(1, int(round(val))))
    rows.append(row)

with open(ASSETS / "counts.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(rows)
with open(ASSETS / "samples.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["sample", "group"])
    for s in samples:
        w.writerow([s, "disease" if s.startswith("D") else "control"])
(ASSETS / "pathways.json").write_text(json.dumps(PATHWAYS, indent=2) + "\n", encoding="utf-8")
print("wrote", ASSETS)
