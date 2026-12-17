#!/usr/bin/env python3
"""Build GUI-only input tables (pre-parsed VCF/PDB reference tables) for the video tasks."""
from __future__ import annotations
import csv, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
IGV = ROOT / 'tasks' / 'video-bio' / '_assets' / 'igv'
PYM = ROOT / 'tasks' / 'video-bio' / '_assets' / 'pymol'

# --- IGV variant table ---
lines = [l.rstrip('\n') for l in open(IGV / 'genotypes.vcf') if l.strip()]
hdr = [l for l in lines if l.startswith('#CHROM')][0].split('\t')
samples = hdr[9:]
recs = [l.split('\t') for l in lines if not l.startswith('#')]
regions = [('Region1', 36647140, 36653272), ('Region2', 36653272, 36659404), ('Region3', 36659404, 36665539)]

def info_get(r, key):
    for kv in r[7].split(';'):
        if kv.startswith(key + '='):
            return kv.split('=', 1)[1]
    return None

def af_raw(r):
    try:
        return float(info_get(r, 'AF'))
    except Exception:
        return -1.0

rows = []
for r in recs:
    chrom, pos, rsid, ref, alt = r[0], int(r[1]), r[2], r[3], r[4]
    af = af_raw(r)
    af_store = max(0.0, af) if af != -1.0 else 0.0
    snp = 1 if (len(ref) == 1 and all(len(x) == 1 for x in alt.split(','))) else 0
    reg = next((name for name, a, b in regions if a <= pos < b), '')
    dp = info_get(r, 'DP') or '0'
    rows.append({'rsid': rsid, 'chrom': chrom, 'pos': pos, 'ref': ref, 'alt': alt,
                 'info_af': af_store, 'info_dp': dp, 'region': reg, 'snp': snp})
cols = ['rsid','chrom','pos','ref','alt','info_af','info_dp','region','snp']
with open(IGV / 'variant_table.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
    for row in rows: w.writerow(row)

# lead / min coordinates for panel + chr22 review
best = None
for r in recs:
    af = af_raw(r); pos = int(r[1]); dp = int(info_get(r, 'DP') or 0)
    if best is None or af > best[0] or (af == best[0] and pos < best[1]):
        best = (af, pos, r, dp)
af, lead_pos, lead_rec, lead_dp = best
min_pos = min(int(r[1]) for r in recs)
with open(IGV / 'loci_targets.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['Metric', 'Value'])
    for k, v in [('Lead_rsid', lead_rec[2]), ('Lead_Pos', lead_pos), ('Lead_Start', lead_pos - 1000), ('Lead_End', lead_pos + 1000),
                 ('Lead_Review_Start', lead_pos - 1500), ('Lead_Review_End', lead_pos + 1500),
                 ('Min_Pos', min_pos), ('Min_Start', min_pos), ('Min_End', min_pos + 2000)]:
        w.writerow([k, v])

# sample stats from chr22-review expected
exp_chr = json.loads((ROOT / 'tasks/video-bio/video-igv-chr22-review/reference/expected.json').read_text())
with open(IGV / 'sample_stats.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['sample','n_alt_alleles','n_het','n_hom_alt','n_hom_ref','alt_fraction'])
    for s in exp_chr['sample_stats']:
        w.writerow([s['sample'], s['n_alt_alleles'], s['n_het'], s['n_hom_alt'], s['n_hom_ref'], s['alt_fraction']])
with open(IGV / 'lead_locus_guide.txt', 'w') as f:
    s = exp_chr['summary']
    f.write(f"lead_rsid={s['lead_rsid']}\nlead_pos={s['lead_pos']}\nlead_ref={s['lead_ref']}\nlead_alt={s['lead_alt']}\nlead_info_af={s['lead_info_af']}\nlead_info_dp={s['lead_info_dp']}\n")
    f.write(f"review_locus=22:{s['lead_pos']-1500}-{s['lead_pos']+1500}\n")

# PyMOL input reference tables
exp_clean = json.loads((ROOT / 'tasks/video-bio/video-pymol-clean-1eve/reference/expected.json').read_text())
with open(PYM / 'structure_stats_1eve.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['Metric','Value'])
    w.writerow(['Atoms', exp_clean['atoms']]); w.writerow(['Residues', exp_clean['residues']])
    w.writerow(['Chains','A']); w.writerow(['Removed_Waters', exp_clean['waters']])
for slug, name in [('video-pymol-pocket-1eve', 'pocket_residues_1eve.csv'), ('video-pymol-pocket-1p5e', 'pocket_residues_1p5e.csv')]:
    e = json.loads((ROOT / 'tasks/video-bio' / slug / 'reference/expected.json').read_text())
    with open(PYM / name, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['Chain','ResName','ResNum','MinDistance_A'])
        for r in e['residues']:
            w.writerow([r['Chain'], r['ResName'], r['ResNum'], r['MinDistance_A']])
print('variant rows', len(rows), 'lead', lead_pos, 'min', min_pos)
