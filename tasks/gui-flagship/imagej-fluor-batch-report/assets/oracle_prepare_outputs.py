"""Oracle preprocessing for the fluorescence task (runs inside the sandbox).

Reads the ImageJ Results CSVs produced by the oracle Icron macro, assembles
cell-level tables, computes field/condition summaries, renders colorized GIMP
panel inputs, and writes the GIMP Script-Fu script and /tmp/oracle_stats.json.
"""
from __future__ import annotations
import csv
import json
import math
import os
import statistics as st
from pathlib import Path

import numpy as np
from PIL import Image

DATA = Path("/home/cua/data")
OUT = Path("/home/cua/out")
IJ = OUT / "imagej"
TMP = Path("/tmp/oracle_work")
PANELS = TMP / "panels"

VALID_ORDER = ["Vehicle", "DrugX_10nM", "DrugX_100nM", "DrugY_1uM"]
REP_FIELDS = {"Vehicle": "Field05", "DrugX_10nM": "Field06",
              "DrugX_100nM": "Field07", "DrugY_1uM": "Field08"}
LABELS = {"Vehicle": "Vehicle", "DrugX_10nM": "DrugX 10nM",
          "DrugX_100nM": "DrugX 100nM", "DrugY_1uM": "DrugY 1uM"}
HEADERS = ["Field", "Well", "Condition", "Replicate", "PixelSize_um",
           "DAPI_file", "GFP_file", "RFP_file"]


