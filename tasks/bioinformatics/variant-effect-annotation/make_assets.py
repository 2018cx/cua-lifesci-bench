#!/usr/bin/env python3
"""Create domains/variants/aa-properties assets for variant-effect-annotation.

protein.fasta is the real UniProt P04637 (human TP53) sequence.
"""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"; ASSETS.mkdir(exist_ok=True)

DOMAINS = [
    ("Transactivation", 1, 42),
    ("DNA-binding", 102, 292),
    ("Tetramer", 325, 356),
    ("C-terminal", 363, 393),
]
VARIANTS = ["p.P72R","p.V157F","p.R175H","p.H179R","p.R213*","p.Y220C","p.C238Y",
            "p.G245S","p.R248Q","p.R273H","p.G279G","p.R282W","p.Q331*"]
# Kyte-Doolittle hydropathy, volume (A^3), charge at pH 7.4
AA = {
    "A":(1.8,88.6,0.0), "R":(-4.5,173.4,1.0), "N":(-3.5,114.1,0.0), "D":(-3.5,111.1,-1.0),
    "C":(2.5,108.5,0.0), "Q":(-3.5,143.8,0.0), "E":(-3.5,138.4,-1.0), "G":(-0.4,60.1,0.0),
    "H":(-3.2,153.2,0.1), "I":(4.5,166.7,0.0), "L":(3.8,166.7,0.0), "K":(-3.9,168.6,1.0),
    "M":(1.9,162.9,0.0), "F":(2.8,189.9,0.0), "P":(-1.6,112.7,0.0), "S":(-0.8,89.0,0.0),
    "T":(-0.7,116.1,0.0), "W":(-0.9,227.8,0.0), "Y":(-1.3,193.6,0.0), "V":(4.2,140.0,0.0),
}
with open(ASSETS / "domains.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["domain","start","end"]); w.writerows(DOMAINS)
with open(ASSETS / "variants.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["variant_id","hgvs_p"])
    for i, v in enumerate(VARIANTS, 1):
        w.writerow([f"V{i:02d}", v])
with open(ASSETS / "aa_properties.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["aa","hydropathy","volume","charge"])
    for aa, (h, vol, ch) in AA.items():
        w.writerow([aa, h, vol, ch])
print("wrote", ASSETS)
