#!/usr/bin/env python3
"""Deterministic PPI graph with two seed-containing components + peripheral nodes."""
import csv, json, random
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"; ASSETS.mkdir(exist_ok=True)

SEEDS = ["TP53","BRCA1","EGFR","MYC","CDK1","MDM2","RB1","CCND1"]
EDGES = [
    # component 1: 7 seeds + CDKN1A, BAX, ATM, CHEK1, E2F1
    ("TP53","MDM2"),("TP53","CDKN1A"),("TP53","BAX"),("TP53","ATM"),("TP53","RB1"),
    ("MDM2","CDKN1A"),("BRCA1","ATM"),("BRCA1","CHEK1"),("ATM","CHEK1"),
    ("RB1","E2F1"),("CDK1","E2F1"),("CCND1","E2F1"),("MYC","E2F1"),("CDK1","CCND1"),
    # component 2: 1 seed + AKT1, STAT3
    ("EGFR","AKT1"),("EGFR","STAT3"),("AKT1","STAT3"),
    # disconnected peripheral chain
    ("JUN","FOS"),("FOS","MAPK1"),("MAPK1","STAT1"),("JUN","MAPK1"),
    # background ribosomal / housekeeping chain, not adjacent to any seed
    ("RPL5","RPL11"),("RPL11","RPS6"),("RPS6","RPS3"),("RPS3","RPL13"),("RPL13","RPS18"),
    ("RPS18","EEF1A1"),("EEF1A1","EEF2"),("EEF2","GAPDH"),("GAPDH","ACTB"),("ACTB","TUBB"),("TUBB","HSP90AA1"),
    ("HSP90AA1","STAT1"),
]
EXTRA_NODES = ["CDKN1A","BAX","ATM","CHEK1","E2F1","AKT1","STAT3","JUN","FOS","MAPK1","STAT1"]
PATHWAYS = {
    "p53 signaling": ["TP53","MDM2","CDKN1A","BAX","ATM","CHEK1"],
    "Cell cycle": ["RB1","E2F1","CDK1","CCND1","MYC"],
    "EGFR signaling": ["EGFR","AKT1","STAT3"],
    "Stress response": ["JUN","FOS","MAPK1","STAT1"],
}
random.seed(20261216)

with open(ASSETS / "ppi_edges.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["source","target"])
    w.writerows(EDGES)
with open(ASSETS / "disease_genes.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["gene","score"])
    for g in SEEDS:
        w.writerow([g, round(random.uniform(0.7, 0.99), 3)])
(ASSETS / "pathways.json").write_text(json.dumps(PATHWAYS, indent=2) + "\n", encoding="utf-8")
print("wrote", ASSETS, len(EDGES), "edges")
