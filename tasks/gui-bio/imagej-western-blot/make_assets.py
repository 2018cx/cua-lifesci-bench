#!/usr/bin/env python3
"""Synthetic 4-lane western blot TIFF (target + loading control) for ImageJ/Calc task."""
import json, math, random
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"; ASSETS.mkdir(exist_ok=True)
REF = HERE / "reference"; REF.mkdir(exist_ok=True)
random.seed(20261216)

W, H = 420, 320
img = Image.new("L", (W, H), 236)
d = ImageDraw.Draw(img)
lanes = ["L1", "L2", "L3", "L4"]
amps_t = [1.0, 1.8, 0.55, 1.3]   # target band strength
amps_c = [1.0, 1.0, 1.0, 1.0]    # loading control equal
xs = [60, 160, 260, 360]
for x, at, ac in zip(xs, amps_t, amps_c):
    # draw a soft rectangular band with darkness proportional to amplitude
    for dy in range(-9, 10):
        shade = int(240 - (40 + 110 * at) * math.exp(-(dy / 5.0) ** 2))
        d.line([(x - 30, 105 + dy), (x + 30, 105 + dy)], fill=max(10, shade))
    for dy in range(-9, 10):
        shade = int(240 - (40 + 110 * ac) * math.exp(-(dy / 5.0) ** 2))
        d.line([(x - 30, 215 + dy), (x + 30, 215 + dy)], fill=max(10, shade))
# slight background speckle
for _ in range(1500):
    d.point((random.randrange(W), random.randrange(H)), fill=random.choice([228, 232, 240]))
img.save(ASSETS / "blot.tif")
with open(ASSETS / "lanes.csv", "w", newline="", encoding="utf-8") as fh:
    fh.write("lane,label\n")
    for l in lanes:
        fh.write(f"{l},{l} sample\n")

ratios = {l: round(t / c, 4) for l, t, c in zip(lanes, amps_t, amps_c)}
norm = {l: round(r / ratios["L1"], 4) for l, r in ratios.items()}
exp = {"lanes": lanes, "ratios": norm, "top_lane": max(norm, key=lambda k: norm[k]), "top_ratio": max(norm.values()),
       "band_rows_y": {"target": 105, "loading": 215}, "image_size": [W, H]}
(REF / "expected.json").write_text(json.dumps(exp, indent=2) + "\n")
print("wrote blot.tif", exp)
