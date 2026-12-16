# Strictly screened paper-code complex tasks (`tasks/paper-bio/`)

Migration from `tasks/repo-bio/` (10 older tasks) to 10 complex, multi-method, paper-code-grounded tasks. Old tasks are kept until all 10 replacements pass real-sandbox oracles; then they will be removed.

| # | Slug | Source paper code | Bio methods / GUI + coding | Status |
|---|---|---|---|---|
| 1 | `vs-fixed-budget-benchmark` | `elisabettatomarchio/beyond-the-score-vs-benchmark` (MIT, commit `b1ee8ae0`) | 5 targets × 20 virtual-screening integration strategies (docking + MCS + QSAR rank fusion, consensus, sequential funnels) at fixed 1%/5%/10% budgets, FP metrics; RDKit + Python + Calc/Writer; 300-row benchmark table | oracle 1.0 (run `c918b404`, 19s) |
| 2 | `plip-literature-interactions` | `pharmai/plip` (GPL-2.0, commit `2f4911d3`) | PLIP interaction profiling (H-bonds, salt bridges, π-stacking, π-cation, hydrophobic) on 1EVE/1H2T/1VSN literature-validated complexes + PyMOL PNG/PSE + Calc/Writer report | oracle 1.0 (run `a37fadbb`, 26s) |
| 3-10 | pending strict screening/build | beyond-the-score QSAR/MCS modules, PLIP+AutoDock Vina docking, MOSES molecular generation metrics, DeepPurpose DTI, further target-discovery repos | to be built | pending |

Image: `localhost:5000/lifesci-gui:1.4` adds pinned `rdkit==2026.9.3`, `plip==3.0.1`, `openbabel`/`python3-openbabel`, `autodock-vina 1.2.5` on top of the scientific GUI image.

Run: `.venv/bin/pytest -q tasks/paper-bio && .venv/bin/cb run tasks/paper-bio/<slug> --runtime runc`.