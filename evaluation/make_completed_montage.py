#!/usr/bin/env python3
"""Compose a large evidence montage from real trajectory screenshots of the 8 evaluated strict GUI-only tasks."""
from __future__ import annotations
import json, os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path('/Users/max/codebase/rsi/cua-lifesci-bench')
RUN = Path('/Users/max/.local/share/cua-bench/runs/1c0c3d73')
OUT = ROOT/'evaluation'/'results'/'completed_gui_only_tasks_montage.png'
TASKS = [
    ('imagej-fluor-batch-report', 'ImageJ/Fiji + GIMP + LibreOffice'),
    ('qupath-ihc-full-workflow', 'QuPath 0.6.0 + LibreOffice'),
    ('video-imagej-cell-count', 'ImageJ/Fiji + LibreOffice'),
    ('video-fiji-batch-threshold', 'Fiji/ImageJ + LibreOffice'),
    ('video-igv-chr22-review', 'IGV + LibreOffice'),
    ('video-igv-lead-locus', 'IGV + LibreOffice'),
    ('video-igv-multi-locus-panel', 'IGV + GIMP + LibreOffice'),
    ('video-gimp-fluorescence-panel', 'GIMP + LibreOffice'),
]
FONT_R='/System/Library/Fonts/Supplemental/Arial.ttf'
FONT_B='/System/Library/Fonts/Supplemental/Arial Bold.ttf'
def font(sz, bold=False):
    try: return ImageFont.truetype(FONT_B if bold else FONT_R, sz)
    except Exception: return ImageFont.load_default()

def to_img(p: Path):
    return Image.open(p).convert('RGB')

def frames_of(slug):
    d = RUN/f'{slug}_v0'
    data = json.loads((d/'trajectory.json').read_text())
    steps = data.get('steps') or []
    frames = []
    for i, st in enumerate(steps):
        obs = st.get('observation') or {}
        for rr in (obs.get('results') or []):
            for it in (rr.get('content') or []):
                if isinstance(it, dict) and it.get('type') == 'image':
                    p = it.get('source', {}).get('path')
                    if p:
                        ip = d/p
                        if not ip.exists(): ip = Path(p)
                        if ip.exists(): frames.append((i+1, ip))
    return data, frames

def pick(frames, n_total):
    # choose representative frames near 40% and 88% of the trajectory timeline
    if not frames: return []
    def nearest(frac):
        target = int(frac*(n_total-1))
        return min(frames, key=lambda x: abs(x[0]-target))
    a = nearest(0.42); b = nearest(0.88)
    return [a, b] if a[1] != b[1] else [a]

def main():
    W = 2480
    header_h = 150
    cols = 2
    rows = 4
    cell_w = 1160
    cell_h = 450
    gap = 40
    canvas_w = 60*2 + cols*cell_w + (cols-1)*gap
    canvas_h = header_h + rows*cell_h + (rows-1)*30 + 80
    img = Image.new('RGB', (canvas_w, canvas_h), (246, 248, 252))
    d = ImageDraw.Draw(img)
    d.rectangle([0,0,canvas_w,8], fill=(224,93,112))
    d.text((60, 32), 'LifeScience-Med CUABench 1.0 — Strict GUI-Only Evaluated Tasks', font=font(40, True), fill=(22,30,48))
    d.text((62, 86), 'Real trajectory screenshots from the released snapshot: 8 / 20 tasks evaluated  ·  reward 0.000 on all 8  ·  3-hour wall-clock cap  ·  zero terminal violations  ·  Oracle 20/20', font=font(21), fill=(90,104,130))
    for idx, (slug, software) in enumerate(TASKS):
        data, frames = frames_of(slug)
        picked = pick(frames, len(data.get('steps') or []))
        reward = None
        try: reward = data.get('final_metrics', {}).get('extra', {}).get('reward')
        except Exception: pass
        col = idx % cols; row = idx // cols
        x = 60 + col*(cell_w+gap); y = header_h + row*(cell_h+30)
        d.rounded_rectangle([x, y, x+cell_w, y+cell_h], radius=16, fill=(255,255,255), outline=(210,218,234), width=2)
        # header within cell
        d.text((x+20, y+14), slug, font=font(25, True), fill=(24,32,50))
        d.text((x+20, y+50), f'{software}   ·   reward {reward if reward is not None else 0.0:.3f}   ·   {len(data.get("steps") or [])} steps', font=font(17), fill=(98,110,134))
        fw, fh = 548, 330
        for j, (step, fp) in enumerate(picked[:2]):
            im = to_img(fp); im.thumbnail((fw, fh), Image.LANCZOS)
            px = x + 18 + j*(fw+16); py = y + 88
            img.paste(im, (px + (fw-im.width)//2, py + (fh-im.height)//2))
            d.rectangle([px, py, px+fw, py+fh], outline=(224,230,240), width=2)
            label = ('mid-run' if j == 0 else 'late-run') + f'  ·  step {step}'
            d.rectangle([px, py+fh-26, px+190, py+fh], fill=(24,32,50))
            d.text((px+8, py+fh-23), label, font=font(14, True), fill=(245,247,252))
    d.text((60, canvas_h-42), 'No evaluated task completed the required multi-application deliverable set; partial screenshot evidence only. Remaining 12 tasks were still running or awaiting infrastructure retry at snapshot time.', font=font(17), fill=(98,110,134))
    img.save(OUT, optimize=True)
    print('wrote', OUT, img.size, OUT.stat().st_size)

if __name__ == '__main__':
    main()
