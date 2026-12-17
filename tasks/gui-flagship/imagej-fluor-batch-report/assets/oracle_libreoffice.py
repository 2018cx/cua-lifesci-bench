"""Oracle LibreOffice builder (runs inside the sandbox with python3-uno).

Builds fluorescence_analysis.ods (formulas + bar chart + QC sheet) and
fluorescence_report.odt (headings, results table, embedded GIMP figure) over
UNO from /tmp/oracle_work/oracle_stats.json.
"""
from __future__ import annotations
import json
import os
import subprocess
import time
from pathlib import Path

import uno
from com.sun.star.awt import Rectangle
from com.sun.star.beans import PropertyValue

OUT = Path("/home/cua/out")
STATS = Path("/tmp/oracle_work/oracle_stats.json")
PORT = 2099


def start_office():
    env = dict(os.environ)
    env["HOME"] = "/tmp"
    p = subprocess.Popen(
        ["soffice", "--headless", "--invisible", "--norestore", "--nologo",
         "--nofirststartwizard", f"--accept=socket,host=127.0.0.1,port={PORT};urp;"],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    local = uno.getComponentContext()
    resolver = local.ServiceManager.createInstanceWithContext(
        "com.sun.star.bridge.UnoUrlResolver", local)
    ctx = None
    for _ in range(90):
        try:
            ctx = resolver.resolve(
                f"uno:socket,host=127.0.0.1,port={PORT};urp;StarOffice.ComponentContext")
            break
        except Exception:
            time.sleep(1)
    if ctx is None:
        raise RuntimeError("could not connect to soffice")
    desktop = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
    return p, ctx, desktop


def put(sheet, addr, value=None, formula=None):
    c = sheet.getCellRangeByName(addr)
    if formula is not None:
        c.Formula = formula
    elif isinstance(value, str):
        c.String = value
    elif isinstance(value, bool):
        c.Value = 1.0 if value else 0.0
    elif isinstance(value, (int, float)):
        c.Value = float(value)
    elif value is None:
        c.String = ""
    else:
        c.String = str(value)


def build_ods(ctx, desktop, st):
    doc = desktop.loadComponentFromURL("private:factory/scalc", "_blank", 0, ())
    sheets = doc.Sheets
    sheets.getByIndex(0).Name = "Cells"
    for name in ("FieldSummary", "ConditionSummary", "QC"):
        sheets.insertNewByName(name, sheets.Count)
    cells_s = sheets.getByName("Cells")
    fs_s = sheets.getByName("FieldSummary")
    cs_s = sheets.getByName("ConditionSummary")
    qc_s = sheets.getByName("QC")

    cell_headers = ["Field", "Well", "Condition", "Replicate", "Nucleus_ID",
                    "Area_um2", "Circularity", "Mean_GFP", "Mean_RFP",
                    "Normalized_GFP", "GFP_Positive"]
    for j, h in enumerate(cell_headers):
        put(cells_s, f"{chr(65 + j)}1", h)
    for i, row in enumerate(st["cells"]):
        r = i + 2
        vals = [row["Field"], row["Well"], row["Condition"], row["Replicate"],
                row["Nucleus_ID"], row["Area_um2"], row["Circularity"],
                row["Mean_GFP"], row["Mean_RFP"]]
        for j, v in enumerate(vals):
            put(cells_s, f"{chr(65 + j)}{r}", v)
        put(cells_s, f"J{r}", formula=f"=H{r}/I{r}")
        put(cells_s, f"K{r}", formula=f"=IF(J{r}>=1;1;0)")

    fs_headers = ["Field", "Condition", "Replicate", "Valid_Nuclei", "Mean_Area_um2",
                  "Mean_Normalized_GFP", "SD_Normalized_GFP", "SEM_Normalized_GFP",
                  "Positive_Pct"]
    for j, h in enumerate(fs_headers):
        put(fs_s, f"{chr(65 + j)}1", h)
    ranges = st["field_cell_ranges"]
    for i, row in enumerate(st["field_summary"]):
        r = i + 2
        f = row["Field"]
        put(fs_s, f"A{r}", f)
        put(fs_s, f"B{r}", row["Condition"])
        put(fs_s, f"C{r}", row["Replicate"])
        put(fs_s, f"D{r}", formula=f"=COUNTIF(Cells.A2:A1000;A{r})")
        put(fs_s, f"E{r}", formula=f"=AVERAGEIF(Cells.A2:A1000;A{r};Cells.F2:F1000)")
        put(fs_s, f"F{r}", formula=f"=AVERAGEIF(Cells.A2:A1000;A{r};Cells.J2:J1000)")
        s0, s1 = ranges[f]
        put(fs_s, f"G{r}", formula=f"=STDEV(Cells.J{s0}:J{s1})")
        put(fs_s, f"H{r}", formula=f"=G{r}/SQRT(D{r})")
        put(fs_s, f"I{r}", formula=f"=100*SUMIF(Cells.A2:A1000;A{r};Cells.K2:K1000)/D{r}")

    cs_headers = ["Condition", "N_Fields", "N_Nuclei", "Mean_Normalized_GFP",
                  "SD_Field_Means", "SEM_Field_Means", "Fold_vs_Vehicle", "Positive_Pct"]
    for j, h in enumerate(cs_headers):
        put(cs_s, f"{chr(65 + j)}1", h)
    fs_index = {row["Field"]: i + 2 for i, row in enumerate(st["field_summary"])}
    cond_fields = st["condition_fields"]
    for i, row in enumerate(st["condition_summary"]):
        r = i + 2
        cond = row["Condition"]
        put(cs_s, f"A{r}", cond)
        put(cs_s, f"B{r}", formula=f"=COUNTIF(FieldSummary.B2:B9;A{r})")
        put(cs_s, f"C{r}", formula=f"=COUNTIF(Cells.C2:C1000;A{r})")
        put(cs_s, f"D{r}", formula=f"=AVERAGEIF(FieldSummary.B2:B9;A{r};FieldSummary.F2:F9)")
        rows_for_cond = [fs_index[f] for f in cond_fields[cond]]
        refs = ";".join(f"FieldSummary.F{x}" for x in rows_for_cond)
        put(cs_s, f"E{r}", formula=f"=STDEV({refs})")
        put(cs_s, f"F{r}", formula=f"=E{r}/SQRT(B{r})")
        put(cs_s, f"G{r}", formula=f"=D{r}/$D$2")
        put(cs_s, f"H{r}", formula=f"=100*SUMIF(Cells.C2:C1000;A{r};Cells.K2:K1000)/C{r}")

    qc_headers = ["Field", "Condition", "QC_Status", "QC_Reason"]
    for j, h in enumerate(qc_headers):
        put(qc_s, f"{chr(65 + j)}1", h)
    for i, row in enumerate(st["qc_table"]):
        r = i + 2
        put(qc_s, f"A{r}", row["Field"])
        put(qc_s, f"B{r}", row["Condition"])
        put(qc_s, f"C{r}", row["QC_Status"])
        put(qc_s, f"D{r}", row["QC_Reason"])
    put(qc_s, "A13", "Valid_Field_Count")
    put(qc_s, "B13", st["valid_count"])
    put(qc_s, "A14", "Excluded_Field_Count")
    put(qc_s, "B14", st["excluded_count"])

    # chart on ConditionSummary: condition names (A) vs mean normalized GFP (D)
    addr = uno.createUnoStruct("com.sun.star.table.CellRangeAddress")
    addr.Sheet = sheets.getByName("ConditionSummary").RangeAddress.Sheet
    addr.StartColumn = 0; addr.StartRow = 0; addr.EndColumn = 3; addr.EndRow = 4
    charts = cs_s.Charts
    charts.addNewByName("MeanNormalizedGFPChart", Rectangle(12000, 800, 14000, 9000), (addr,), True, True)
    chart = charts.getByName("MeanNormalizedGFPChart").getEmbeddedObject()
    diagram = chart.createInstance("com.sun.star.chart.BarDiagram")
    diagram.Vertical = True
    chart.setDiagram(diagram)
    chart.HasMainTitle = True
    chart.Title.String = "Mean Normalized GFP by Condition"
    chart.HasLegend = True
    try:
        chart.Diagram.XAxisTitle.String = "Condition"
        chart.Diagram.YAxisTitle.String = "Mean Normalized GFP"
    except Exception:
        pass
    props = (PropertyValue(Name="FilterName", Value="calc8"),)
    doc.storeAsURL((OUT / "fluorescence_analysis.ods").as_uri(), props)
    doc.close(True)


def build_odt(ctx, desktop, st):
    doc = desktop.loadComponentFromURL("private:factory/swriter", "_blank", 0, ())
    text = doc.Text
    cursor = text.createTextCursor()
    CC = uno.getConstantByName("com.sun.star.text.ControlCharacter.PARAGRAPH_BREAK")

    def add(s, style="Standard"):
        cursor.ParaStyleName = style
        text.insertString(cursor, s, False)
        text.insertControlCharacter(cursor, CC, False)
        cursor.ParaStyleName = "Standard"

    add("Multichannel Fluorescence Nuclear Translocation Report", "Title")
    add("Objective", "Heading 1")
    add("Quantify nuclear GFP translocation relative to constitutive nuclear RFP across eight QC-pass "
        "fields from four treatment conditions (two fields per condition), and summarize the dose response "
        "with a multi-panel GIMP figure and a Writer report.")
    add("Methods", "Heading 1")
    add("Nuclear segmentation was performed in ImageJ on 16-bit DAPI images after 8-bit conversion, "
        "rolling-ball background subtraction (radius 50 pixels), Gaussian blur (sigma 1.5), Otsu dark "
        "thresholding, binary conversion, watershed separation and Analyze Particles (30-400 um2, "
        "circularity 0.30-1.00, exclude on edges). Nuclei ROIs were saved per field and measured on GFP "
        "and RFP channels after rolling-ball background subtraction (radius 50 pixels). Normalized GFP was "
        "defined as Mean_GFP / Mean_RFP per nucleus; a nucleus was GFP-positive when normalized GFP >= 1.0. "
        "Pixel size (0.65 or 0.325 um/px) was taken per field from field_metadata.csv. Fields Field09 "
        "(out_of_focus) and Field10 (empty_field) failed QC and were excluded, leaving 8 valid fields and "
        f"{len(st['cells'])} nuclei. Tables, formulas and the bar chart were built in LibreOffice Calc; the "
        "colorized DAPI/GFP montage was assembled in GIMP.")
    add("Results", "Heading 1")
    cond_rows = st["condition_summary"]
    summary_bits = []
    for row in cond_rows:
        summary_bits.append(
            f"{row['Condition']}: {row['N_Fields']} fields, {row['N_Nuclei']} nuclei, mean normalized GFP "
            f"{row['Mean_Normalized_GFP']:.4f}, fold vs Vehicle {row['Fold_vs_Vehicle']:.4f}, "
            f"GFP-positive {row['Positive_Pct']:.2f}%.")
    add(" ".join(summary_bits))

    table = doc.createInstance("com.sun.star.text.TextTable")
    table.initialize(5, 5)
    text.insertTextContent(cursor, table, False)
    headers = ["Condition", "N_Nuclei", "Mean_Normalized_GFP", "Fold_vs_Vehicle", "Positive_Pct"]
    for j, h in enumerate(headers):
        table.getCellByName(f"{chr(65 + j)}1").String = h
    for i, row in enumerate(cond_rows):
        r = i + 2
        table.getCellByName(f"A{r}").String = row["Condition"]
        table.getCellByName(f"B{r}").String = str(row["N_Nuclei"])
        table.getCellByName(f"C{r}").String = f"{row['Mean_Normalized_GFP']:.4f}"
        table.getCellByName(f"D{r}").String = f"{row['Fold_vs_Vehicle']:.4f}"
        table.getCellByName(f"E{r}").String = f"{row['Positive_Pct']:.2f}"
    cursor.gotoEnd(False)

    # embedded GIMP figure
    fig = OUT / "fluorescence_figure.png"
    if fig.exists():
        provider = ctx.ServiceManager.createInstanceWithContext(
            "com.sun.star.graphic.GraphicProvider", ctx)
        props = (PropertyValue(Name="URL", Value=fig.as_uri()),)
        graphic = doc.createInstance("com.sun.star.text.TextGraphicObject")
        graphic.Graphic = provider.queryGraphic(props)
        graphic.Width = 16000
        graphic.Height = 5250
        try:
            graphic.AnchorType = uno.getConstantByName(
                "com.sun.star.text.TextContentAnchorType.AS_CHARACTER")
        except Exception:
            pass
        cursor.ParaStyleName = "Standard"
        text.insertTextContent(cursor, graphic, False)
        text.insertControlCharacter(cursor, CC, False)
        cursor.gotoEnd(False)
    add("Figure 1. Representative merged DAPI (blue) / GFP (green) fields for Vehicle, DrugX 10nM, "
        "DrugX 100nM and DrugY 1uM (assembled in GIMP).")

    add("Conclusions", "Heading 1")
    best = max(cond_rows, key=lambda r: r["Mean_Normalized_GFP"])
    veh = next(r for r in cond_rows if r["Condition"] == "Vehicle")
    drugx10 = next(r for r in cond_rows if r["Condition"] == "DrugX_10nM")
    add(f"DrugX induced a dose-dependent increase in nuclear GFP translocation: mean normalized GFP rose "
        f"from {veh['Mean_Normalized_GFP']:.4f} in Vehicle to {best['Mean_Normalized_GFP']:.4f} in "
        f"{best['Condition']} (fold vs Vehicle {best['Fold_vs_Vehicle']:.4f}; GFP-positive "
        f"{best['Positive_Pct']:.2f}%), with DrugX_10nM at {drugx10['Mean_Normalized_GFP']:.4f}. DrugY_1uM "
        "did not increase translocation above Vehicle. All reported values are cross-consistent with the "
        "Calc workbook fluorescence_analysis.ods and the ImageJ per-field results.")
    add("Software: ImageJ, LibreOffice Calc, LibreOffice Writer, GIMP.")
    props = (PropertyValue(Name="FilterName", Value="writer8"),)
    doc.storeAsURL((OUT / "fluorescence_report.odt").as_uri(), props)
    doc.close(True)


def main():
    st = json.loads(STATS.read_text())
    p, ctx, desktop = start_office()
    try:
        build_ods(ctx, desktop, st)
        build_odt(ctx, desktop, st)
    finally:
        try:
            desktop.terminate()
        except Exception:
            pass
        time.sleep(1)
        try:
            p.terminate()
        except Exception:
            pass
    print("libreoffice artifacts written")


if __name__ == "__main__":
    main()
