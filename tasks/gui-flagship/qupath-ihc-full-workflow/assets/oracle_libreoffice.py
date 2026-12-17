"""Oracle LibreOffice builder for the QuPath IHC task (python3-uno)."""
from __future__ import annotations
import json
import os
import subprocess
import time
from pathlib import Path

import uno
from com.sun.star.awt import Rectangle
from com.sun.star.beans import PropertyValue

OUT = Path('/home/cua/out')
STATS = Path('/tmp/oracle_work/ihc_stats.json')
PORT = 2099


def start_office():
    env = dict(os.environ)
    env['HOME'] = '/tmp'
    p = subprocess.Popen(
        ['soffice', '--headless', '--invisible', '--norestore', '--nologo',
         '--nofirststartwizard', f'--accept=socket,host=127.0.0.1,port={PORT};urp;'],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    local = uno.getComponentContext()
    resolver = local.ServiceManager.createInstanceWithContext(
        'com.sun.star.bridge.UnoUrlResolver', local)
    ctx = None
    for _ in range(90):
        try:
            ctx = resolver.resolve(f'uno:socket,host=127.0.0.1,port={PORT};urp;StarOffice.ComponentContext')
            break
        except Exception:
            time.sleep(1)
    if ctx is None:
        raise RuntimeError('could not connect to soffice')
    desktop = ctx.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop', ctx)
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
        c.String = ''
    else:
        c.String = str(value)


def build_ods(ctx, desktop, st):
    doc = desktop.loadComponentFromURL('private:factory/scalc', '_blank', 0, ())
    sheets = doc.Sheets
    sheets.getByIndex(0).Name = 'Cells'
    for name in ('Cases', 'Cohort', 'QC'):
        sheets.insertNewByName(name, sheets.Count)
    cells_s = sheets.getByName('Cells')
    cases_s = sheets.getByName('Cases')
    cohort_s = sheets.getByName('Cohort')
    qc_s = sheets.getByName('QC')

    cell_headers = ['CaseID', 'Image', 'Tissue', 'Marker', 'Classification',
                    'Area_um2', 'DAB_OD_Mean', 'Hematoxylin_OD_Mean']
    for j, h in enumerate(cell_headers):
        put(cells_s, f'{chr(65 + j)}1', h)
    for i, row in enumerate(st['cells']):
        r = i + 2
        for j, k in enumerate(cell_headers):
            put(cells_s, f'{chr(65 + j)}{r}', row[k])

    case_headers = ['CaseID', 'Image', 'Tissue', 'Total_Cells', 'Positive_Cells',
                    'Negative_Cells', 'Positive_Pct', 'Mean_DAB_All',
                    'Mean_DAB_Positive', 'Mean_DAB_Negative']
    for j, h in enumerate(case_headers):
        put(cases_s, f'{chr(65 + j)}1', h)
    for i, row in enumerate(st['case_summary']):
        r = i + 2
        put(cases_s, f'A{r}', row['CaseID'])
        put(cases_s, f'B{r}', row['Image'])
        put(cases_s, f'C{r}', row['Tissue'])
        put(cases_s, f'D{r}', formula=f'=COUNTIF(Cells.A2:A1000;A{r})')
        put(cases_s, f'E{r}', formula=f'=COUNTIFS(Cells.A2:A1000;A{r};Cells.E2:E1000;"Positive")')
        put(cases_s, f'F{r}', formula=f'=COUNTIFS(Cells.A2:A1000;A{r};Cells.E2:E1000;"Negative")')
        put(cases_s, f'G{r}', formula=f'=100*E{r}/D{r}')
        put(cases_s, f'H{r}', formula=f'=AVERAGEIF(Cells.A2:A1000;A{r};Cells.G2:G1000)')
        put(cases_s, f'I{r}', formula=f'=AVERAGEIFS(Cells.G2:G1000;Cells.A2:A1000;A{r};Cells.E2:E1000;"Positive")')
        put(cases_s, f'J{r}', formula=f'=AVERAGEIFS(Cells.G2:G1000;Cells.A2:A1000;A{r};Cells.E2:E1000;"Negative")')

    put(cohort_s, 'A1', 'Metric')
    put(cohort_s, 'B1', 'Value')
    formulas = {
        2: '=COUNTA(Cases.A2:A5)',
        3: '=SUM(Cases.D2:D5)',
        4: '=SUM(Cases.E2:E5)',
        5: '=SUM(Cases.F2:F5)',
        6: '=100*B4/B3',
        7: '=AVERAGE(Cases.G2:G5)',
        9: '=MAX(Cases.G2:G5)',
        11: '=MIN(Cases.G2:G5)',
        12: '=AVERAGE(Cells.G2:G1000)',
    }
    for i, (metric, val) in enumerate(st['cohort']):
        r = i + 2
        put(cohort_s, f'A{r}', metric)
        if r in formulas:
            put(cohort_s, f'B{r}', formula=formulas[r])
        else:
            put(cohort_s, f'B{r}', val)

    qc_headers = ['CaseID', 'Image', 'QC_Status', 'QC_Reason']
    for j, h in enumerate(qc_headers):
        put(qc_s, f'{chr(65 + j)}1', h)
    for i, row in enumerate(st['qc_table']):
        r = i + 2
        put(qc_s, f'A{r}', row['CaseID'])
        put(qc_s, f'B{r}', row['Image'])
        put(qc_s, f'C{r}', row['QC_Status'])
        put(qc_s, f'D{r}', row['QC_Reason'])
    put(qc_s, 'A8', 'Valid_Case_Count')
    put(qc_s, 'B8', st['valid_count'])
    put(qc_s, 'A9', 'Excluded_Case_Count')
    put(qc_s, 'B9', st['excluded_count'])

    # helper chart series columns + bar chart
    put(cases_s, 'L1', 'Chart_CaseID')
    put(cases_s, 'M1', 'Chart_Positive_Pct')
    for i, row in enumerate(st['case_summary']):
        r = i + 2
        put(cases_s, f'L{r}', formula=f'=A{r}')
        put(cases_s, f'M{r}', formula=f'=G{r}')
    addr = uno.createUnoStruct('com.sun.star.table.CellRangeAddress')
    addr.Sheet = cases_s.RangeAddress.Sheet
    addr.StartColumn = 11; addr.StartRow = 0; addr.EndColumn = 12; addr.EndRow = 4
    charts = cases_s.Charts
    charts.addNewByName('PositiveByCaseChart', Rectangle(12000, 800, 14000, 9000), (addr,), True, True)
    chart = charts.getByName('PositiveByCaseChart').getEmbeddedObject()
    diagram = chart.createInstance('com.sun.star.chart.BarDiagram')
    diagram.Vertical = True
    chart.setDiagram(diagram)
    chart.HasMainTitle = True
    chart.Title.String = 'Positive Cell Percentage by Case'
    chart.HasLegend = True
    props = (PropertyValue(Name='FilterName', Value='calc8'),)
    doc.storeAsURL((OUT / 'ihc_summary.ods').as_uri(), props)
    doc.close(True)


def build_odt(ctx, desktop, st):
    doc = desktop.loadComponentFromURL('private:factory/swriter', '_blank', 0, ())
    text = doc.Text
    cursor = text.createTextCursor()
    CC = uno.getConstantByName('com.sun.star.text.ControlCharacter.PARAGRAPH_BREAK')

    def add(s, style='Standard'):
        cursor.ParaStyleName = style
        text.insertString(cursor, s, False)
        text.insertControlCharacter(cursor, CC, False)
        cursor.ParaStyleName = 'Standard'

    cases = st['case_summary']
    cohort = dict(st['cohort'])
    add('QuPath IHC Ki67 Analysis Report', 'Title')
    add('Objective', 'Heading 1')
    add('Run a complete brightfield H-DAB immunohistochemistry workflow in QuPath 0.6.0 for five Ki67 '
        'cases: create a project, detect tissue, detect cells, classify nuclei by DAB optical density, '
        'export native measurements and GeoJSON, and summarize the cohort in LibreOffice Calc and Writer.')
    add('Methods', 'Heading 1')
    add('All images were imported into QuPath and assigned image type Brightfield (H-DAB) with the default '
        'H-DAB stain vectors (Hematoxylin 0.651 0.701 0.290; DAB 0.269 0.568 0.778; background 255). '
        'Tissue annotation used Analyze > Tissue detection with threshold 235, requested pixel size 4.0 um, '
        'minimum area 2000 um2, max fill area 300 um2, dark background off, smooth image on, median cleanup on, '
        'expand boundaries off, smooth coordinates on and single annotation on; the resulting annotation was '
        'assigned class Tissue. Cell detection used Optical density sum with requested pixel size 0.5 um, '
        'background radius 8 um, median filter radius 0 um, sigma 1.5 um, minimum area 10 um2, maximum area '
        '400 um2, threshold 0.1, max background 2.0, exclude DAB off, cell expansion 5 um, include cell nucleus '
        'on, smooth boundaries on and make measurements on. Cells with Nucleus: DAB OD mean >= 0.30 were '
        'classified Positive and all others Negative. Case05 (P05) was excluded because qc_status=fail '
        '(empty_field), leaving 4 valid cases and ' + str(len(st['cells'])) + ' analysed cells.')
    add('Results', 'Heading 1')
    parts = []
    for r in cases:
        parts.append(f"{r['CaseID']} ({r['Image']}, {r['Tissue']}): {r['Total_Cells']} cells, "
                     f"{r['Positive_Cells']} Positive, {r['Positive_Pct']:.2f}% positive, "
                     f"mean DAB OD {r['Mean_DAB_All']:.4f}.")
    add(' '.join(parts))
    add(f"Cohort summary: {cohort['Valid_Cases']} valid cases, {cohort['Total_Cells']} total cells, "
        f"{cohort['Total_Positive_Cells']} total positive cells, pooled positive percentage "
        f"{cohort['Pooled_Positive_Pct']:.2f}%, mean case positive percentage "
        f"{cohort['Mean_Case_Positive_Pct']:.2f}%, highest case {cohort['Highest_Case']} "
        f"({cohort['Highest_Positive_Pct']:.2f}%), lowest case {cohort['Lowest_Case']} "
        f"({cohort['Lowest_Positive_Pct']:.2f}%).")

    table = doc.createInstance('com.sun.star.text.TextTable')
    table.initialize(5, 6)
    text.insertTextContent(cursor, table, False)
    headers = ['CaseID', 'Tissue', 'Total_Cells', 'Positive_Cells', 'Positive_Pct', 'Mean_DAB_All']
    for j, h in enumerate(headers):
        table.getCellByName(f'{chr(65 + j)}1').String = h
    for i, r in enumerate(cases):
        rr = i + 2
        table.getCellByName(f'A{rr}').String = r['CaseID']
        table.getCellByName(f'B{rr}').String = r['Tissue']
        table.getCellByName(f'C{rr}').String = str(r['Total_Cells'])
        table.getCellByName(f'D{rr}').String = str(r['Positive_Cells'])
        table.getCellByName(f'E{rr}').String = f"{r['Positive_Pct']:.2f}"
        table.getCellByName(f'F{rr}').String = f"{r['Mean_DAB_All']:.4f}"
    cursor.gotoEnd(False)

    fig = OUT / 'qupath_overlay.png'
    if fig.exists():
        provider = ctx.ServiceManager.createInstanceWithContext('com.sun.star.graphic.GraphicProvider', ctx)
        props = (PropertyValue(Name='URL', Value=fig.as_uri()),)
        graphic = doc.createInstance('com.sun.star.text.TextGraphicObject')
        graphic.Graphic = provider.queryGraphic(props)
        graphic.Width = 15000
        graphic.Height = 11250
        try:
            graphic.AnchorType = uno.getConstantByName('com.sun.star.text.TextContentAnchorType.AS_CHARACTER')
        except Exception:
            pass
        cursor.ParaStyleName = 'Standard'
        text.insertTextContent(cursor, graphic, False)
        text.insertControlCharacter(cursor, CC, False)
        cursor.gotoEnd(False)
    add('Figure 1. QuPath overlay for Case04 showing the Tissue annotation (green) and DAB-positive '
        '(red) versus negative (blue) cell classifications.')

    add('Conclusions', 'Heading 1')
    add(f"Ki67 positive fraction varied strongly across the cohort, from {cohort['Lowest_Positive_Pct']:.2f}% "
        f"in {cohort['Lowest_Case']} to {cohort['Highest_Positive_Pct']:.2f}% in {cohort['Highest_Case']}, "
        f"with a pooled positive percentage of {cohort['Pooled_Positive_Pct']:.2f}% across "
        f"{cohort['Total_Cells']} cells. Case05 (P05) was excluded due to empty_field QC failure. All reported "
        "values are cross-consistent with ihc_summary.ods and the native QuPath project and exports.")
    add('Software: QuPath 0.6.0, LibreOffice Calc, LibreOffice Writer.')
    props = (PropertyValue(Name='FilterName', Value='writer8'),)
    doc.storeAsURL((OUT / 'ihc_report.odt').as_uri(), props)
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
    print('ihc libreoffice artifacts written')


if __name__ == '__main__':
    main()
