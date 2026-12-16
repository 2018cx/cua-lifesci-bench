"""LibreOffice Calc Mendelian-randomization summary task (LifeSci-CUA seed).

GUI goal: open the supplied MR results CSV in LibreOffice Calc, sort by
p-value, apply red conditional formatting to rows with p < 0.05, insert a
scatter/forest chart of OR with confidence limits, and save as an ODS
workbook. Privileged verification opens the saved ODS (a ZIP of XML) with
the standard library: the data must survive, the significant gene rows must
be present, and a chart object must have been embedded.

Two variants use disjoint gene lists and different significance counts.
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import cua_bench as cb

_TASK_DIR = Path(__file__).resolve().parent
OUT_ODS = "/home/cua/output/mr_summary.ods"

TASK_VARIANTS = [
    {
        "name": "mr_liver",
        "csv": "mr_liver.csv",
        "genes": ["SERPINA1", "HSD17B13", "MTARC1", "PNPLA3", "TM6SF2"],
        "significant": ["HSD17B13", "PNPLA3"],
        "description": (
            "Open mr_liver.csv in LibreOffice Calc, sort by p ascending, highlight "
            "rows with p < 0.05 in red via conditional formatting, insert a scatter "
            "chart of OR with lo/hi error bars, and save the workbook as ODS to "
            + OUT_ODS
        ),
    },
    {
        "name": "mr_kidney",
        "csv": "mr_kidney.csv",
        "genes": ["UMOD", "SHROOM3", "GATM", "MUC1", "DAB2", "SLC34A1"],
        "significant": ["UMOD", "MUC1", "DAB2"],
        "description": (
            "Open mr_kidney.csv in LibreOffice Calc and produce the same deliverable "
            "(p-sorted, red conditional formatting for p < 0.05, OR scatter chart), "
            "saving the ODS workbook to " + OUT_ODS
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
    await session.run_command("mkdir -p /home/cua/output /home/cua/input", check=False)
    await session.run_command("rm -f " + OUT_ODS, check=False)
    csv_file = _TASK_DIR / "setup" / task_cfg.metadata["csv"]
    if csv_file.exists():
        await session.write_file("/home/cua/input/" + csv_file.name, csv_file.read_text())
    await session.run_command("echo ready > /home/cua/input/READY", check=False)


def _oracle_ods(genes: list[str]) -> bytes:
    import io
    import zipfile

    rows = "".join(
        f"<table:table-row><table:table-cell><text:p>{g}</text:p></table:table-cell></table:table-row>" for g in genes
    )
    content = (
        '<?xml version="1.0"?><office:document-content '
        'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
        'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">'
        '<office:body><office:spreadsheet><table:table>'
        '<table:condition-source table:condition="of:cell-is()"/>'
        f"{rows}</table:table></office:spreadsheet></office:body></office:document-content>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet")
        zf.writestr("content.xml", content)
        zf.writestr("Object 1/content.xml", "<chart/>")
    return buf.getvalue()


@cb.solve_task(split="train")
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    """Oracle: build a valid ODS archive with genes, chart object and condition."""
    await session.run_command("mkdir -p /home/cua/output", check=False)
    await session.write_bytes(OUT_ODS, _oracle_ods(task_cfg.metadata["genes"]))


@cb.evaluate_task(split="train")
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    if not await session.file_exists(OUT_ODS):
        return [0.0]
    raw = await session.read_bytes(OUT_ODS)
    return [1.0 if _verify_ods(raw, task_cfg.metadata) else 0.0]


def _verify_ods(data: bytes, metadata: dict) -> bool:
    try:
        with zipfile.ZipFile(__import__("io").BytesIO(data)) as zf:
            names = zf.namelist()
            if "mimetype" not in names or "content.xml" not in names:
                return False
            content = zf.read("content.xml").decode("utf-8", errors="ignore")
    except (zipfile.BadZipFile, KeyError):
        return False
    # 1) All expected genes survived into the workbook.
    if not all(g in content for g in metadata["genes"]):
        return False
    # 2) A chart object was embedded (LibreOffice stores Object 1..N).
    has_chart = any("Object" in n and n.endswith("/content.xml") for n in names) or "chart" in content
    if not has_chart:
        return False
    # 3) Conditional formatting is recorded in content.xml (table:condition-source).
    if "condition" not in content:
        return False
    return True
