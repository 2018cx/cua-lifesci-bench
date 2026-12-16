#!/usr/bin/env python3
"""Prepare assets + expected results for pymol-tp53-hotspots from PDB 1TSR."""
import json, math, shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / 'assets' / '1TSR.pdb'
if not SRC.exists():
    SRC = Path('/tmp/1TSR.pdb')
SITES = [(175, 'R175'), (245, 'G245'), (248, 'R248'), (249, 'R249'), (273, 'R273'), (282, 'R282')]

def main():
    (HERE / 'assets').mkdir(parents=True, exist_ok=True)
    (HERE / 'reference').mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SRC, HERE / 'assets' / '1TSR.pdb')
    lines = (HERE / 'assets' / '1TSR.pdb').read_text().splitlines()
    ca = {}; resname = {}; dna = []
    for l in lines:
        if l.startswith('ATOM'):
            ch = l[21]; num = int(l[22:26]); name = l[12:16].strip()
            if ch == 'A':
                resname[num] = l[17:20].strip()
                if name == 'CA':
                    ca[num] = (float(l[30:38]), float(l[38:46]), float(l[46:54]))
            elif ch in ('E', 'F'):
                dna.append((float(l[30:38]), float(l[38:46]), float(l[46:54])))
    rows = []
    for num, site in SITES:
        x, y, z = ca[num]
        d = min(math.dist((x, y, z), p) for p in dna)
        rows.append({'site': site, 'chain': 'A', 'resnum': num, 'resname': resname[num], 'ca_x': round(x, 3), 'ca_y': round(y, 3), 'ca_z': round(z, 3), 'dna_min_dist': round(d, 2)})
    nearest = min(rows, key=lambda r: r['dna_min_dist'])
    exp = {'pdb_id': '1TSR', 'chain': 'A', 'n_hotspots': len(rows), 'hotspots': rows, 'closest_hotspot_to_dna': nearest['site']}
    (HERE / 'reference' / 'expected.json').write_text(json.dumps(exp, indent=2) + '\n')
    print({k: v for k, v in exp.items() if k != 'hotspots'})

if __name__ == '__main__':
    main()