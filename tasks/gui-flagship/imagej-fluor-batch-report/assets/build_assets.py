"""Deterministic generator for the ImageJ multi-channel fluorescence benchmark.

Creates 10 fields x 3 channels (DAPI, GFP, RFP) 16-bit TIFFs, a field metadata
table, and a QC table. Synthetic but physically plausible: 640x640 16-bit
grayscale, mixed pixel sizes, uneven illumination, shot noise, elliptical
nuclei, touching doublets, border-touching nuclei, and a dose-dependent
nuclear GFP/RFP signal.
"""
from __future__ import annotations
import csv
import math
import tarfile
from pathlib import Path

import numpy as np
from PIL import Image

W = H = 640
BASE_RATIO = {
    "Vehicle": 0.32,
    "DrugX_10nM": 0.82,
    "DrugX_100nM": 1.95,
    "DrugY_1uM": 0.20,
}

# Field, Well, Condition, Replicate, PixelSize_um, qc_status, qc_reason
FIELDS = [
    ("Field01", "B03", "Vehicle",       1, 0.65,  "pass", ""),
    ("Field02", "B04", "DrugX_10nM",    1, 0.65,  "pass", ""),
    ("Field03", "B05", "DrugX_100nM",   1, 0.65,  "pass", ""),
    ("Field04", "B06", "DrugY_1uM",     1, 0.65,  "pass", ""),
    ("Field05", "C03", "Vehicle",       2, 0.65,  "pass", ""),
    ("Field06", "C04", "DrugX_10nM",    2, 0.65,  "pass", ""),
    ("Field07", "C05", "DrugX_100nM",   2, 0.325, "pass", ""),
    ("Field08", "C06", "DrugY_1uM",     2, 0.65,  "pass", ""),
    ("Field09", "D04", "DrugX_10nM",    3, 0.65,  "fail", "out_of_focus"),
    ("Field10", "D03", "Vehicle",       3, 0.65,  "fail", "empty_field"),
]


def _background(rng: np.random.Generator, lo: float, hi: float) -> np.ndarray:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    gx = (xx / (W - 1)) * 2 - 1
    gy = (yy / (H - 1)) * 2 - 1
    plane = rng.uniform(-1, 1) * gx + rng.uniform(-1, 1) * gy
    base = rng.uniform(lo, hi)
    bg = base + plane * (base * 0.16)
    return bg.astype(np.float32)


def _make_nuclei(rng: np.random.Generator, count: int, scale: float, empty=False):
    """Return list of (cx, cy, rx, ry, angle, seed_order) centre/radii."""
    if empty:
        return []
    f = 0.65 / scale  # Field07 has 0.325 um/px => radii doubled
    nuclei = []
    # border-touching nuclei (only for 0.65 scale fields)
    n_border = 0 if f > 1.5 else 4
    for k in range(n_border):
        side = k % 4
        r = rng.uniform(8, 11) * f
        if side == 0:
            cx, cy = rng.uniform(1, 5), rng.uniform(40, H - 40)
        elif side == 1:
            cx, cy = W - rng.uniform(1, 5), rng.uniform(40, H - 40)
        elif side == 2:
            cx, cy = rng.uniform(40, W - 40), rng.uniform(1, 5)
        else:
            cx, cy = rng.uniform(40, W - 40), H - rng.uniform(1, 5)
        nuclei.append([cx, cy, r, r * rng.uniform(0.85, 1.15), rng.uniform(0, math.pi)])
    # touching doublets
    n_pairs = 7 if f > 1.5 else 8
    tries = 0
    placed_pairs = 0
    while placed_pairs < n_pairs and tries < 2000:
        tries += 1
        rx = rng.uniform(8, 12) * f
        ry = rx * rng.uniform(0.80, 1.15)
        cx = rng.uniform(40, W - 40)
        cy = rng.uniform(40, H - 40)
        if any((cx - n[0]) ** 2 + (cy - n[1]) ** 2 < (max(n[2], n[3]) + max(rx, ry) + 8) ** 2 for n in nuclei):
            continue
        ang = rng.uniform(-0.5, 0.5)
        sep = rx * 1.45
        cx2 = cx + sep * math.cos(ang)
        cy2 = cy + sep * math.sin(ang)
        if not (20 < cx2 < W - 20 and 20 < cy2 < H - 20):
            continue
        nuclei.append([cx, cy, rx, ry, rng.uniform(0, math.pi)])
        nuclei.append([cx2, cy2, rx * rng.uniform(0.9, 1.1), ry, rng.uniform(0, math.pi)])
        placed_pairs += 1
    # remaining singles
    target = count if not empty else 0
    tries = 0
    while len(nuclei) < target and tries < 30000:
        tries += 1
        r = rng.uniform(8.0, 12.5) * f
        cx = rng.uniform(18, W - 18)
        cy = rng.uniform(18, H - 18)
        ok = True
        for n in nuclei:
            d2 = (cx - n[0]) ** 2 + (cy - n[1]) ** 2
            if d2 < (r + max(n[2], n[3]) + 4.0) ** 2:
                ok = False
                break
        if ok:
            nuclei.append([cx, cy, r, r * rng.uniform(0.80, 1.15), rng.uniform(0, math.pi)])
    return nuclei


