#!/usr/bin/env python3
"""Generate 3 textured panel inputs for gimp-figure-panel (uses PIL on host)."""
import json, random
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent

def gradient(w, h, c1, c2):
    im = Image.new('RGB', (w, h))
    px = im.load()
    for y in range(h):
        t = y / (h - 1)
        col = tuple(int(c1[i] * (1 - t) + c2[i] * t) for i in range(3))
        for x in range(w):
            px[x, y] = col
    return im

def make_panels():
    random.seed(42)
    w = h = 480
    a = gradient(w, h, (232, 238, 245), (196, 210, 226))
    d = ImageDraw.Draw(a)
    for _ in range(26):
        cx, cy = random.randint(40, 440), random.randint(40, 440)
        r = random.randint(14, 30)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(40 + random.randint(0, 40), 55, 90), outline=(250, 250, 250), width=2)
    b = gradient(w, h, (20, 24, 30), (55, 65, 80))
    d = ImageDraw.Draw(b)
    for lane in range(4):
        x0 = 40 + lane * 105
        for band_y, intensity in ((110, 235), (300, 190)):
            d.rectangle([x0, band_y - 14, x0 + 78, band_y + 14], fill=(intensity, intensity, intensity))
            d.rectangle([x0 + 8, band_y - 8, x0 + 70, band_y + 8], fill=(255, 255, 255))
    c = gradient(w, h, (240, 244, 236), (206, 226, 210))
    d = ImageDraw.Draw(c)
    for i in range(6):
        d.arc([60 + i * 18, 60 + i * 10, 420 - i * 16, 420 - i * 10], start=20, end=320, fill=(46, 125, 92), width=7)
    d.rectangle([180, 180, 300, 300], outline=(200, 70, 60), width=10)
    for name, im in (('panel_A.png', a), ('panel_B.png', b), ('panel_C.png', c)):
        im.save(HERE / 'assets' / name)

def main():
    (HERE / 'assets').mkdir(parents=True, exist_ok=True)
    (HERE / 'reference').mkdir(parents=True, exist_ok=True)
    make_panels()
    panels = [
        {'label': 'A', 'source': 'panel_A.png', 'x': 40, 'y': 40, 'width': 520, 'height': 520},
        {'label': 'B', 'source': 'panel_B.png', 'x': 640, 'y': 40, 'width': 520, 'height': 520},
        {'label': 'C', 'source': 'panel_C.png', 'x': 40, 'y': 640, 'width': 520, 'height': 520},
    ]
    exp = {'canvas_width': 1200, 'canvas_height': 1200, 'panels': panels}
    (HERE / 'reference' / 'expected.json').write_text(json.dumps(exp, indent=2) + '\n')
    print('assets ready', [p['source'] for p in panels])

if __name__ == '__main__':
    main()