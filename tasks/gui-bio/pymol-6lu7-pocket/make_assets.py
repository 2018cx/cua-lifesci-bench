#!/usr/bin/env python3
"""Build assets + reference for pymol-6lu7-pocket from the real 6LU7 PDB entry."""
import json, math, shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / 'binding_site_chimerax' / 'assets' / '6LU7.pdb'

def main():
    (HERE / 'assets').mkdir(parents=True, exist_ok=True)
    (HERE / 'reference').mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SRC, HERE / 'assets' / '6LU7.pdb')
    lines = (HERE / 'assets' / '6LU7.pdb').read_text().splitlines()
    lig = [(float(l[30:38]), float(l[38:46]), float(l[46:54])) for l in lines if l.startswith(('ATOM', 'HETATM')) and l[21] == 'C']
    res = {}
    for l in lines:
        if l.startswith('ATOM') and l[21] == 'A':
            key = (int(l[22:26]), l[17:20].strip(), l[21])
            res.setdefault(key, []).append((float(l[30:38]), float(l[38:46]), float(l[46:54])))
    rows = []
    for (num, name, chain), atoms in res.items():
        d = min(math.dist(a, b) for a in atoms for b in lig)
        if d <= 4.5:
            rows.append({'chain': chain, 'resnum': num, 'resname': name, 'min_dist': round(d, 2)})
    rows.sort(key=lambda r: r['resnum'])
    closest = min(rows, key=lambda r: r['min_dist'])
    out = {
        'pdb_id': '6LU7',
        'ligand_chain': 'C',
        'cutoff': 4.5,
        'n_pocket_residues': len(rows),
        'residues': rows,
        'closest_residue': closest['resname'] + str(closest['resnum']),
    }
    (HERE / 'reference' / 'expected.json').write_text(json.dumps(out, indent=2) + '\n')
    print(json.dumps({k: v for k, v in out.items() if k != 'residues'}))
    print('n =', len(rows))

if __name__ == '__main__':
    main()