def _gaussian_blur(img: np.ndarray, sigma: float) -> np.ndarray:
    radius = max(1, int(round(3 * sigma)))
    xs = np.arange(-radius, radius + 1, dtype=np.float32)
    k = np.exp(-0.5 * (xs / sigma) ** 2)
    k /= k.sum()
    pad = np.pad(img.astype(np.float32), ((0, 0), (radius, radius)), mode="reflect")
    tmp = np.zeros_like(img, dtype=np.float32)
    for i, w in enumerate(k):
        tmp += w * pad[:, i:i + img.shape[1]]
    pad2 = np.pad(tmp, ((radius, radius), (0, 0)), mode="reflect")
    out = np.zeros_like(img, dtype=np.float32)
    for i, w in enumerate(k):
        out += w * pad2[i:i + img.shape[0], :]
    return out


def _render_channel(shape_amp, rng, bg_lo, bg_hi, blur_sigma=0.0):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img = _background(rng, bg_lo, bg_hi)
    for cx, cy, rx, ry, ang, amp in shape_amp:
        x0 = max(0, int(cx - max(rx, ry) * 1.8 - 2))
        x1 = min(W, int(cx + max(rx, ry) * 1.8 + 3))
        y0 = max(0, int(cy - max(rx, ry) * 1.8 - 2))
        y1 = min(H, int(cy + max(rx, ry) * 1.8 + 3))
        if x0 >= x1 or y0 >= y1:
            continue
        dx = xx[y0:y1, x0:x1] - cx
        dy = yy[y0:y1, x0:x1] - cy
        ca, sa = math.cos(ang), math.sin(ang)
        u = dx * ca + dy * sa
        v = -dx * sa + dy * ca
        rho = np.sqrt((u / rx) ** 2 + (v / ry) ** 2)
        prof = 1.0 / (1.0 + np.exp((rho - 1.0) * 14.0))
        img[y0:y1, x0:x1] += amp * prof
    if blur_sigma > 0:
        img = _gaussian_blur(img, blur_sigma)
    img += rng.normal(0, 95, size=(H, W)).astype(np.float32)
    return np.clip(img, 0, 65535).astype(np.uint16)


def make_field(field, cond, rep, scale, qc_status, qc_reason, outdir: Path):
    seed = 20260000 + int(field.replace("Field", "")) * 137
    rng = np.random.default_rng(seed)
    is_empty = qc_reason == "empty_field"
    n = 0 if is_empty else int(rng.integers(72, 86))
    if scale < 0.5:
        n = int(n * 0.82)
    nuclei = _make_nuclei(rng, n, scale, empty=is_empty)
    # per-nucleus intensity parameters
    dapi_shapes, gfp_shapes, rfp_shapes = [], [], []
    field_factor = 1.0 + (0.08 if rep == 2 else -0.04)
    if qc_reason == "out_of_focus":
        field_factor *= 0.85
    for (cx, cy, rx, ry, ang) in nuclei:
        dapi_amp = rng.uniform(38000, 50000)
        rfp_amp = rng.uniform(25000, 41000)
        ratio = BASE_RATIO[cond] * field_factor * float(np.clip(rng.lognormal(0.0, 0.34), 0.35, 2.6))
        gfp_amp = float(np.clip(ratio * rfp_amp, 1800, 58000))
        dapi_shapes.append((cx, cy, rx, ry, ang, dapi_amp))
        gfp_shapes.append((cx, cy, rx, ry, ang, gfp_amp))
        rfp_shapes.append((cx, cy, rx, ry, ang, rfp_amp))
    dapi = _render_channel(dapi_shapes, rng, 1200, 2100)
    gfp = _render_channel(gfp_shapes, rng, 950, 1550)
    rfp = _render_channel(rfp_shapes, rng, 800, 1350)
    if qc_reason == "out_of_focus":
        dapi = np.clip(_gaussian_blur(dapi.astype(np.float32), 9.0), 0, 65535).astype(np.uint16)
        gfp = np.clip(_gaussian_blur(gfp.astype(np.float32), 9.0), 0, 65535).astype(np.uint16)
        rfp = np.clip(_gaussian_blur(rfp.astype(np.float32), 9.0), 0, 65535).astype(np.uint16)
    for ch, arr in (("DAPI", dapi), ("GFP", gfp), ("RFP", rfp)):
        Image.fromarray(arr).save(outdir / f"{field}_{ch}.tif", compression="tiff_deflate")
    return len(nuclei)


def main(outroot: str):
    root = Path(outroot)
    imgs = root / "images"
    imgs.mkdir(parents=True, exist_ok=True)
    meta_rows, qc_rows = [], []
    for (field, well, cond, rep, scale, status, reason) in FIELDS:
        make_field(field, cond, rep, scale, status, reason, imgs)
        meta_rows.append({
            "Field": field, "Well": well, "Condition": cond, "Replicate": rep,
            "PixelSize_um": scale,
            "DAPI_file": f"images/{field}_DAPI.tif",
            "GFP_file": f"images/{field}_GFP.tif",
            "RFP_file": f"images/{field}_RFP.tif",
        })
        qc_rows.append({"Field": field, "status": status, "reason": reason if reason else "-"})
    with open(root / "field_metadata.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(meta_rows[0].keys()))
        w.writeheader(); w.writerows(meta_rows)
    with open(root / "qc_flags.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["Field", "status", "reason"])
        w.writeheader(); w.writerows(qc_rows)
    notes = (
        "Nuclear translocation assay - image export notes\n"
        "Each field has three 16-bit grayscale TIFF channels: DAPI (nuclei), GFP (translocating reporter), "
        "RFP (constitutive nuclear reference). Pixel size differs between microscope configurations; always use "
        "PixelSize_um from field_metadata.csv. Fields with qc_status=fail in qc_flags.csv must be excluded from "
        "all analyses and documented in the QC sheet.\n"
    )
    (root / "experiment_notes.txt").write_text(notes)


if __name__ == "__main__":
    import sys
    main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/fluor_data")
