# GUI-first flagship tasks (`tasks/gui-flagship/`, 2 tasks)

Two deliberately long-horizon, multi-application, GUI-first scientific benchmark tasks
built around real native application state, deterministic bundled data, strict
partial-credit checkers, and verified oracles. Neither task can be passed by writing a
single file or hard-coding an answer: the checkers cross-validate native ImageJ/GIMP/
QuPath/LibreOffice artifacts against each other and against the bundled data.

| # | Task | Software chain | Core native state checked | Oracle |
|---|---|---|---|---|
| 1 | `imagej-fluor-batch-report` | ImageJ/Fiji + LibreOffice Calc + LibreOffice Writer + GIMP | ImageJ Results CSVs & ROI zip polygon areas; ODS formulas/cached values/chart; GIMP XCF named layers/offsets/text; exported PNG pixel channels; ODT headings/table/embedded figure/text numbers | reward 1.0 (run `a188c975`, 46s) |
| 2 | `qupath-ihc-full-workflow` | QuPath 0.6.0 + LibreOffice Calc + LibreOffice Writer | QuPath `project.qpproj` + per-image `data.qpdata`/`summary.json` class counts; QuPath measurements CSV; per-case GeoJSON tissue area & per-cell DAB measurements/classes; ODS formulas/chart; Writer table/embedded overlay/numbers | reward 1.0 (run `7fdc61bd`, 47s) |

Image: `localhost:5000/lifesci-gui:1.5` (built on 1.4) adds **QuPath 0.6.0** built from
the official v0.6.0 source for Linux aarch64 (`installDist`, bundled JavaFX 23 arm64,
OpenCV/native libs for linux-aarch64, launcher at `/opt/qupath/bin/QuPath`) and
`python3-uno` for UNO-driven LibreOffice artifact generation. The QuPath build uses the
pinned source archive `images/lifesci-gui/qupath-src-060.tar.gz` and
`images/lifesci-gui/patch_qupath_build.py` (mirror configuration + skipping javadoc
aggregation) and persists in the pushed local registry image.

Run:

```bash
cd cua-lifesci-bench
.venv/bin/pytest -q tasks/gui-flagship
.venv/bin/cb run tasks/gui-flagship/imagej-fluor-batch-report --runtime runc
.venv/bin/cb run tasks/gui-flagship/qupath-ihc-full-workflow --runtime runc
```

## 1. `imagej-fluor-batch-report`

**Workflow / difficulty.** 10 fields × 3 channels (30 16-bit TIFFs, 640×640), two
different pixel calibrations (0.65 and 0.325 µm/px), uneven illumination, elliptical
nuclei, touching doublets, border-touching nuclei, and two QC-fail fields
(`Field09/out_of_focus`, `Field10/empty_field`). Only 8 fields are valid (575 cells,
150 Vehicle, 138 DrugX_10nM, 135 DrugX_100nM, 152 DrugY_1uM). For every valid field the
agent must:

1. In ImageJ: set scale from per-field metadata, 8-bit convert, rolling-ball background
   subtraction (50 px), Gaussian blur (σ=1.5), Otsu dark threshold, binary mask,
   watershed, Analyze Particles (30–400 µm², circularity 0.30–1.00, exclude on edges),
   save ROI zip and ImageJ Results CSV.
2. Measure the same ROI set on background-subtracted GFP and RFP channels; save three
   aligned CSVs per field.
3. In Calc: build a 575-row `Cells` sheet with ratio and positivity formulas,
   `FieldSummary` (8 rows, formulas), `ConditionSummary` (4 conditions, formulas,
   fold-vs-Vehicle), `QC` sheet (fixed layout) and a real bar chart titled
   `Mean Normalized GFP by Condition`.
4. In GIMP: assemble a 1280×420 white canvas with four 320×320 colorized merged panels
   (DAPI blue, GFP green, red=0) at x=0/320/640/960, y=90, background layer plus exact
   layer names `*_merge`, `Label_*` and text labels; save layered XCF and flattened PNG.
5. In Writer: English report with Objective/Methods/Results/Conclusions, a Writer
   table of all conditions, numerical statements cross-consistent with the workbook,
   embedded GIMP figure.

**Strict checker highlights (partial credit weights).** ImageJ per-field native outputs
(0.25, including ROI polygon area vs DAPI CSV area cross-check), ODS Cells 0.12,
FieldSummary 0.10, ConditionSummary 0.10, chart 0.05, QC 0.03, XCF layers 0.12, PNG
pixel channel statistics per panel 0.08, ODT headings/table/text/figure 0.15. The XCF
parser reads real GIMP v011 layer headers/offsets/text parasites; the ODS parser reads
real LibreOffice cell values, formulas and embedded chart objects; the PNG decoder is
pure-stdlib (no Pillow dependency in the checker).

