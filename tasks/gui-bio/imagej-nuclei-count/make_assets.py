#!/usr/bin/env python3
"""Generate synthetic fluorescence nuclei micrograph for ImageJ task."""
import json, math, random
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"; ASSETS.mkdir(exist_ok=True)
REF = HERE / "reference"; REF.mkdir(exist_ok=True)
random.seed(20261216)

W = H = 512
img = Image.new("L", (W, H), 238)
d = ImageDraw.Draw(img)
# faint background noise (texture) so simple thresholding is still easy
for _ in range(1200):
    x, y = random.randrange(W), random.randrange(H)
    d.point((x, y), fill=random.choice([225, 230, 242]))
placed = []
radii = []
tries = 0
while len(placed) < 30 and tries < 5000:
    tries += 1
    r = random.uniform(4.5, 8.5)
    x = random.uniform(r + 8, W - r - 8)
    y = random.uniform(r + 8, H - r - 8)
    if any((x - px) ** 2 + (y - py) ** 2 < (r + pr + 6) ** 2 for px, py, pr in placed):
        continue
    placed.append((x, y, r))
    radii.append(r)
    d.ellipse([x - r, y - r, x + r, y + r], fill=35)
# add an elongated artifact and 5 tiny noise specks that should be excluded by size filter
d.rectangle([430, 30, 500, 36], fill=60)
for _ in range(5):
    x, y = random.randrange(20, 490), random.randrange(20, 490)
    d.ellipse([x, y, x + 2, y + 2], fill=70)

img.save(ASSETS / "nuclei.tif")
areas = [round(math.pi * r * r, 2) for r in radii]
expected = {
    "n_nuclei": len(placed),
    "areas": areas,
    "mean_area": round(sum(areas) / len(areas), 2),
    "min_area": round(min(areas), 2),
    "max_area": round(max(areas), 2),
    "size_filter_px2": [40, 300],
    "image_size": [W, H],
}
(REF / "expected.json").write_text(json.dumps(expected, indent=2) + "\n")
print("wrote", ASSETS / "nuclei.tif", "nuclei:", len(placed), "mean_area:", expected["mean_area"])
