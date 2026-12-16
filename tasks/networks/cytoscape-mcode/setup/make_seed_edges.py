#!/usr/bin/env python3
"""Generate deterministic PPI edge lists with a planted dense module.

Cytoscape/MCODE detects densely connected subgraphs; we build a sparse
background graph plus one tightly connected clique so the expected top cluster
is known a priori. Outputs are plain source,target CSVs Cytoscape imports
directly. Two files use disjoint protein names so variants cannot share a
memorised answer.
"""
from pathlib import Path
import random

HERE = Path(__file__).resolve().parent


def make_edges(path: Path, core_nodes: list[str], core_extra: int, seed: int) -> None:
    rng = random.Random(seed)
    edges: set[tuple[str, str]] = set()
    # Planted dense module: near-clique over the core nodes.
    for i, a in enumerate(core_nodes):
        for b in core_nodes[i + 1 :]:
            edges.add((a, b))
    # Sparse background: peripheral nodes with a few random links.
    peripheral = [f"BG{n}" for n in range(1, 16)]
    for a in peripheral:
        for _ in range(2):
            b = rng.choice(peripheral + core_nodes)
            if a != b:
                edges.add(tuple(sorted((a, b))))
    # A handful of extra core-internal links already covered by the clique.
    lines = ["source,target,interaction"]
    for a, b in sorted(edges):
        lines.append(f"{a},{b},pp")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    make_edges(
        HERE / "ppi_senescence.csv",
        core_nodes=["CDKN2A", "TP53", "RB1", "MDM2", "CDK4", "CCND1"][:5],
        core_extra=0,
        seed=20261215,
    )
    make_edges(
        HERE / "ppi_inflammation.csv",
        core_nodes=["TNF", "IL6", "NFKB1", "RELA", "JAK1", "STAT3", "IL1B"][:6],
        core_extra=0,
        seed=20261216,
    )
    print("wrote edge lists into", HERE)
