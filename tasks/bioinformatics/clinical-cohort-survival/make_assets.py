#!/usr/bin/env python3
"""Deterministic synthetic 60-patient oncology cohort (30 treatment / 30 control)."""
import csv, math, random
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"; ASSETS.mkdir(exist_ok=True)
random.seed(20261216)

rows = []
for arm, n, med in (("control", 30, 120.0), ("treatment", 30, 220.0)):
    rate = math.log(2) / med
    prefix = "C" if arm == "control" else "T"
    for i in range(1, n + 1):
        pid = f"{prefix}{i:02d}"
        age = random.randint(45, 78)
        sex = random.choice(["F", "M"])
        biomarker = "positive" if random.random() < 0.5 else "negative"
        p_resp = 0.18 + (0.25 if arm == "treatment" else 0.0) + (0.15 if biomarker == "positive" else 0.0)
        response = "yes" if random.random() < p_resp else "no"
        ev_t = -math.log(1 - random.random()) / rate
        cen_t = 365.0
        event = 1 if ev_t <= cen_t else 0
        os_time = int(round(min(ev_t, cen_t)))
        os_time = max(1, os_time)
        p_ae = 0.28 if arm == "treatment" else 0.14
        ae3 = 1 if random.random() < p_ae else 0
        rows.append({
            "patient_id": pid, "arm": arm, "age": age, "sex": sex, "biomarker": biomarker,
            "response": response, "os_time_days": os_time, "os_event": event, "ae_grade3": ae3,
        })

with open(ASSETS / "patients.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print("wrote", ASSETS, len(rows), "patients")
