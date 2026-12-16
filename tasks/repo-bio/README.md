# Repo-grounded pilot tasks (`tasks/repo-bio/`)

These 3 pilot tasks follow the repo-grounded construction strategy: **real public GitHub
repository data + the repository's own solution/tests as ground truth**, wrapped as
cua-bench tasks with GUI software + coding deliverables. Provenance is tracked in
`manifests/repo_task_sources.json`.

| Slug | Source repo (pinned commit) | GUI + code | Deliverables |
|---|---|---|---|
| `imagej-cell-colony-count` | imagej/ImageJ `d4fa7025` (Public Domain) | ImageJ | colony_results.csv, colony_overlay.png, summary.json |
| `wfdb-ecg-100-summary` | MIT-LCP/wfdb-python `a9292db1` (MIT) | wfdb + Calc | ecg_summary.json, rr_intervals.csv, ecg_plot.png, ecg_review.ods |
| `biopython-1a8o-structure-review` | biopython/biopython `6ba358c8` (Biopython/BSD) | Bio.PDB + PyMOL | structure_summary.json, residue_table.csv, structure.png, structure.pse |

Image: `localhost:5000/lifesci-gui:1.2` adds pinned Python packages
`numpy==2.2.6 pandas==2.2.3 scipy==1.15.3 scikit-learn==1.6.1 matplotlib==3.10.3
pillow==11.2.1 wfdb==6.3.0 biopython==1.88` on top of the GUI image (PyMOL, ImageJ, IGV,
GIMP, LibreOffice, UGENE).

## Run

```bash
.venv/bin/pytest -q tasks/repo-bio
.venv/bin/cb run tasks/repo-bio/<slug> --runtime runc
```

All 3 oracles pass in the real sandbox (reward=1.0, 20-23 s); see
`evaluation/results/repo_bio_oracle.json`.

## Adding another repo-grounded task

1. Pick a repo with a permissive license, a pinned commit, small bundled data and
   expected outputs/tests; record it in `manifests/repo_task_sources.json`.
2. Copy only the input data files into `assets/` (never copy the answer/test files into
   the sandbox). Put expected values in `reference/expected.json`.
3. Write `main.py` with self-contained Chinese instructions, `setup_task` copying inputs,
   `solve_task` reproducing the repo solution with pinned software, and a partial-credit
   deterministic checker.
4. Add `test_task.py` (5 contract tests), run pytest and a real-sandbox oracle.