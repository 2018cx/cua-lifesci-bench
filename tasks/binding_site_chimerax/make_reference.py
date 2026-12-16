#!/usr/bin/env python3
"""Compute reference binding-site residue sets for 6LU7 (chain A protein)
within 4.0 / 5.0 A of the N3 inhibitor (chain C in the remediated PDB entry).
Writes reference/6LU7_N3_{4.0,5.0}.json as [[chain, resseq], ...].
"""
import json, math
from pathlib import Path

HERE = Path(__file__).resolve().parent
pdb = (HERE / "assets" / "6LU7.pdb").read_text().splitlines()

lig = []
for l in pdb:
    if l.startswith(("ATOM", "HETATM")) and l[21] == "C":
        lig.append((float(l[30:38]), float(l[38:46]), float(l[46:54])))

res = {}
for l in pdb:
    if l.startswith("ATOM") and l[21] == "A":
        key = (l[21], int(l[22:26]))
        res.setdefault(key, []).append((float(l[30:38]), float(l[38:46]), float(l[46:54])))

mins = {k: min(math.dist(a, b) for a in atoms for b in lig) for k, atoms in res.items()}
for cut in (4.0, 5.0):
    sel = sorted([[c, n] for (c, n), d in mins.items() if d <= cut], key=lambda x: x[1])
    out = HERE / "reference" / f"6LU7_N3_{cut}.json"
    out.write_text(json.dumps(sel, indent=2) + "\n")
    print(cut, len(sel), out)
