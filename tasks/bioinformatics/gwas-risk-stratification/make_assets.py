#!/usr/bin/env python3
"""Deterministic GWAS summary stats + gene coords + 20-patient genotype cohort."""
import csv, json, random
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"; ASSETS.mkdir(exist_ok=True)

# snp, chr, pos, a1, a2, beta, se, p
SNPS = [
    ("rs1001", 1, 1000000, "A", "G", 0.18, 0.02, 1.0e-12),
    ("rs1002", 1, 1100000, "T", "C", 0.15, 0.02, 1.0e-10),
    ("rs1003", 1, 1900000, "C", "T", 0.02, 0.03, 0.42),
    ("rs2001", 2, 5000000, "G", "A", 0.12, 0.03, 1.0e-9),
    ("rs2002", 2, 5700000, "A", "G", 0.03, 0.03, 0.10),
    ("rs2003", 2, 6100000, "T", "C", 0.01, 0.03, 0.70),
    ("rs3001", 3, 8000000, "C", "G", -0.20, 0.02, 3.0e-11),
    ("rs3002", 3, 8600000, "A", "T", 0.02, 0.03, 0.48),
    ("rs4001", 4, 12000000, "T", "C", 0.16, 0.02, 2.0e-8),
    ("rs4002", 4, 12100000, "G", "A", 0.14, 0.02, 1.0e-8),
    ("rs4003", 4, 12900000, "C", "T", 0.01, 0.03, 0.66),
    ("rs5001", 5, 20000000, "G", "T", 0.17, 0.02, 1.0e-9),
    ("rs5002", 5, 20800000, "A", "C", 0.02, 0.03, 0.50),
    ("rs6001", 6, 30000000, "C", "A", 0.19, 0.02, 1.0e-8),
    ("rs6002", 6, 30500000, "T", "G", 0.03, 0.03, 0.31),
    ("rs7001", 7, 1500000, "A", "G", 0.02, 0.03, 0.75),
    ("rs7002", 7, 1700000, "C", "T", -0.02, 0.03, 0.55),
    ("rs8001", 8, 2200000, "G", "A", 0.01, 0.03, 0.90),
    ("rs8002", 8, 2400000, "T", "C", 0.03, 0.03, 0.28),
    ("rs9001", 9, 3300000, "C", "G", 0.01, 0.03, 0.82),
    ("rs9002", 9, 3600000, "A", "T", 0.02, 0.03, 0.47),
    ("rs10001", 10, 4500000, "G", "C", 0.01, 0.03, 0.64),
    ("rs10002", 10, 4800000, "T", "A", 0.02, 0.03, 0.39),
    ("rs11001", 11, 6000000, "C", "T", 0.01, 0.03, 0.77),
]
GENES = [
    ("SORT1", 1, 950000, 1020000), ("MTOR", 1, 1100000, 1250000),
    ("APOB", 2, 4800000, 5200000), ("GCKR", 2, 5500000, 6000000),
    ("PPARG", 3, 7900000, 8500000), ("FGFRL1", 4, 11800000, 12300000),
    ("PCSK9", 5, 19800000, 20500000), ("HFE", 6, 29500000, 30200000),
    ("LPL", 8, 2100000, 2600000), ("LDLR", 9, 3200000, 3700000),
]
random.seed(20261216)

with open(ASSETS / "gwas_summary.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["snp","chr","pos","a1","a2","beta","se","p","maf"])
    for snp, ch, pos, a1, a2, beta, se, p in SNPS:
        w.writerow([snp, ch, pos, a1, a2, beta, se, p, round(random.uniform(0.15, 0.45), 2)])

with open(ASSETS / "gene_coords.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["gene","chr","start","end"])
    w.writerows(GENES)

patients = [f"P{i:02d}" for i in range(1, 21)]
with open(ASSETS / "cohort_genotypes.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["patient_id"] + [s[0] for s in SNPS])
    for pid in patients:
        w.writerow([pid] + [random.choices([0,1,2], weights=[0.5,0.35,0.15])[0] for _ in SNPS])
print("wrote", ASSETS, len(SNPS), "snps", len(patients), "patients")
