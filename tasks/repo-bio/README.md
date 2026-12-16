# Repo-grounded bioinformatics tasks (`tasks/repo-bio/`, 10 tasks)

All ten tasks are built from **real public GitHub repositories**: input data comes from the
repository, expected values come from the repository's own library/tests/golden files or from
a pinned reference run of its example pipeline, and the task asks the agent to solve it with
**GUI software + coding**. Provenance (URL, pinned commit, license, source paths, expected
origin) is in `manifests/repo_task_sources.json`.

| Slug | Source repo (pinned commit) | GUI + coding | Deliverables |
|---|---|---|---|
| `imagej-cell-colony-count` | imagej/ImageJ `d4fa7025` | ImageJ | colony_results.csv, colony_overlay.png, summary.json |
| `wfdb-ecg-100-summary` | MIT-LCP/wfdb-python `a9292db1` | wfdb + Calc | ecg_summary.json, rr_intervals.csv, ecg_plot.png, ecg_review.ods |
| `biopython-1a8o-structure-review` | biopython/biopython `6ba358c8` | Bio.PDB + PyMOL | structure_summary.json, residue_table.csv, structure.png, structure.pse |
| `igv-chr22-variant-review` | igvteam/igv.js `816c6dfe` | IGV + Python + Calc | variant_summary.json, sample_stats.csv, variant_review.ods, igv_review.png, igv_session.xml |
| `pymol-2beg-dssp-review` | biopython/biopython `6ba358c8` | Bio.PDB.DSSP + PyMOL | secondary_structure.csv, dssp_summary.json, fibril.png, fibril.pse |
| `sklearn-breast-cancer-ml-dashboard` | scikit-learn/scikit-learn `107d174f` | scikit-learn + Calc | model_metrics.csv, feature_top10.csv, ml_summary.json, ml_dashboard.ods |
| `lifelines-lung-survival-report` | CamDavidsonPilon/lifelines `7a8fc34a` | lifelines + Calc/Writer | km_summary.json, sex_survival.csv, cox_model.csv, survival_plot.png, survival_report.ods/.odt |
| `gimp-mitosis-montage` | scikit-image/scikit-image `9d3d93d2` | scikit-image + GIMP | mitosis_metrics.json, panel_report.json, figure_panel.xcf, figure_panel.png |
| `imagej-embryos-analysis` | imagej/ImageJ `d4fa7025` | ImageJ + Calc/Writer | embryos_results.csv, embryos_overlay.png, embryos_summary.json, embryos_review.ods, embryos_report.odt |
| `impress-diabetes-regression-deck` | scikit-learn/scikit-learn `107d174f` | scikit-learn + Impress | regression_metrics.csv, regression_summary.json, diabetes_plot.png, study_deck.odp |

## Image

All tasks use `localhost:5000/lifesci-gui:1.3` (on top of PyMOL 2.5.0, ImageJ 1.54g,
IGV 2.17.3, GIMP 2.10.36, LibreOffice 24.2, UGENE), which pins:
`numpy==2.2.6 pandas==2.2.3 scipy==1.15.3 scikit-learn==1.6.1 matplotlib==3.10.3
pillow==11.2.1 wfdb==6.3.0 biopython==1.88 scikit-image==0.26.0 lifelines==0.30.3`.

## Run

```bash
.venv/bin/pytest -q tasks/repo-bio
.venv/bin/cb run tasks/repo-bio/<slug> --runtime runc
```

All 10 real-sandbox oracles pass (reward=1.0, 18-82 s each); see
`evaluation/results/repo_bio_oracle.json`.