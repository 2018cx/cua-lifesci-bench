# Paper-code complex tasks (`tasks/paper-bio/`, 10 tasks)

All ten tasks are strictly screened, multi-method biology/chemistry tasks grounded in published open-source paper code, with bundled small data, deterministic checkers, and coding oracles. Old `tasks/repo-bio/` 10 tasks were removed after full migration.

| # | Slug | Source paper code | Methods + GUI/coding deliverables | Oracle |
|---|---|---|---|---|
|1|`vs-fixed-budget-benchmark`|beyond-the-score-vs-benchmark (MIT, `b1ee8ae0`)|5 targets × 20 VS integration strategies × 1/5/10% budget; 300-row benchmark, mean recall/precision summary, ODS chart + ODT report|1.0 (`c918b404`, 18.7s)|
|2|`plip-literature-interactions`|pharmai/plip (GPL-2.0, `2f4911d3`)|PLIP interactions on 1EVE/1H2T/1VSN literature-validated sites; JSON/CSV + PyMOL PNG/PSE + ODS/ODT|1.0 (`a37fadbb`, 26.4s)|
|3|`qsar-ecfp4-calibration`|beyond-the-score ML-QSAR notebook|AChE ECFP4 + 500-tree balanced RF + sigmoid cv=5 calibration + 100× bootstrap CI; metrics JSON, predictions CSV, bootstrap CSV, ODS/ODT|1.0 (`578d4335`, 43.5s)|
|4|`plip-halogen-interactions`|pharmai/plip|3PXF dual sites, 1P5E (halogen bonds), 2W0S (halogen/salt/pi); interactions JSON/CSV + PyMOL + ODS/ODT|1.0 (`0ddc545d`, 34.7s)|
|5|`vina-redock-1eve-plip`|AutoDock Vina + PLIP + 1EVE|Donepezil redocking (Vina seed42), RDKit CalcRMS 0.783 Å, PLIP docked interactions; complex PDB, JSON, ODS/ODT, PyMOL|1.0 (`b253a6c5`, 34.2s)|
|6|`vina-redock-1p5e-plip`|AutoDock Vina + PLIP + 1P5E|TBS redocking into CDK2, CalcRMS 1.790 Å, docked PLIP hbond 12 + halogen 10; JSON/complex/ODS/ODT/PyMOL|1.0 (`07302749`, 23.9s)|
|7|`mcs-virtual-screening-ppar`|beyond-the-score MCS_analysis.py|PPARγ Butina clustering + MCS similarity + Youden threshold + AUC/BEDROC/EF/precision/recall; JSON, score CSVs, ODS/ODT|1.0 (`5ff2a428`, 20.1s)|
|8|`qsar-egfr-herg-multitarget`|beyond-the-score ML-QSAR workflow|EGFR + hERG calibrated ECFP4 QSAR; 13 metrics per target, best target, ODS/ODT report|1.0 (`e1039f08`, 19.9s)|
|9|`vina-redock-1acj-plip`|AutoDock Vina + PLIP + 1ACJ|Tacrine redocking (Vina seed42), CalcRMS 3.422 Å, PLIP docked interactions; JSON/complex/ODS/ODT/PyMOL|1.0 (`b2bc36f1`, 25s)|
|10|`mcs-virtual-screening-herg`|beyond-the-score MCS_analysis.py|hERG Butina clustering + MCS similarity + Youden threshold + ranking metrics; JSON, score CSVs, ODS/ODT|1.0 (`e42a7f6b`, 18.8s)|

Default image: `localhost:5000/lifesci-gui:1.4` = GUI scientific stack (PyMOL, ImageJ, IGV, GIMP, LibreOffice, UGENE) + pinned Python (`rdkit==2026.9.3`, `plip==3.0.1`, `openbabel`, `autodock-vina 1.2.5`, `scikit-learn==1.6.1`, `scikit-image==0.26.0`, `lifelines==0.30.3`, `wfdb==6.3.0`, `biopython==1.88`).

Run: `.venv/bin/pytest -q tasks/paper-bio && .venv/bin/cb run tasks/paper-bio/<slug> --runtime runc`.

## Using a registry you control

Set `LIFESCI_DESKTOP_IMAGE` in the **host shell that invokes `cb`**. It must
name an image resolvable by the machine running the container runtime, not by
the guest desktop. A registry you already operate or have access to is
sufficient; the project does not publish a public image at the example address.

Build the existing Dockerfile from the repository root and push to a registry
you are authorized to write to (replace the example with your own):

```sh
IMAGE=registry.example.org/team/lifesci-gui:1.4
docker build -t "$IMAGE" images/lifesci-gui
docker push "$IMAGE"
export LIFESCI_DESKTOP_IMAGE="$IMAGE"
```

Build for the architecture of your runner. For repeatable runs, replace the
tag with the image's immutable `@sha256:…` digest after publishing it. Make
sure the runner has pull access; authenticate its runtime to private
registries separately. Check what the task resolves without starting a
desktop:

```sh
.venv/bin/cb run tasks/paper-bio/<slug> --runtime runc --dry-run
```

Unset the variable to use the existing local-registry default. This setting
does not change task instructions, scoring, or the image contents.
