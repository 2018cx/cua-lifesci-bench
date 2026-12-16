#!/usr/bin/env python3
"""Deterministic gnomAD constraint + 5-tissue expression table (18 genes)."""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"; ASSETS.mkdir(exist_ok=True)

TISSUES = ["Liver","Lung","Heart","Brain","Kidney"]
# gene, oe_lof, oe_lof_upper, pLI, missense_z, tissue TPMs (Liver,Lung,Heart,Brain,Kidney)
DATA = [
    ("PNPLA3", 0.52, 0.32, 0.71, 1.8, [45.0, 5.0, 8.0, 2.0, 3.0]),
    ("HSD17B13", 0.45, 0.28, 0.82, 2.1, [60.0, 2.0, 1.0, 0.5, 1.0]),
    ("TM6SF2", 0.70, 0.55, 0.30, 0.6, [30.0, 3.0, 2.0, 1.0, 2.0]),
    ("MTARC1", 0.48, 0.30, 0.75, 1.5, [35.0, 3.0, 2.0, 1.0, 2.0]),
    ("SERPINA1", 0.40, 0.22, 0.92, 3.2, [120.0, 15.0, 1.0, 0.5, 1.0]),
    ("APOB", 0.42, 0.25, 0.88, 2.5, [80.0, 1.0, 2.0, 0.5, 3.0]),
    ("PCSK9", 0.35, 0.18, 0.95, 3.8, [25.0, 2.0, 1.0, 0.2, 1.0]),
    ("LDLR", 0.30, 0.12, 0.97, 4.1, [30.0, 5.0, 4.0, 2.0, 3.0]),
    ("HMGCR", 0.38, 0.20, 0.90, 2.9, [18.0, 6.0, 5.0, 4.0, 4.0]),
    ("GCKR", 0.65, 0.41, 0.45, 1.1, [22.0, 4.0, 3.0, 2.0, 6.0]),
    ("HFE", 0.50, 0.30, 0.72, 1.7, [12.0, 3.0, 2.0, 1.0, 2.0]),
    ("SORT1", 0.68, 0.45, 0.40, 0.8, [20.0, 1.0, 1.0, 0.5, 1.0]),
    ("ANGPTL3", 0.44, 0.27, 0.80, 1.9, [50.0, 2.0, 1.0, 0.5, 1.0]),
    ("LPL", 0.55, 0.33, 0.60, 1.4, [8.0, 1.0, 40.0, 2.0, 1.0]),
    ("G6PC", 0.46, 0.30, 0.70, 1.6, [70.0, 1.0, 0.5, 0.1, 10.0]),
    ("F2", 0.33, 0.14, 0.95, 3.5, [90.0, 5.0, 2.0, 1.0, 2.0]),
    ("F9", 0.28, 0.10, 0.98, 4.2, [60.0, 1.0, 1.0, 0.5, 1.0]),
    ("TTR", 0.62, 0.36, 0.50, 1.0, [40.0, 2.0, 1.0, 0.5, 1.0]),
]
with open(ASSETS / "constraint.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["gene","oe_lof","oe_lof_upper","pLI","missense_z"])
    for g, oe, loeuf, pli, mz, _ in DATA:
        w.writerow([g, oe, loeuf, pli, mz])
with open(ASSETS / "expression.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["gene"] + TISSUES)
    for g, *_rest, tpms in DATA:
        w.writerow([g] + tpms)
print("wrote", ASSETS, len(DATA), "genes")
