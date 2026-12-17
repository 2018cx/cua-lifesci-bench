"""Deterministic generator for the QuPath IHC benchmark dataset.

Creates four QC-pass brightfield H-DAB IHC images (960x720, 0.5 um/px) with
irregular tissue regions, pale counterstain matrix, separated nuclei and
nuclear DAB positivity at case-specific rates, plus one empty QC-fail field.
"""
from __future__ import annotations
import csv
import math
from pathlib import Path
import numpy as np
from PIL import Image

W, H = 960, 720
PIXEL_UM = 0.5
H_VEC = np.array([0.650, 0.704, 0.286], dtype=np.float32)
D_VEC = np.array([0.268, 0.570, 0.776], dtype=np.float32)

CASES = [
    # image, case_id, tissue, marker, qc, reason, target positive fraction
    ("Case01", "P01", "Tumor", "Ki67", "pass", "", 0.56),
    ("Case02", "P02", "Tumor", "Ki67", "pass", "", 0.31),
    ("Case03", "P03", "Normal", "Ki67", "pass", "", 0.10),
    ("Case04", "P04", "Tumor", "Ki67", "pass", "", 0.79),
    ("Case05", "P05", "Tumor", "Ki67", "fail", "empty_field", 0.0),
]


def tissue_mask():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W / 2, H / 2
    dx = xx - cx
    dy = yy - cy
    theta = np.arctan2(dy, dx)
    radius = 238.0 * (1.0 + 0.10 * np.sin(3 * theta + 0.8) + 0.05 * np.sin(5 * theta + 2.1))
    rr = np.sqrt(dx * dx + dy * dy)
    mask = rr < radius
    # two internal holes / tears
    h1 = ((xx - (cx + 85)) / 36.0) ** 2 + ((yy - (cy - 55)) / 26.0) ** 2 < 1.0
    h2 = (((xx - (cx - 105)) / 30.0) ** 2 + ((yy - (cy + 65)) / 36.0) ** 2) < 1.0
    mask &= ~(h1 | h2)
    return mask


