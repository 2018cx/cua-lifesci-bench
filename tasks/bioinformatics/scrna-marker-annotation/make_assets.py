#!/usr/bin/env python3
"""Deterministic synthetic single-cell expression matrix (3 clusters x 10 cells)."""
import csv, json, random
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"; ASSETS.mkdir(exist_ok=True)

MARKERS = {
    "T cell": ["CD3D","CD3E","CD8A","IL7R"],
    "Myeloid": ["CD14","LYZ","FCGR3A","CD68"],
    "B cell": ["MS4A1","CD79A","CD19","CD79B"],
}
HK = ["ACTB","GAPDH","B2M","MALAT1"]
BG = ["VIM","FTL","FTH1","LST1","SAT1","TMSB4X","EEF1A1","RPL13"]
GENES = [g for gs in MARKERS.values() for g in gs] + HK + BG
CLUSTER_TYPE = {0: "T cell", 1: "Myeloid", 2: "B cell"}
CLUSTERS = [0,1,2]
CELLS_PER = 10
random.seed(20261216)

rows = []
clusters = []
cid = 0
for cl in CLUSTERS:
    ctype = CLUSTER_TYPE[cl]
    own = set(MARKERS[ctype])
    for i in range(CELLS_PER):
        cid += 1
        cell = f"cell_{cid:02d}"
        clusters.append({"cell_id": cell, "cluster": cl})
        row = {"cell_id": cell}
        for g in GENES:
            if g in own:
                mu = 6.0
            elif any(g in v for k, v in MARKERS.items() if k != ctype):
                mu = 0.25
            elif g in HK:
                mu = 5.0
            else:
                mu = 1.2
            v = max(0, int(round(random.gauss(mu, mu * 0.25 + 0.2))))
            row[g] = v
        rows.append(row)

cols = ["cell_id"] + GENES
with open(ASSETS / "expression.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(rows)
with open(ASSETS / "clusters.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["cell_id", "cluster"]); w.writeheader(); w.writerows(clusters)
(ASSETS / "marker_panel.json").write_text(json.dumps(MARKERS, indent=2) + "\n", encoding="utf-8")
print("wrote", ASSETS, len(rows), "cells")