**Data provenance / reproducibility.** Deterministic generator
`assets/build_assets.py` (seed derived from field number) creates all TIFFs, metadata
and QC tables; `assets/fluor_inputs.tar.gz` is the shipped bundle. Oracle scripts:
`assets/oracle_prepare_outputs.py` and `assets/oracle_libreoffice.py`; the oracle
orchestration in `main.py` uses an ImageJ macro, GIMP Script-Fu batch and LibreOffice
UNO. Expected values: `reference/expected.json`; unit tests use
`reference/golden_artifacts.tar.gz`.

## 2. `qupath-ihc-full-workflow`

**Workflow / difficulty.** Five 960×720 0.5 µm/px brightfield H-DAB Ki67 IHC cases
(`Case01..Case05`, three Tumor, one Normal, one `empty_field` QC-fail) with irregular
tissue, internal tears/holes, ~190 separated nuclei per valid case, nuclear DAB
positivity fractions 56.0%, 31.1%, 9.9%, 78.9% (seeded 107, 59, 19, 153 positives;
191, 190, 192, 194 cells total 767). The agent must in QuPath 0.6.0:

1. Create a project containing all 5 images, set image type Brightfield (H-DAB) with
   default H-DAB stain vectors.
2. Run Tissue detection (threshold 235, 4 µm pixel size, min area 2000 µm², max fill
   300 µm², single annotation) and assign class `Tissue`.
3. Run Cell detection on the Tissue annotation with exact parameters (Optical density
   sum, 0.5 µm, background radius 8 µm, median 0, sigma 1.5 µm, min 10 µm², max 400 µm²,
   threshold 0.1, max background 2.0, expansion 5 µm, measurements on).
4. Classify each cell Positive if `Nucleus: DAB OD mean >= 0.30` else Negative.
5. Save the project so `data/<entryID>/summary.json` records `BRIGHTFIELD_H_DAB`,
   annotation class Tissue and Positive/Negative cell counts, and `data.qpdata` is
   written.
6. Export project measurements to `exports/ihc_measurements.csv` and per-case GeoJSON
   (annotations + cells with measurements) for Case01..Case04; export a Case04 overlay
   snapshot PNG.
7. In Calc build `Cells` (767 rows), `Cases` (4 rows, formulas D–J), `Cohort` (11
   metrics, numeric formulas), `QC` (5 cases + counts) and a bar chart titled
   `Positive Cell Percentage by Case`.
8. In Writer produce an English report with Objective/Methods/Results/Conclusions, a
   case table, cohort numbers, QC exclusion of Case05/P05 empty_field, and embedded
   QuPath overlay figure.

**Strict checker highlights (weights).** QuPath project native state 0.20 (project JSON
image list, per-entry `summary.json` class counts, `data.qpdata`, imageType), exported
measurements CSV 0.15, per-case GeoJSON tissue polygon area + cell count/classes/DAB
measurements 0.20, ODS Cells 0.08/Cases 0.06/Cohort 0.05/chart 0.03/QC 0.03, overlay
PNG 0.05, Writer report 0.15. Tolerances allow small segmentation variation while
rejecting wrong thresholds, wrong scale, missing tissue detection or fabricated values.

**Data provenance / reproducibility.** Deterministic generator
`assets/build_assets.py` (H-DAB OD synthesis using standard hematoxylin/DAB vectors;
seeded cases) and shipped `assets/ihc_inputs.tar.gz`. Oracle QuPath Groovy scripts:
`assets/qupath/create_project.groovy`, `analyze.groovy`,
`export_measurements.groovy`; LibreOffice/overlay: `assets/oracle_prepare_outputs.py`,
`assets/oracle_libreoffice.py`. Expected values: `reference/expected.json`; unit tests
use `reference/golden_artifacts.tar.gz`.

## Video / workflow inspiration (not redistributed)

The workflow structures were informed by local analysis of public Bilibili GUI
tutorials (downloaded only for analysis, not shipped): `BV1W6CEY6E7q` (ImageJ cell
counting), `BV1Xi4y1e77Z` (ImageJ mean fluorescence/area), `BV1ok4y1m7Ca` (Fiji batch
image processing), `BV1z9JGzYEMd` (QuPath pathology image analysis). All benchmark data
here are synthetic and deterministically generated; no third-party video or patient data
is included.
