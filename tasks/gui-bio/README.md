# GUI-first bioinformatics tasks (`tasks/gui-bio/`)

Ten research-grade tasks rebuilt so that the **primary work is done in scientific desktop
GUI applications** (ImageJ, PyMOL, IGV, GIMP, LibreOffice Calc/Writer/Impress); scripts are
only a small supporting part. Each task ships deterministic assets, a reference oracle,
a partial-credit file checker and 5 offline contract tests.

All tasks use the custom image `localhost:5000/lifesci-gui:1.1` (built from
`images/lifesci-gui/Dockerfile`, based on `ghcr.io/trycua/linux:24.04`, with PyMOL 2.5.0,
ImageJ 1.54g, IGV 2.17.3, GIMP 2.10.36, LibreOffice 24.2, UGENE, Xvfb/XFCE).

| Slug | GUI software | Deliverables | Workflow |
|---|---|---|---|
| imagej-nuclei-count | ImageJ | nuclei_results.csv, nuclei_overlay.png, summary.json | D6 |
| imagej-western-blot | ImageJ + LibreOffice Calc | blot_quant.csv, blot_chart.ods, summary.json | D6, P3 |
| pymol-6lu7-pocket | PyMOL | pocket_residues.csv, pocket.png, pocket.pse, summary.json | D1, D6 |
| pymol-tp53-hotspots | PyMOL | hotspots.csv, hotspot_map.png, hotspot_map.pse, summary.json | D1, D6 |
| igv-lead-snp-review | IGV | lead_snp.json, igv_review.png, igv_session.xml | D4, T8 |
| gimp-figure-panel | GIMP | figure_panel.xcf, figure_panel.png, panel_report.json | D6, T8 |
| calc-target-prioritization | LibreOffice Calc | target_ranking.csv, target_dashboard.ods, shortlist.json | T1, T8 |
| calc-clinical-survival-report | LibreOffice Calc + Writer | km_curve.csv, km_summary.json, subgroup_response.csv, clinical_report.ods, clinical_report.odt | P9, P11 |
| calc-drug-admet-dashboard | LibreOffice Calc | drug_profile.csv, repurposing_candidates.csv, admet_dashboard.ods, summary.json | P1, P3 |
| impress-study-deck | LibreOffice Impress | study_deck.odp | T8, P11 |

## Image build (host has network)

```bash
docker run -d -p 5000:5000 --name locreg registry:2
cd images/lifesci-gui
docker build --progress=plain -t localhost:5000/lifesci-gui:1.1 .
docker push localhost:5000/lifesci-gui:1.1
```

## Run oracle / tests

```bash
.venv/bin/pytest -q tasks/gui-bio
.venv/bin/cb run tasks/gui-bio/<slug> --runtime runc
```

All 10 oracles pass in the real sandbox (reward=1.0; 17-80 s each); see
`evaluation/results/gui_bio_oracle.json`.