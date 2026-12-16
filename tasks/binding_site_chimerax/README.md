# binding_site_chimerax

**Task:** open `/home/cua/data/6LU7.pdb` in ChimeraX, find all chain-A protein
residues within the cutoff of the N3 inhibitor, keep only those residues'
atoms, and save them to `/home/cua/out/binding_site.pdb`.

## 6LU7 / N3 note

6LU7 (SARS-CoV-2 main protease in complex with inhibitor N3) is the classic
PDB entry, but in the current RCSB file the N3 inhibitor is a peptide-like
ligand spanning **chain C** (residues `02J`, `ALA 2`, `VAL 3`, `LEU 4`,
`PJE 5`, `010 6`), not a residue named `N3`. The task keeps "N3" as the
logical ligand name but selects it by chain C; the oracle restricts the
protein side to chain A.

## Variants (anti-memorization + dual-granularity goals)

| variant | cutoff | prompt |
|---|---|---|
| 0 | 5.0 Å | intent |
| 1 | 4.0 Å | intent |
| 2 | 5.0 Å | step |

Expected residue sets are precomputed offline by `make_reference.py` from the
PDB coordinates (any heavy-atom distance <= cutoff to any chain-C atom):
4.0 Å -> 22 residues, 5.0 Å -> 26 residues (`reference/6LU7_N3_*.json`).

## Checker

`evaluate_task` parses the returned PDB and compares only the
`(chain, resseq)` residue set (Jaccard):

- exact set match -> 1.0
- otherwise -> `0.5 * Jaccard` (anti-stuffing cap)
- any HETATM residue (waters/ligand) in the saved file -> 0.25
- missing/empty file -> 0.0

## Environment

`main.py` declares `image: ghcr.io/lifesci-bench/chimerax:1.8`, `kind: vm`
(OpenGL desktop software needs a real display). That image is **not built or
published yet**; the task compiles and passes unit tests, but its oracle has
not been executed inside a live ChimeraX VM. `oracle.cxc` records the
intended ChimeraX batch commands.

## Tests

`.venv/bin/pytest tasks/binding_site_chimerax/test_task.py -q` (checker logic
with a mock session; no sandbox or ChimeraX needed).
