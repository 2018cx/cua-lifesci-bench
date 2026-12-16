#!/usr/bin/env python3
"""Deterministic drug-target affinity + properties + target-disease association tables."""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"; ASSETS.mkdir(exist_ok=True)

TARGET_DISEASE = [
    ("HMGCR", 0.95), ("PCSK9", 0.90), ("SLC5A2", 0.85), ("PPARG", 0.80),
    ("PTGS2", 0.75), ("ACE", 0.70), ("DPP4", 0.65), ("AGTR1", 0.60),
]
DRUGS = [
    # drug_id, drug_name, mw, logp, hbd, hba
    ("D001", "atorvastatin", 558.6, 4.5, 4, 6),
    ("D002", "rosuvastatin", 481.5, 2.0, 3, 6),
    ("D003", "simvastatin", 418.6, 4.7, 1, 3),
    ("D004", "empagliflozin", 450.9, 1.9, 5, 8),
    ("D005", "dapagliflozin", 408.9, 2.5, 5, 8),
    ("D006", "pioglitazone", 356.4, 3.4, 1, 5),
    ("D007", "metformin", 129.2, -1.5, 3, 5),
    ("D008", "lisinopril", 405.5, -0.5, 4, 6),
]
AFFINITY = [
    ("D001", "HMGCR", 0.5), ("D001", "PPARG", 800.0), ("D001", "PTGS2", 3000.0),
    ("D002", "HMGCR", 0.3), ("D002", "ACE", 500.0), ("D002", "PTGS2", 4000.0),
    ("D003", "HMGCR", 1.2), ("D003", "PPARG", 600.0), ("D003", "ACE", 2000.0),
    ("D004", "SLC5A2", 2.0), ("D004", "DPP4", 900.0), ("D004", "AGTR1", 5000.0),
    ("D005", "SLC5A2", 1.5), ("D005", "DPP4", 1200.0), ("D005", "PTGS2", 6000.0),
    ("D006", "PPARG", 5.0), ("D006", "PTGS2", 1500.0), ("D006", "HMGCR", 8000.0),
    ("D007", "DPP4", 3000.0), ("D007", "SLC5A2", 9000.0), ("D007", "AGTR1", 10000.0),
    ("D008", "ACE", 1.0), ("D008", "DPP4", 2000.0), ("D008", "AGTR1", 4000.0),
]
with open(ASSETS / "target_disease.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["target", "disease_assoc"])
    w.writerows(TARGET_DISEASE)
with open(ASSETS / "drug_properties.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["drug_id", "drug_name", "mw", "logp", "hbd", "hba"])
    w.writerows(DRUGS)
with open(ASSETS / "drug_target_affinity.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["drug_id", "target", "affinity_nm"])
    w.writerows(AFFINITY)
print("wrote", ASSETS)