def render_case(case_id, seed, frac, empty=False):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # uneven illumination / glass background OD
    gx = (xx / W - 0.5)
    gy = (yy / H - 0.5)
    od = np.zeros((H, W, 3), dtype=np.float32)
    bg = 0.020 + 0.006 * gx + 0.005 * gy
    od[:, :, 0] = bg
    od[:, :, 1] = bg
    od[:, :, 2] = bg + 0.004
    mask = np.zeros((H, W), dtype=bool) if empty else tissue_mask()
    if not empty:
        # pale counterstain matrix with fibrous texture
        tex = (0.5 + 0.5 * np.sin(xx * 0.045 + yy * 0.031)
               + 0.35 * np.sin(xx * 0.021 - yy * 0.052 + 1.3)) / 1.85
        cH = 0.10 + 0.06 * tex + 0.02 * (yy / H)
        cD = 0.025 + 0.02 * (1 - tex)
        for ch in range(3):
            od[:, :, ch] += mask * (cH * H_VEC[ch] + cD * D_VEC[ch])
    # place nuclei inside eroded tissue
    cells = []
    if not empty:
        from numpy.lib.stride_tricks import sliding_window_view
        # erosion by checking 9x9 neighborhood via min filter-ish shifts
        core = mask.copy()
        for dy in range(-7, 8, 2):
            for dx in range(-7, 8, 2):
                shifted = np.roll(np.roll(mask, dy, axis=0), dx, axis=1)
                core &= shifted
        for _ in range(40000):
            if len(cells) >= 225:
                break
            cx = rng.uniform(30, W - 30)
            cy = rng.uniform(30, H - 30)
            if not core[int(cy), int(cx)]:
                continue
            rx = rng.uniform(6.8, 9.2)
            ry = rx * rng.uniform(0.82, 1.15)
            ang = rng.uniform(0, math.pi)
            if any((cx - c[0]) ** 2 + (cy - c[1]) ** 2 < (rx + c[2] + 8.0) ** 2 for c in cells):
                continue
            cells.append((cx, cy, rx, ry, ang))
        n_pos = int(round(frac * len(cells)))
        pos_idx = set(rng.choice(len(cells), size=n_pos, replace=False).tolist())
    else:
        pos_idx = set()
    # render nuclei
    for idx, (cx, cy, rx, ry, ang) in enumerate(cells):
        positive = idx in pos_idx
        if positive:
            cH = rng.uniform(0.22, 0.50)
            cD = rng.uniform(0.85, 1.65)
        else:
            cH = rng.uniform(0.95, 1.50)
            cD = rng.uniform(0.02, 0.08)
        R = int(max(rx, ry) * 1.8 + 4)
        x0 = max(0, int(cx) - R); x1 = min(W, int(cx) + R + 1)
        y0 = max(0, int(cy) - R); y1 = min(H, int(cy) + R + 1)
        if x0 >= x1 or y0 >= y1:
            continue
        dx = xx[y0:y1, x0:x1] - cx
        dy = yy[y0:y1, x0:x1] - cy
        ca, sa = math.cos(ang), math.sin(ang)
        u = dx * ca + dy * sa
        v = -dx * sa + dy * ca
        rho = np.sqrt((u / rx) ** 2 + (v / ry) ** 2)
        prof = 1.0 / (1.0 + np.exp((rho - 1.0) * 10.0))
        # slight chromatin texture inside nucleus
        prof = prof * (0.88 + 0.12 * np.sin(dx * 0.9 + dy * 0.7))
        for ch in range(3):
            od[y0:y1, x0:x1, ch] += prof * (cH * H_VEC[ch] + cD * D_VEC[ch])
    if empty:
        # faint dust specks outside tissue; no tissue structures
        for _ in range(15):
            cx, cy = rng.uniform(50, W - 50), rng.uniform(50, H - 50)
            od[int(cy):int(cy) + 2, int(cx):int(cx) + 2, :] += 0.06
    rgb = 252.0 * np.exp(-od)
    rgb += rng.normal(0, 1.1, size=(H, W, 3)).astype(np.float32)
    rgb = np.clip(rgb, 0, 255).astype(np.uint8)
    return rgb, len(cells), len(pos_idx)


def main(outroot: str):
    root = Path(outroot)
    imgs = root / "images"
    imgs.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, (name, case_id, tissue, marker, qc, reason, frac) in enumerate(CASES):
        rgb, ncells, npos = render_case(case_id, 77000 + i * 911, frac, empty=(qc != "pass"))
        im = Image.fromarray(rgb, mode="RGB")
        # 50800 px/inch = 0.5 um/px
        im.save(imgs / f"{name}.tif", compression="tiff_deflate", dpi=(50800, 50800))
        rows.append({
            "Image": f"images/{name}.tif", "CaseID": case_id, "Tissue": tissue,
            "Marker": marker, "PixelSize_um": PIXEL_UM,
            "qc_status": qc, "qc_reason": reason if reason else "-",
        })
        print(name, "cells", ncells, "seeded_positive", npos, "frac", round(npos / max(ncells, 1), 3))
    with open(root / "cases.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    (root / "assay_notes.txt").write_text(
        "Brightfield H-DAB immunohistochemistry assay (Ki67 nuclear marker).\n"
        "Four QC-pass tissue images (tumor/normal cases) and one QC-fail field (empty_field). "
        "Images are 960x720 RGB TIFF at 0.5 um/pixel (50800 dpi). Use cases.csv for CaseID, Tissue, "
        "Marker and QC status; exclude qc_status=fail images from all quantitative summaries and "
        "document them in the QC sheet.\n"
    )


if __name__ == "__main__":
    import sys
    main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/ihc_data")
