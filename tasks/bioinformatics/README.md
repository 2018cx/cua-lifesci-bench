# LifeSci-CUA bioinformatics workflow tasks (10 end-to-end tasks)

Ten research-grade, multi-step bioinformatics analysis tasks built in the
cua-bench native task format. Every task comes with deterministic inputs,
a reference oracle (`solve_task`), a privileged file-based checker
(`evaluate_task` with partial credit), and offline contract tests.

All tasks run offline on the canonical `ghcr.io/trycua/linux:24.04` image
using **Python 3.12 standard library only** (the base image has no numpy/
pandas/scipy). Data are deterministic synthetic datasets with planted signals,
except `variant-effect-annotation` (real UniProt P04637 TP53 sequence) and
`pocket-druggability-6lu7` (real RCSB PDB 6LU7 structure).

| # | Task directory | PharmaCUA workflow | Inputs | Deliverables | Core analysis |
|---|---|---|---|---|---|
| 1 | `rna-de-enrichment` | D3 Transcriptome | counts.csv (30 genes x 12 samples), samples.csv, pathways.json | deg.csv, enrichment.csv, summary.json | CPM, log2(CPM+1), Welch t-test, BH FDR, hypergeometric pathway enrichment |
| 2 | `scrna-marker-annotation` | D4 Single-cell | expression.csv (30 cells x 24 genes), clusters.csv, marker_panel.json | cluster_markers.csv, cluster_annotations.csv, summary.json | cluster mean/detection, marker_score, top-5 markers, marker-panel cell-type annotation |
| 3 | `gwas-risk-stratification` | D2/D8 Genetics/stratification | gwas_summary.csv (24 SNPs), gene_coords.csv, cohort_genotypes.csv (20 patients) | risk_loci.csv, prs.csv, summary.json | genome-wide significance, LD clumping (250 kb), nearest-gene mapping, PRS, risk groups |
| 4 | `ppi-disease-module` | D7 Mechanism/network | ppi_edges.csv, disease_genes.csv, pathways.json | disease_module.csv, hub_genes.csv, pathway_enrichment.csv, summary.json | candidate-induced subgraph, largest seed component, degree hubs, pathway enrichment |
| 5 | `target-prioritization` | T1/T8 Target prioritization | evidence.csv (18 genes, 6 evidence columns) | target_ranking.csv, shortlist.json, summary.json | eligibility filter, min-max normalization, weighted composite, top-10 shortlist, top evidence |
| 6 | `target-constraint-specificity` | T2/T3 Constraint/expression | constraint.csv, expression.csv (5 tissues) | target_specificity.csv, candidates.json, summary.json | Tau tissue specificity, LOEUF/Liver/Tau eligibility, ranked candidates |
| 7 | `variant-effect-annotation` | T4/T5 Variant/structure | protein.fasta (TP53), domains.csv, variants.csv, aa_properties.csv | variant_annotations.csv, prioritized.json, summary.json | HGVS parsing, reference check, domain mapping, physicochemical delta score, priority tiers |
| 8 | `pocket-druggability-6lu7` | T6 Druggability | 6LU7.pdb (real complex) | pocket_residues.csv, pocket_summary.json | chain-C ligand contacts, 4.5 A pocket, H-bond pairs, hydrophobic/polar classification, score/verdict |
| 9 | `drug-target-selectivity` | P1/P3 Drug-target evidence | drug_properties.csv, drug_target_affinity.csv, target_disease.csv | drug_profile.csv, repurposing_candidates.csv, summary.json | pChEMBL, primary target, selectivity fold, druglike filter, repurposing ranking |
| 10 | `clinical-cohort-survival` | P9/P11 Clinical/post-market | patients.csv (60 patients) | km_curve.csv, km_summary.json, subgroup_response.csv | Kaplan-Meier curves, median OS, S(180), log-rank test, response/AE rates, biomarker subgroups |

## Running

```bash
cd /Users/max/codebase/rsi/cua-lifesci-bench
.venv/bin/cb run tasks/bioinformatics/<slug> --runtime runc   # oracle validation
.venv/bin/pytest tasks/bioinformatics -q                      # 50 contract tests
```

Each task's `main.py` contains the full instruction (公式/字段/排序规则/
并列规则均显式给出), the reference implementation, and the checker.
`make_assets.py` regenerates that task's deterministic inputs.
