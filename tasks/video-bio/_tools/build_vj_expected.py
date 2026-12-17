import sys, os, csv, json, shutil, subprocess, tarfile
from pathlib import Path
sys.path.insert(0, '/repo')
sys.path.insert(0, '/repo/tasks/video-bio/_tools')
from task_configs import IMAGEJ, build_description
from runners.video_imagej_family import _macro_maker_source, _post_source, SPECS
from runners.gui_native_lib import parse_roi_zip
REPO = Path('/repo')
SLUGS = list(IMAGEJ.keys())
for slug in SLUGS:
    cfg = dict(IMAGEJ[slug]); cfg['description'] = build_description(cfg)
    data = Path('/home/cua/data'); out = Path('/home/cua/out')
    if data.exists(): shutil.rmtree(data)
    if out.exists(): shutil.rmtree(out)
    data.mkdir(parents=True); (out/'imagej').mkdir(parents=True)
    with tarfile.open(REPO/'tasks/video-bio'/slug/'assets'/'inputs.tar.gz') as tf:
        tf.extractall(data)
    Path('/tmp/video_common.py').write_text((REPO/'runners/video_common.py').read_text())
    Path('/tmp/make_macro.py').write_text(_macro_maker_source(cfg))
    subprocess.run(['python3','/tmp/make_macro.py'], check=True)
    r = subprocess.run(['xvfb-run','-a','java','-jar','/usr/share/java/ij.jar','-macro','/tmp/solve.ijm'],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
    Path('/tmp/build_ij.log').write_text(r.stdout.decode(errors='ignore'))
    Path('/tmp/post_imagej.py').write_text(_post_source(cfg))
    subprocess.run(['python3','/tmp/post_imagej.py'], check=True)
    stxt = (out/'summary.csv').read_text()
    rr = [x for x in csv.reader(stxt.splitlines()) if any(y.strip() for y in x)]
    hdr = rr[0]
    rows = []
    spec = SPECS[cfg['variant']]
    for raw in rr[1:]:
        d = {}
        for i,h in enumerate(hdr):
            v = raw[i]
            if h in spec['num']:
                try: v = float(v)
                except Exception: pass
            d[h]=v
        rows.append(d)
    fields = list(csv.DictReader(open(data/'fields.csv')))
    px = {f['Field']: float(f.get('PixelSize_um') or 0.5) for f in fields}
    field_counts = {}
    roi_mean_area = {}
    roi_counts = {}
    for f in fields:
        field = f['Field']
        zpath = out/'imagej'/f'{field}_rois.zip'
        if zpath.exists():
            rois = [x for x in parse_roi_zip(zpath.read_bytes()) if x.get('valid')]
            roi_counts[field] = len(rois)
            if rois:
                roi_mean_area[field] = sum(x['area_px'] for x in rois)/len(rois)*(px[field]**2)
        if cfg['variant'] == 'ratio':
            c1 = out/'imagej'/f'{field}_C1.csv'
            if c1.exists():
                lines=[l for l in c1.read_text().splitlines() if l.strip()]
                field_counts[field] = max(0, len(lines)-1)
        else:
            rp = out/'imagej'/f'{field}_results.csv'
            if rp.exists():
                lines=[l for l in rp.read_text().splitlines() if l.strip()]
                field_counts[field] = max(0, len(lines)-1)
    exp = {'rows': rows, 'field_counts': field_counts, 'pixel_sizes': px,
           'roi_counts': roi_counts, 'roi_mean_area': roi_mean_area, 'variant': cfg['variant']}
    ref = REPO/'tasks/video-bio'/slug/'reference'/'expected.json'
    ref.parent.mkdir(parents=True, exist_ok=True)
    ref.write_text(json.dumps(exp, indent=2, ensure_ascii=False))
    print('OK', slug, 'rows', len(rows), 'checks', field_counts)
