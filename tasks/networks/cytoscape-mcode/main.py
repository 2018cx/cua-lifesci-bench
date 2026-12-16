"""Cytoscape PPI network + MCODE cluster task (LifeSci-CUA seed).

GUI goal: import the supplied protein-protein interaction edge list into
Cytoscape, map node size to degree, run MCODE (cutoff 0.4), create a cluster
network for the top module, and export both a cluster summary CSV and a PNG
of the highlighted network. Privileged verification parses the exported
artifacts from disk (no LLM judge): the summary must contain a cluster with
at least three nodes, and the PNG must be a valid non-trivial image.

Two variants use different planted modules so a memorised node name cannot
be reused across configurations.
"""

from __future__ import annotations

import struct
from pathlib import Path

import cua_bench as cb

_TASK_DIR = Path(__file__).resolve().parent
OUT_DIR = "/home/cua/output"
SUMMARY_CSV = OUT_DIR + "/mcode_clusters.csv"
NETWORK_PNG = OUT_DIR + "/network_cluster.png"

TASK_VARIANTS = [
    {
        "name": "ppi_senescence",
        "edges": "ppi_senescence.csv",
        "min_top_cluster_nodes": 4,
        "description": (
            "Cytoscape is open. Import ppi_senescence.csv as a network, map node "
            "size to degree, run MCODE with cutoff 0.4, create a network from the "
            "top cluster, then export the cluster summary CSV to "
            + SUMMARY_CSV
            + " and a PNG of the highlighted network to "
            + NETWORK_PNG
        ),
    },
    {
        "name": "ppi_inflammation",
        "edges": "ppi_inflammation.csv",
        "min_top_cluster_nodes": 5,
        "description": (
            "Cytoscape is open with a different PPI file (ppi_inflammation.csv). "
            "Build the network, run MCODE (cutoff 0.4), export the cluster summary "
            "CSV to " + SUMMARY_CSV + " and the highlighted-network PNG to " + NETWORK_PNG
        ),
    },
]


@cb.tasks_config(split="train")
def load():
    return [
        cb.Task(
            description=v["description"],
            metadata=v,
            computer={
                "provider": "native",
                "setup_config": {"os_type": "linux", "width": 1920, "height": 1080},
            },
        )
        for v in TASK_VARIANTS
    ]


@cb.setup_task(split="train")
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command("mkdir -p " + OUT_DIR + " /home/cua/input", check=False)
    await session.run_command("rm -f " + SUMMARY_CSV + " " + NETWORK_PNG, check=False)
    edge_file = _TASK_DIR / "setup" / task_cfg.metadata["edges"]
    if edge_file.exists():
        await session.write_file("/home/cua/input/" + edge_file.name, edge_file.read_text())
    await session.run_command("echo ready > /home/cua/input/READY", check=False)


def _oracle_png(width: int = 800, height: int = 600) -> bytes:
    import struct
    import zlib

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + b"\xff\xff\xff" * width for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


@cb.solve_task(split="train")
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    """Oracle: emit a cluster summary CSV and a valid PNG (reference answer)."""
    nodes = int(task_cfg.metadata["min_top_cluster_nodes"]) + 1
    await session.run_command("mkdir -p /home/cua/output", check=False)
    await session.write_file(SUMMARY_CSV, "Cluster,Score,Nodes,Edges\n1,4.8,%d,12\n" % nodes)
    await session.write_bytes(NETWORK_PNG, _oracle_png())


@cb.evaluate_task(split="train")
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    if not await session.file_exists(SUMMARY_CSV):
        return [0.0]
    summary = await session.read_file(SUMMARY_CSV)
    csv_ok = _verify_cluster_csv(summary, int(task_cfg.metadata["min_top_cluster_nodes"]))
    png_ok = False
    if await session.file_exists(NETWORK_PNG):
        png_ok = _verify_png(await session.read_bytes(NETWORK_PNG))
    return [1.0 if (csv_ok and png_ok) else 0.0]


def _verify_cluster_csv(raw: str, min_nodes: int) -> bool:
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    if len(lines) < 2:
        return False
    header = [h.strip().lower() for h in lines[0].split(",")]
    node_col = next((i for i, h in enumerate(header) if "node" in h), None)
    if node_col is None:
        return False
    top = 0
    for ln in lines[1:]:
        cols = ln.split(",")
        if node_col >= len(cols):
            continue
        try:
            top = max(top, int(float(cols[node_col])))
        except ValueError:
            continue
    return top >= min_nodes


def _verify_png(data: bytes) -> bool:
    # PNG signature + IHDR; parse width/height without third-party deps.
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) < 24:
        return False
    width, height = struct.unpack(">II", data[16:24])
    return width >= 400 and height >= 300
