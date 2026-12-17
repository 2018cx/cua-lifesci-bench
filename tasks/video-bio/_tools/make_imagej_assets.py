"""Generate deterministic assets for the 7 ImageJ video-derived tasks."""
import csv, io, math, tarfile
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path('/Users/max/codebase/rsi/cua-lifesci-bench')
BASE = ROOT / 'tasks/video-bio'

TASKS = [
    ('video-imagej-cell-count', 'count', 3, [0.5,0.5,0.5], False),
    ('video-imagej-intensity-area', 'intensity', 3, [0.5,0.5,0.5], True),
    ('video-imagej-roi-intensity', 'roi_intensity', 1, [0.5], False),
    ('video-fiji-batch-threshold', 'batch', 8, [0.65]*8, False),
    ('video-imagej-scale-density', 'scale', 4, [0.5,0.65,0.325,0.25], False),
    ('video-imagej-channel-ratio', 'ratio', 3, [0.5,0.5,0.5], True),
    ('video-imagej-colony-confluence', 'confluence', 5, [0.5]*5, False),
]

def draw_objects(arr, rng, n, radius=(5,8), amp=(170,240), bg=18+0):
    H, W = arr.shape
    for _ in range(n):
        for _try in range(50):
            cx = rng.uniform(18, W-18); cy = rng.uniform(18, H-18)
            rx = rng.uniform(*radius); ry = rx * rng.uniform(0.85,1.15)
            if all((cx-x)**2+(cy-y)**2 > (rx+rr+5)**2 for x,y,rr in placed):
                break
        else:
            continue
        placed.append((cx,cy,max(rx,ry)))
        yy, xx = np.mgrid[0:H, 0:W]
        rho = ((xx-cx)/rx)**2 + ((yy-cy)/ry)**2
        prof = 1.0/(1.0+np.exp((np.sqrt(rho)-1.0)*10.0))
        arr[:] = np.clip(arr + prof * rng.uniform(*amp), 0, 255).astype(np.uint8)
    return placed

def make_field(rng, W=256, H=256, n=28, radius=(5,8), objects=None, ratio_mode=False):
    bg = int(rng.integers(14, 28))
    base = np.full((H, W), bg, dtype=np.float32)
    xx, yy = np.meshgrid(np.arange(W), np.arange(H))
    base += 6*np.sin(xx/40.0) + 4*np.cos(yy/55.0)
    base = np.clip(base, 0, 255).astype(np.uint8)
    placed = []
    if objects is None:
        count = n
        objs = []
        for _ in range(count*80):
            if len(objs) >= count: break
            cx = rng.uniform(18, W-18); cy = rng.uniform(18, H-18)
            rx = rng.uniform(*radius); ry = rx*rng.uniform(0.85,1.15)
            if all((cx-x)**2+(cy-y)**2 > (rx+max(rx0,ry0)+4)**2 for x,y,rx0,ry0 in objs):
                objs.append((cx,cy,rx,ry))
    else:
        objs = [(cx,cy,rx,rx) for cx,cy,rx in objects]
    c1 = base.astype(np.float32).copy()
    c2 = base.astype(np.float32).copy() if ratio_mode else None
    ratios = []
    for cx,cy,rx,ry in objs:
        y0=max(0,int(cy-rx*2)); y1=min(H,int(cy+rx*2+1)); x0=max(0,int(cx-rx*2)); x1=min(W,int(cx+rx*2+1))
        sy, sx = np.mgrid[y0:y1, x0:x1]
        rho = np.sqrt(((sx-cx)/rx)**2 + ((sy-cy)/ry)**2)
        prof = 1.0/(1.0+np.exp((rho-1.0)*10.0))
        amp1 = rng.uniform(120, 190)
        c1[y0:y1,x0:x1] += prof * amp1
        if c2 is not None:
            rr = rng.uniform(0.6, 1.5)
            ratios.append(rr)
            c2[y0:y1,x0:x1] += prof * min(250, amp1 * rr)
    c1 = np.clip(c1 + rng.normal(0, 1.5, (H,W)), 0, 255).astype(np.uint8)
    if c2 is not None:
        c2 = np.clip(c2 + rng.normal(0, 1.5, (H,W)), 0, 255).astype(np.uint8)
    return c1, c2, objs, ratios

