"""Oracle preprocessing for the QuPath IHC task (runs inside the sandbox)."""
from __future__ import annotations
import csv
import json
import math
import statistics as st
from pathlib import Path

from PIL import Image, ImageDraw

DATA = Path('/home/cua/data')
OUT = Path('/home/cua/out')
TMP = Path('/tmp/oracle_work')
TMP.mkdir(parents=True, exist_ok=True)


def read_cases():
    rows = list(csv.DictReader(open(DATA / 'cases.csv', newline='')))
    out = {}
    for r in rows:
        name = Path(r['Image']).stem
        out[name] = {
            'Image': name, 'rel': r['Image'], 'CaseID': r['CaseID'].strip(),
            'Tissue': r['Tissue'].strip(), 'Marker': r['Marker'].strip(),
            'PixelSize_um': float(r['PixelSize_um']),
            'qc_status': r['qc_status'].strip(), 'qc_reason': r['qc_reason'].strip(),
        }
    return out


def make_overlay(cases):
    case = 'Case04'
    img = Image.open(DATA / cases[case]['rel']).convert('RGB')
    W, H = img.size
    scale = 1200.0 / W
    big = img.resize((1200, int(round(H * scale))), Image.LANCZOS).convert('RGBA')
    overlay = Image.new('RGBA', big.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    geo_path = OUT / 'exports' / 'geojson' / f'{case}.geojson'
    if geo_path.exists():
        g = json.loads(geo_path.read_text())
        feats = g.get('features', g if isinstance(g, list) else [])
        for f in feats:
            props = f.get('properties', {})
            geom = f.get('geometry', {})
            otype = props.get('objectType')
            cls = (props.get('classification') or {}).get('name', '')
            coords = geom.get('coordinates', [])
            if otype == 'annotation':
                if geom.get('type') == 'Polygon':
                    rings = coords
                elif geom.get('type') == 'MultiPolygon':
                    rings = [ring for poly in coords for ring in poly]
                else:
                    rings = []
                for ring in rings:
                    pts = [(x * scale, y * scale) for x, y in ring]
                    if len(pts) > 1:
                        draw.line(pts + [pts[0]], fill=(0, 200, 80, 255), width=3)
            elif otype in ('cell', 'detection') and geom.get('type') == 'Polygon':
                ring = coords[0] if coords else []
                pts = [(x * scale, y * scale) for x, y in ring]
                if len(pts) >= 3:
                    color = (235, 50, 50, 90) if cls == 'Positive' else (60, 110, 235, 90)
                    draw.polygon(pts, fill=color, outline=(color[0], color[1], color[2], 230))
    merged = Image.alpha_composite(big, overlay).convert('RGB')
    merged.save(OUT / 'qupath_overlay.png')


def main():
    cases = read_cases()
    rows = list(csv.DictReader(open(OUT / 'exports' / 'ihc_measurements.csv', newline='')))
    cells = []
    for r in rows:
        img_name = r.get('Image', '').strip()
        if img_name not in cases:
            # measurement export may append .tif or path; normalise
            base = Path(img_name).stem
            img_name = base if base in cases else img_name
        if img_name not in cases or cases[img_name]['qc_status'] == 'fail':
            continue
        c = cases[img_name]
        cls = (r.get('Classification') or r.get('Class') or '').strip()
        if cls not in ('Positive', 'Negative'):
            continue
        try:
            area = float(r['Nucleus: Area'])
            dab = float(r['Nucleus: DAB OD mean'])
            hem = float(r['Nucleus: Hematoxylin OD mean'])
        except Exception:
            continue
        cells.append({
            'CaseID': c['CaseID'], 'Image': img_name, 'Tissue': c['Tissue'],
            'Marker': c['Marker'], 'Classification': cls,
            'Area_um2': area, 'DAB_OD_Mean': dab, 'Hematoxylin_OD_Mean': hem,
        })

    case_rows = []
    for name in sorted(cases):
        if cases[name]['qc_status'] == 'fail':
            continue
        cr = [x for x in cells if x['Image'] == name]
        pos = [x['DAB_OD_Mean'] for x in cr if x['Classification'] == 'Positive']
        neg = [x['DAB_OD_Mean'] for x in cr if x['Classification'] == 'Negative']
        allv = [x['DAB_OD_Mean'] for x in cr]
        n = len(cr)
        case_rows.append({
            'CaseID': cases[name]['CaseID'], 'Image': name, 'Tissue': cases[name]['Tissue'],
            'Total_Cells': n, 'Positive_Cells': len(pos), 'Negative_Cells': len(neg),
            'Positive_Pct': round(100.0 * len(pos) / n, 4) if n else 0.0,
            'Mean_DAB_All': round(st.mean(allv), 5) if allv else 0.0,
            'Mean_DAB_Positive': round(st.mean(pos), 5) if pos else 0.0,
            'Mean_DAB_Negative': round(st.mean(neg), 5) if neg else 0.0,
        })

    total_cells = sum(r['Total_Cells'] for r in case_rows)
    total_pos = sum(r['Positive_Cells'] for r in case_rows)
    total_neg = sum(r['Negative_Cells'] for r in case_rows)
    all_dab = [x['DAB_OD_Mean'] for x in cells]
    pcts = [r['Positive_Pct'] for r in case_rows]
    hi = max(case_rows, key=lambda r: r['Positive_Pct'])
    lo = min(case_rows, key=lambda r: r['Positive_Pct'])
    cohort = [
        ('Valid_Cases', len(case_rows)),
        ('Total_Cells', total_cells),
        ('Total_Positive_Cells', total_pos),
        ('Total_Negative_Cells', total_neg),
        ('Pooled_Positive_Pct', round(100.0 * total_pos / total_cells, 4)),
        ('Mean_Case_Positive_Pct', round(st.mean(pcts), 4)),
        ('Highest_Case', hi['CaseID']),
        ('Highest_Positive_Pct', hi['Positive_Pct']),
        ('Lowest_Case', lo['CaseID']),
        ('Lowest_Positive_Pct', lo['Positive_Pct']),
        ('Mean_DAB_All_Across_Cells', round(st.mean(all_dab), 5)),
    ]
    qc_rows = []
    for name in sorted(cases):
        c = cases[name]
        qc_rows.append({'CaseID': c['CaseID'], 'Image': name,
                        'QC_Status': c['qc_status'],
                        'QC_Reason': c['qc_reason'] if c['qc_reason'] else '-'})
    valid_count = sum(1 for c in cases.values() if c['qc_status'] != 'fail')
    excluded_count = len(cases) - valid_count
    make_overlay(cases)
    stats = {
        'cells': cells, 'case_summary': case_rows, 'cohort': cohort,
        'qc_table': qc_rows, 'valid_count': valid_count,
        'excluded_count': excluded_count,
        'cases_meta': {k: v for k, v in cases.items()},
    }
    (TMP / 'ihc_stats.json').write_text(json.dumps(stats, indent=1))
    print('prepared ihc', len(cells), 'cells,', len(case_rows), 'cases')


if __name__ == '__main__':
    main()
