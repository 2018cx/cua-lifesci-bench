#!/usr/bin/env python3
"""Deterministic Mendelian-randomization result CSVs for the Calc task."""
from pathlib import Path

HERE = Path(__file__).resolve().parent

LIVER = [
    # gene, OR, lo, hi, p
    ("SERPINA1", 1.05, 0.92, 1.20, 0.47),
    ("HSD17B13", 0.83, 0.74, 0.93, 0.0012),
    ("MTARC1", 0.97, 0.88, 1.07, 0.55),
    ("PNPLA3", 1.34, 1.18, 1.52, 0.00008),
    ("TM6SF2", 1.12, 0.99, 1.27, 0.071),
]
KIDNEY = [
    ("UMOD", 1.28, 1.14, 1.44, 0.00031),
    ("SHROOM3", 1.04, 0.94, 1.15, 0.41),
    ("GATM", 0.96, 0.87, 1.06, 0.44),
    ("MUC1", 1.41, 1.22, 1.63, 0.00002),
    ("DAB2", 0.88, 0.79, 0.98, 0.021),
    ("SLC34A1", 1.07, 0.96, 1.19, 0.23),
]


def write(path: Path, rows: list[tuple]) -> None:
    lines = ["gene,OR,lo,hi,p"]
    lines += [f"{g},{or_},{lo},{hi},{p}" for g, or_, lo, hi, p in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    write(HERE / "mr_liver.csv", LIVER)
    write(HERE / "mr_kidney.csv", KIDNEY)
    print("wrote MR CSVs into", HERE)