def make_tar(task_slug, variant, n_fields, scales, chart):
    rng = np.random.default_rng(9000 + sum(ord(c) for c in task_slug))
    task_dir = BASE / task_slug / 'assets'
    task_dir.mkdir(parents=True, exist_ok=True)
    tmp = Path('/tmp/vj_assets') / task_slug
    imgdir = tmp / 'images'
    imgdir.mkdir(parents=True, exist_ok=True)
    rows = []
    rois_rows = []
    for i in range(n_fields):
        field = f'Field{i+1:02d}'
        scale = scales[i]
        if variant == 'roi_intensity':
            c1, _, objs, _ = make_field(rng, n=18, radius=(7,11))
            Image.fromarray(c1).save(imgdir / f'{field}.tif')
            img_c1 = f'images/{field}.tif'
            for rid, (x, y, w, h) in enumerate([(20,20,60,50),(120,30,70,60),(30,140,80,60),(150,140,60,70)], 1):
                rois_rows.append({'ROI_ID':f'ROI{rid}','Field':field,'X':x,'Y':y,'Width':w,'Height':h})
            rows.append({'Field':field,'Image_C1':img_c1,'Image_C2':'','PixelSize_um':scale,'Group':'HScore','QC_Status':'pass'})
        elif variant == 'ratio':
            c1, c2, objs, ratios = make_field(rng, n=int(rng.integers(18, 28)), radius=(5,8), ratio_mode=True)
            Image.fromarray(c1).save(imgdir / f'{field}_C1.tif')
            Image.fromarray(c2).save(imgdir / f'{field}_C2.tif')
            rows.append({'Field':field,'Image_C1':f'images/{field}_C1.tif','Image_C2':f'images/{field}_C2.tif','PixelSize_um':scale,'Group':f'Dose{int(rng.integers(1,4))}','QC_Status':'pass'})
        elif variant == 'intensity':
            c1, _, objs, _ = make_field(rng, n=int(rng.integers(16, 26)), radius=(6,10))
            Image.fromarray(c1).save(imgdir / f'{field}.tif')
            rows.append({'Field':field,'Image_C1':f'images/{field}.tif','Image_C2':'','PixelSize_um':scale,'Group':'GFP','QC_Status':'pass'})
        elif variant == 'confluence':
            c1, _, objs, _ = make_field(rng, n=int(rng.integers(24, 42)), radius=(5,9))
            Image.fromarray(c1).save(imgdir / f'{field}.tif')
            rows.append({'Field':field,'Image_C1':f'images/{field}.tif','Image_C2':'','PixelSize_um':scale,'Group':'Colony','QC_Status':'pass'})
        else:
            radius = (4,6) if scale < 0.4 else (5,8)
            c1, _, objs, _ = make_field(rng, n=int(rng.integers(16, 28)), radius=radius)
            Image.fromarray(c1).save(imgdir / f'{field}.tif')
            rows.append({'Field':field,'Image_C1':f'images/{field}.tif','Image_C2':'','PixelSize_um':scale,'Group':('Control' if i%2==0 else 'Treated'),'QC_Status':'pass'})
    with open(tmp/'fields.csv','w',newline='') as f:
        w=csv.DictWriter(f, fieldnames=['Field','Image_C1','Image_C2','PixelSize_um','Group','QC_Status']); w.writeheader(); w.writerows(rows)
    if rois_rows:
        with open(tmp/'rois.csv','w',newline='') as f:
            w=csv.DictWriter(f, fieldnames=['ROI_ID','Field','X','Y','Width','Height']); w.writeheader(); w.writerows(rois_rows)
    (tmp/'experiment_notes.txt').write_text(f'Video-derived ImageJ task {task_slug}; variant={variant}; fields={n_fields}.\n')
    out_tar = task_dir / 'inputs.tar.gz'
    with tarfile.open(out_tar,'w:gz') as tf:
        for p in sorted(tmp.rglob('*')):
            if p.is_file(): tf.add(p, arcname=str(p.relative_to(tmp)))
    print(task_slug, 'assets', out_tar.stat().st_size)

for t in TASKS:
    make_tar(*t)
