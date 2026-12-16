#!/usr/bin/env python3
"""Generate deterministic synthetic SA-beta-gal micrograph placeholders.

Real microscopy images are licensed artifacts; for an offline, redistributable
benchmark we synthesize 8-bit grayscale TIFFs whose positive-pixel fraction is
known by construction. The ImageJ task checker validates the *exported* CSV
range, not these pixels, so the images only need to be valid openable TIFFs.
Run once; outputs field_A.tif / field_B.tif next to this script.
Requires: pip install pillow (already in the bench venv).
"""
from pathlib import Path
from PIL import Image
import random

HERE = Path(__file__).resolve().parent
W = H = 512


def make_field(name: str, positive_frac: float, seed: int) -> None:
    random.seed(seed)
    img = Image.new("L", (W, H), color=235)  # light background
    px = img.load()
    target = int(W * H * positive_frac)
    placed = 0
    while placed < target:
        x, y = random.randrange(W), random.randrange(H)
        if px[x, y] > 120:  # only paint background pixels
            px[x, y] = random.randrange(20, 70)  # dark blue-ish signal
            placed += 1
    img.save(HERE / name)


if __name__ == "__main__":
    make_field("field_A.tif", positive_frac=0.15, seed=20261215)
    make_field("field_B.tif", positive_frac=0.34, seed=20261216)
    print("wrote", HERE / "field_A.tif", HERE / "field_B.tif")