def read_csv_dicts(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def parse_imagej_csv(path):
    with open(path, newline="") as f:
        rows = [r for r in csv.reader(f) if any(str(x).strip() for x in r)]
    if not rows:
        return []
    hdr = [str(h).strip() for h in rows[0]]
    def find(*names):
        for i, h in enumerate(hdr):
            if h.lower() in names:
                return i
        return None
    ia = find("area")
    im = find("mean", "mean gray value")
    ic = find("circ.", "circ")
    out = []
    for r in rows[1:]:
        try:
            out.append({"Area": float(r[ia]), "Mean": float(r[im]),
                        "Circ": float(r[ic]) if ic is not None else 0.0})
        except Exception:
            continue
    return out


def summarize(vals):
    n = len(vals)
    m = sum(vals) / n
    sd = st.stdev(vals) if n > 1 else 0.0
    return n, m, sd, sd / math.sqrt(n)


def make_panels(meta_by_field):
    PANELS.mkdir(parents=True, exist_ok=True)
    for cond, field in REP_FIELDS.items():
        dapi = np.array(Image.open(DATA / "images" / f"{field}_DAPI.tif")).astype(np.float32)
        gfp = np.array(Image.open(DATA / "images" / f"{field}_GFP.tif")).astype(np.float32)
        def stretch(a, p_lo=15, p_hi=99.5):
            lo = np.percentile(a, p_lo)
            hi = np.percentile(a, p_hi)
            if hi <= lo:
                hi = lo + 1
            return np.clip((a - lo) / (hi - lo), 0, 1)
        d8 = (stretch(dapi) * 255).astype(np.uint8)
        g8 = (stretch(gfp, 40, 99.5) * 255).astype(np.uint8)
        rgb = np.zeros((dapi.shape[0], dapi.shape[1], 3), dtype=np.uint8)
        rgb[:, :, 2] = d8
        rgb[:, :, 1] = (g8.astype(np.float32) * 0.95).astype(np.uint8)
        im = Image.fromarray(rgb).resize((320, 320), Image.LANCZOS)
        im.save(PANELS / f"{cond}_merge.png")


def write_gimp_script():
    lines = [
        "(let* ((img (car (gimp-image-new 1280 420 RGB)))",
        "       (bg (car (gimp-layer-new img 1280 420 RGBA-IMAGE \"Background\" 100 NORMAL-MODE))))",
        "  (gimp-image-insert-layer img bg 0 -1)",
        "  (gimp-context-set-background (list 255 255 255))",
        "  (gimp-drawable-fill bg BACKGROUND-FILL)",
    ]
    for i, cond in enumerate(["Vehicle", "DrugX_10nM", "DrugX_100nM", "DrugY_1uM"]):
        x = i * 320
        lines += [
            "  (let* ((ly (car (gimp-file-load-layer RUN-NONINTERACTIVE img \"%s\"))))"
            % (PANELS / f"{cond}_merge.png"),
            "    (gimp-image-insert-layer img ly 0 -1)",
            "    (gimp-item-set-name ly \"%s_merge\")" % cond,
            "    (gimp-layer-scale ly 320 320 TRUE)",
            "    (gimp-layer-set-offsets ly %d 90))" % x,
        ]
    label_x = [28, 348, 662, 982]
    for i, cond in enumerate(["Vehicle", "DrugX_10nM", "DrugX_100nM", "DrugY_1uM"]):
        lines += [
            "  (let* ((tl (car (gimp-text-fontname img -1 %d 32 \"%s\" 0 TRUE 26 PIXELS \"Sans Bold\"))))"
            % (label_x[i], LABELS[cond]),
            "    (gimp-item-set-name tl \"Label_%s\"))" % cond,
        ]
    lines += [
        "  (gimp-xcf-save RUN-NONINTERACTIVE img (car (gimp-image-get-active-layer img)) \"%s\" \"%s\")"
        % (OUT / "fluorescence_figure.xcf", OUT / "fluorescence_figure.xcf"),
        "  (let* ((flat (car (gimp-image-flatten img))))",
        "    (file-png-save-defaults RUN-NONINTERACTIVE img flat \"%s\" \"%s\"))"
        % (OUT / "fluorescence_figure.png", OUT / "fluorescence_figure.png"),
        "  (gimp-image-delete img))",
    ]
    (TMP / "oracle_gimp.scm").write_text("\n".join(lines) + "\n")


def main():
    TMP.mkdir(parents=True, exist_ok=True)
    meta = {r["Field"]: r for r in read_csv_dicts(DATA / "field_metadata.csv")}
    qc_rows = read_csv_dicts(DATA / "qc_flags.csv")
    qc_by_field = {r["Field"]: r for r in qc_rows}
    fields = sorted(meta.keys())
    valid = [f for f in fields if qc_by_field.get(f, {}).get("status", "pass") == "pass"]

    cells = []
    field_rows = []
    field_cell_ranges = {}
    field_stats = {}
    for f in valid:
        m = meta[f]
        dapi = parse_imagej_csv(IJ / f"{f}_DAPI.csv")
        gfp = parse_imagej_csv(IJ / f"{f}_GFP.csv")
        rfp = parse_imagej_csv(IJ / f"{f}_RFP.csv")
        n = min(len(dapi), len(gfp), len(rfp))
        if not (len(dapi) == len(gfp) == len(rfp)):
            raise RuntimeError(f"channel row mismatch for {f}: {len(dapi)}/{len(gfp)}/{len(rfp)}")
        start_row = len(cells) + 2
        norm_vals, pos_flags, areas = [], [], []
        for i in range(n):
            area = dapi[i]["Area"]
            circ = dapi[i]["Circ"]
            mg = gfp[i]["Mean"]
            mr = rfp[i]["Mean"]
            if mr <= 0:
                mr = 1e-6
            norm = mg / mr
            pos = 1 if norm >= 1.0 else 0
            cells.append({
                "Field": f, "Well": m["Well"], "Condition": m["Condition"],
                "Replicate": int(m["Replicate"]), "Nucleus_ID": i + 1,
                "Area_um2": round(area, 4), "Circularity": round(circ, 4),
                "Mean_GFP": round(mg, 4), "Mean_RFP": round(mr, 4),
                "Normalized_GFP": round(norm, 6), "GFP_Positive": pos,
            })
            norm_vals.append(norm); pos_flags.append(pos); areas.append(area)
        end_row = len(cells) + 1
        field_cell_ranges[f] = (start_row, end_row)
        nn, m_area, sd_area, sem_area = summarize(areas)
        _, m_norm, sd_norm, sem_norm = summarize(norm_vals)
        field_stats[f] = {"n": n, "mean_area": m_area, "mean_norm": m_norm,
                          "sd_norm": sd_norm, "sem_norm": sem_norm,
                          "pos_pct": 100.0 * sum(pos_flags) / n}
        field_rows.append({
            "Field": f, "Condition": m["Condition"], "Replicate": int(m["Replicate"]),
            "Valid_Nuclei": n, "Mean_Area_um2": round(m_area, 4),
            "Mean_Normalized_GFP": round(m_norm, 4), "SD_Normalized_GFP": round(sd_norm, 4),
            "SEM_Normalized_GFP": round(sem_norm, 4),
            "Positive_Pct": round(100.0 * sum(pos_flags) / n, 2),
        })

    cond_rows = []
    cond_field_rows = {}
    for cond in VALID_ORDER:
        fs = [f for f in valid if meta[f]["Condition"] == cond]
        cond_field_rows[cond] = fs
        n_fields = len(fs)
        total_n = sum(field_stats[f]["n"] for f in fs)
        means = [field_stats[f]["mean_norm"] for f in fs]
        mean_c = sum(means) / len(means)
        sd_c = st.stdev(means) if len(means) > 1 else 0.0
        sem_c = sd_c / math.sqrt(len(means))
        total_pos = sum(sum(1 for c in cells if c["Field"] == f and c["GFP_Positive"] == 1) for f in fs)
        cond_rows.append({
            "Condition": cond, "N_Fields": n_fields, "N_Nuclei": total_n,
            "Mean_Normalized_GFP": round(mean_c, 4), "SD_Field_Means": round(sd_c, 4),
            "SEM_Field_Means": round(sem_c, 4), "Fold_vs_Vehicle": 0.0,
            "Positive_Pct": round(100.0 * total_pos / total_n, 2),
        })
    veh = next(r for r in cond_rows if r["Condition"] == "Vehicle")["Mean_Normalized_GFP"]
    for r in cond_rows:
        r["Fold_vs_Vehicle"] = round(r["Mean_Normalized_GFP"] / veh, 4)

    qc_table = []
    for f in fields:
        m = meta[f]
        q = qc_by_field.get(f, {"status": "pass", "reason": "-"})
        qc_table.append({"Field": f, "Condition": m["Condition"],
                         "QC_Status": q.get("status", "pass"),
                         "QC_Reason": q.get("reason") or "-"})
    valid_count = len(valid)
    excluded_count = len(fields) - valid_count

    make_panels(meta)
    write_gimp_script()
    stats = {
        "cells": cells, "field_summary": field_rows, "condition_summary": cond_rows,
        "qc_table": qc_table, "valid_count": valid_count, "excluded_count": excluded_count,
        "field_cell_ranges": field_cell_ranges,
        "condition_fields": cond_field_rows,
        "representative_fields": REP_FIELDS,
    }
    (TMP / "oracle_stats.json").write_text(json.dumps(stats, indent=1))
    print("prepared", len(cells), "cells,", len(field_rows), "fields")


if __name__ == "__main__":
    main()
