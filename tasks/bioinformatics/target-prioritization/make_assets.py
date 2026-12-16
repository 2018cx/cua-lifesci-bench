#!/usr/bin/env python3
"""Deterministic multi-omics target evidence table (18 genes, 3 ineligible)."""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"; ASSETS.mkdir(exist_ok=True)

ROWS = [
    # gene, gwas_p, depmap_effect, expression_specificity, baseline_expression, tractability_score, safety_penalty
    ("PCSK9", 1.0e-15, -0.85, 0.85, 45.0, 0.95, 0.05),
    ("HMGCR", 1.0e-10, -0.70, 0.70, 30.0, 0.90, 0.10),
    ("LDLR", 2.0e-12, -0.60, 0.80, 25.0, 0.60, 0.05),
    ("APOB", 5.0e-9, -0.65, 0.75, 60.0, 0.55, 0.10),
    ("ANGPTL3", 3.0e-8, -0.55, 0.80, 40.0, 0.75, 0.05),
    ("PPARG", 1.0e-6, -0.50, 0.65, 28.0, 0.85, 0.15),
    ("SORT1", 2.0e-5, -0.30, 0.60, 18.0, 0.55, 0.10),
    ("GCKR", 2.0e-3, -0.40, 0.55, 22.0, 0.45, 0.15),
    ("PNPLA3", 4.0e-8, -0.35, 0.70, 35.0, 0.50, 0.20),
    ("HSD17B13", 7.0e-7, -0.45, 0.85, 50.0, 0.60, 0.10),
    ("TM6SF2", 1.0e-5, -0.30, 0.60, 15.0, 0.40, 0.15),
    ("SERPINA1", 1.0e-3, -0.35, 0.75, 70.0, 0.55, 0.10),
    ("HFE", 2.0e-4, -0.20, 0.50, 12.0, 0.35, 0.20),
    ("LPL", 0.02, -0.25, 0.65, 20.0, 0.45, 0.25),
    ("MTOR", 0.005, -0.75, 0.65, 35.0, 0.65, 0.35),
    ("TP53", 0.3, -0.95, 0.35, 18.0, 0.20, 0.85),
    ("CDKN2A", 0.4, -0.80, 0.30, 0.4, 0.25, 0.30),
    ("MYC", 0.01, -0.90, 0.25, 30.0, 0.10, 0.80),
]
with open(ASSETS / "evidence.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["gene","gwas_p","depmap_effect","expression_specificity","baseline_expression","tractability_score","safety_penalty"])
    for r in ROWS:
        w.writerow(r)
print("wrote", ASSETS, len(ROWS), "genes")
