# Artifact-mode evaluation summary

Model: `deepseek-v4-1-flash-1214-261214` via codex CLI (Volcano Ark, Responses API).
Protocol: artifact-mode (no GUI); scored by each task's own checker.

| Instance | Score | Pass | Produced | Expected | Seconds |
|---|---|---|---|---|---|
| calc-mr-kidney | 1.00 | yes | mr_summary.ods | mr_summary.ods | 516.6 |
| calc-mr-liver | 1.00 | yes | mr_summary.ods | mr_summary.ods | 473.1 |
| clinical-allergy | 1.00 | yes | prescription.json | prescription.json | 9.9 |
| cytoscape-inflammation | 1.00 | yes | mcode_clusters.csv, network_cluster.png | mcode_clusters.csv, network_cluster.png | 472.9 |
| cytoscape-senescence | 1.00 | yes | mcode_clusters.csv, network_cluster.png | mcode_clusters.csv, network_cluster.png | 432.8 |
| imagej-fieldA | 1.00 | yes | sabgal_results.csv | sabgal_results.csv | 75.4 |
| imagej-fieldB | 1.00 | yes | sabgal_results.csv | sabgal_results.csv | 42.6 |

**Pass: 7/7** (binary full-credit); mean score = 1.00.

Not covered: 5 compiled ChimeraX tasks (checkers read live in-app state) and GUI-only capabilities.
