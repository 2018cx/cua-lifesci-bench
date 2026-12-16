"""lifesci-bench: ligand binding-pocket residue extraction (ChimeraX).

Task: open /home/cua/data/6LU7.pdb in ChimeraX, find the protein residues of
chain A within a cutoff distance of the N3 inhibitor, keep only those residues'
atoms, and save them to /home/cua/out/binding_site.pdb.

Note on 6LU7: in the current RCSB PDB file the N3 inhibitor is a peptide-like
ligand spanning chain C (residues 02J, ALA 2, VAL 3, LEU 4, PJE 5, 010 6), not a
single residue named "N3". The task instruction (and oracle) therefore selects
the ligand by chain C and restricts the protein side to chain A. Expected
residue sets for 4.0/5.0 A are precomputed offline in reference/.
"""

import asyncio
import json
from pathlib import Path

import cua_bench as cb

HERE = Path(__file__).parent
IN_DIR, OUT_DIR = "/home/cua/data", "/home/cua/out"

# 3 variants: swap cutoff, swap prompt granularity (intent / step).
VARIANTS = [
    {"pdb": "6LU7", "chain": "A", "ligand": "N3", "ligand_chain": "C", "cutoff": 5.0, "granularity": "intent"},
    {"pdb": "6LU7", "chain": "A", "ligand": "N3", "ligand_chain": "C", "cutoff": 4.0, "granularity": "intent"},
    {"pdb": "6LU7", "chain": "A", "ligand": "N3", "ligand_chain": "C", "cutoff": 5.0, "granularity": "step"},
]


def _desc(v: dict) -> str:
    if v["granularity"] == "intent":
        return (
            f"在 ChimeraX 中打开 {IN_DIR}/{v['pdb']}.pdb，找出 {v['chain']} 链上与配体 "
            f"{v['ligand']} 距离 {v['cutoff']} Å 以内的所有蛋白残基，只保留这些残基的原子，"
            f"保存为 {OUT_DIR}/binding_site.pdb。"
        )
    return (
        f"1) 打开 {IN_DIR}/{v['pdb']}.pdb；2) 选中配体 {v['ligand']}（6LU7 中为 C 链拟肽配体）；"
        f"3) 选中 {v['chain']} 链上距其 {v['cutoff']} Å 内的 protein 残基；"
        f"4) 把选中部分保存为 {OUT_DIR}/binding_site.pdb。"
    )


def _residue_keys(pdb_text: str) -> tuple[set, set]:
    """Return (ATOM residue set, HETATM residue set); keys are (chain, resseq)."""
    atom, het = set(), set()
    for line in pdb_text.splitlines():
        if line.startswith("ATOM"):
            try:
                atom.add((line[21].strip(), int(line[22:26])))
            except ValueError:
                continue
        elif line.startswith("HETATM"):
            try:
                het.add((line[21].strip(), int(line[22:26])))
            except ValueError:
                continue
    return atom, het


@cb.tasks_config
def tasks() -> list[cb.Task]:
    return [
        cb.Task(
            task_id=f"binding_site_{v['pdb']}_{v['cutoff']}_{v['granularity']}",
            description=_desc(v),
            metadata=v,
            computer={
                "provider": "native",
                "setup_config": {
                    "os_type": "linux",
                    "image": "ghcr.io/lifesci-bench/chimerax:1.8",
                    "kind": "vm",
                },
            },
        )
        for v in VARIANTS
    ]


@cb.setup_task(split="train")
async def setup(task_cfg: cb.Task, session: cb.DesktopSession) -> None:
    v = task_cfg.metadata
    await session.run_command(f"mkdir -p {IN_DIR} {OUT_DIR}", check=False)
    await session.write_bytes(
        f"{IN_DIR}/{v['pdb']}.pdb", (HERE / "assets" / f"{v['pdb']}.pdb").read_bytes()
    )
    # Launch a GUI instance so the task is solvable by screen + mouse/keyboard.
    await session.run_command(
        f"nohup chimerax --gui {IN_DIR}/{v['pdb']}.pdb > /tmp/chimerax.log 2>&1 &",
        check=False,
    )
    await asyncio.sleep(8)


@cb.solve_task(split="train")
async def solve(task_cfg: cb.Task, session: cb.DesktopSession) -> None:
    """Oracle: run ChimeraX's own batch script (no GUI), proving solvability."""
    v = task_cfg.metadata
    cxc = (
        f"open {IN_DIR}/{v['pdb']}.pdb\n"
        f"select protein & /{v['chain']} & /{v['ligand_chain']} :<{v['cutoff']}\n"
        f"save {OUT_DIR}/binding_site.pdb sel\n"
        "exit\n"
    )
    await session.write_file("/tmp/oracle.cxc", cxc)
    await session.run_command("chimerax --nogui --exit --script /tmp/oracle.cxc", check=False)


@cb.evaluate_task(split="train")
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    v = task_cfg.metadata
    ref_file = HERE / "reference" / f"{v['pdb']}_{v['ligand']}_{v['cutoff']}.json"
    expected = {tuple(x) for x in json.loads(ref_file.read_text())}

    out = await session.run_command(f"cat {OUT_DIR}/binding_site.pdb", check=False)
    text = out.get("stdout", "") if isinstance(out, dict) else str(out)
    if not text.strip():
        return [0.0]

    atom, het = _residue_keys(text)
    # Waters/ligand written into the binding-site file = constraint violated.
    if het:
        return [0.25]

    inter, union = len(atom & expected), len(atom | expected)
    jaccard = inter / union if union else 0.0
    return [1.0 if jaccard >= 1.0 else round(0.5 * jaccard, 3)]
