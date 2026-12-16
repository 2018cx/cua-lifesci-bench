#!/usr/bin/env python3
"""Build the p-sorted MR summary workbook as an ODS package."""

from __future__ import annotations

import csv
import io
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape


ROOT = Path(__file__).resolve().parent
INPUT_CSV = ROOT / "input" / "mr_kidney.csv"
OUTPUT_ODS = ROOT / "output" / "mr_summary.ods"


def read_sorted_rows() -> list[dict[str, str | float]]:
    with INPUT_CSV.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        for key in ("OR", "lo", "hi", "p"):
            row[key] = float(row[key])
    rows.sort(key=lambda row: float(row["p"]))
    return rows


def text_cell(style: str, text: str) -> str:
    return (
        f'<table:table-cell table:style-name="{style}" office:value-type="string" '
        f'calcext:value-type="string"><text:p>{escape(text)}</text:p></table:table-cell>'
    )


def number_cell(style: str, value: float, display: str) -> str:
    return (
        f'<table:table-cell table:style-name="{style}" office:value-type="float" '
        f'office:value="{value!r}" calcext:value-type="float"><text:p>{escape(display)}</text:p>'
        "</table:table-cell>"
    )


def build_content_xml(rows: list[dict[str, str | float]]) -> str:
    data_rows = []
    for row in rows:
        gene = str(row["gene"])
        or_value = float(row["OR"])
        lo_value = float(row["lo"])
        hi_value = float(row["hi"])
        p_value = float(row["p"])
        data_rows.append(
            "   <table:table-row table:style-name=\"roData\">"
            + text_cell("ceGene", gene)
            + number_cell("ceNumber", or_value, f"{or_value:.2f}")
            + number_cell("ceNumber", lo_value, f"{lo_value:.2f}")
            + number_cell("ceNumber", hi_value, f"{hi_value:.2f}")
            + number_cell("cePValue", p_value, f"{p_value:.5f}")
            + "</table:table-row>"
        )

    helper_rows = []
    helper_header = (
        "   <table:table-row table:style-name=\"roData\">"
        + text_cell("ceHelperHeader", "x_index")
        + text_cell("ceHelperHeader", "lower_error")
        + text_cell("ceHelperHeader", "upper_error")
        + text_cell("ceHelperHeader", "series_label")
        + "</table:table-row>"
    )
    for index, row in enumerate(rows, start=1):
        or_value = float(row["OR"])
        lo_value = float(row["lo"])
        hi_value = float(row["hi"])
        lower_error = round(or_value - lo_value, 6)
        upper_error = round(hi_value - or_value, 6)
        label_cell = text_cell("ceHelperText", "OR (95% CI)") if index == 1 else '<table:table-cell table:style-name="ceHelperText"/>'
        helper_rows.append(
            "   <table:table-row table:style-name=\"roData\">"
            + number_cell("ceHelperNumber", float(index), str(index))
            + number_cell("ceHelperNumber", lower_error, f"{lower_error:.3f}")
            + number_cell("ceHelperNumber", upper_error, f"{upper_error:.3f}")
            + label_cell
            + "</table:table-row>"
        )

    return f'''<?xml version="1.0" encoding="UTF-8"?>
<office:document-content
 xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
 xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
 xmlns:xlink="http://www.w3.org/1999/xlink"
 xmlns:dc="http://purl.org/dc/elements/1.1/"
 xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0"
 xmlns:number="urn:oasis:names:tc:opendocument:xmlns:datastyle:1.0"
 xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
 xmlns:chart="urn:oasis:names:tc:opendocument:xmlns:chart:1.0"
 xmlns:dr3d="urn:oasis:names:tc:opendocument:xmlns:dr3d:1.0"
 xmlns:math="http://www.w3.org/1998/Math/MathML"
 xmlns:form="urn:oasis:names:tc:opendocument:xmlns:form:1.0"
 xmlns:script="urn:oasis:names:tc:opendocument:xmlns:script:1.0"
 xmlns:ooo="http://openoffice.org/2004/office"
 xmlns:ooow="http://openoffice.org/2004/writer"
 xmlns:oooc="http://openoffice.org/2004/calc"
 xmlns:dom="http://www.w3.org/2001/xml-events"
 xmlns:xforms="http://www.w3.org/2002/xforms"
 xmlns:xsd="http://www.w3.org/2001/XMLSchema"
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
 xmlns:rpt="http://openoffice.org/2005/report"
 xmlns:of="urn:oasis:names:tc:opendocument:xmlns:of:1.2"
 xmlns:xhtml="http://www.w3.org/1999/xhtml"
 xmlns:grddl="http://www.w3.org/2003/g/data-view#"
 xmlns:tableooo="http://openoffice.org/2009/table"
 xmlns:drawooo="http://openoffice.org/2010/draw"
 xmlns:calcext="urn:org:documentfoundation:names:experimental:calc:xmlns:calcext:1.0"
 xmlns:loext="urn:org:documentfoundation:names:experimental:office:xmlns:loext:1.0"
 office:version="1.3">
 <office:scripts/>
 <office:font-face-decls>
  <style:font-face style:name="Liberation Sans" svg:font-family="'Liberation Sans'" style:font-family-generic="swiss" style:font-pitch="variable"/>
 </office:font-face-decls>
 <office:automatic-styles>
  <number:number-style style:name="N2">
   <number:number number:decimal-places="2" number:min-integer-digits="1"/>
  </number:number-style>
  <number:number-style style:name="N5">
   <number:number number:decimal-places="5" number:min-integer-digits="1"/>
  </number:number-style>
  <number:number-style style:name="N0">
   <number:number number:decimal-places="0" number:min-integer-digits="1"/>
  </number:number-style>
  <style:style style:name="coGene" style:family="table-column">
   <style:table-column-properties fo:break-before="auto" style:column-width="3.8cm"/>
  </style:style>
  <style:style style:name="coOR" style:family="table-column">
   <style:table-column-properties fo:break-before="auto" style:column-width="2.4cm"/>
  </style:style>
  <style:style style:name="coLo" style:family="table-column">
   <style:table-column-properties fo:break-before="auto" style:column-width="2.4cm"/>
  </style:style>
  <style:style style:name="coHi" style:family="table-column">
   <style:table-column-properties fo:break-before="auto" style:column-width="2.4cm"/>
  </style:style>
  <style:style style:name="coP" style:family="table-column">
   <style:table-column-properties fo:break-before="auto" style:column-width="3.0cm"/>
  </style:style>
  <style:style style:name="coHelperNarrow" style:family="table-column">
   <style:table-column-properties fo:break-before="auto" style:column-width="2.2cm"/>
  </style:style>
  <style:style style:name="coHelperLabel" style:family="table-column">
   <style:table-column-properties fo:break-before="auto" style:column-width="3.4cm"/>
  </style:style>
  <style:style style:name="roHeader" style:family="table-row">
   <style:table-row-properties style:row-height="0.75cm" fo:break-before="auto" style:use-optimal-row-height="false"/>
  </style:style>
  <style:style style:name="roData" style:family="table-row">
   <style:table-row-properties style:row-height="0.58cm" fo:break-before="auto" style:use-optimal-row-height="false"/>
  </style:style>
  <style:style style:name="roSpacer" style:family="table-row">
   <style:table-row-properties style:row-height="0.28cm" fo:break-before="auto" style:use-optimal-row-height="false"/>
  </style:style>
  <style:style style:name="roChart" style:family="table-row">
   <style:table-row-properties style:row-height="0.58cm" fo:break-before="auto" style:use-optimal-row-height="false"/>
  </style:style>
  <style:style style:name="ta1" style:family="table" style:master-page-name="Default">
   <style:table-properties table:display="true" style:writing-mode="lr-tb"/>
  </style:style>
  <style:style style:name="taHidden" style:family="table" style:master-page-name="Default">
   <style:table-properties table:display="false" style:writing-mode="lr-tb"/>
  </style:style>
  <style:style style:name="ceHeader" style:family="table-cell" style:parent-style-name="Default">
   <style:table-cell-properties fo:background-color="#1F4E79" fo:border="0.5pt solid #FFFFFF" style:vertical-align="middle" fo:padding="0.10cm"/>
   <style:paragraph-properties fo:text-align="center"/>
   <style:text-properties style:font-name="Liberation Sans" fo:font-size="10pt" fo:font-weight="bold" fo:color="#FFFFFF"/>
  </style:style>
  <style:style style:name="ceGene" style:family="table-cell" style:parent-style-name="Default">
   <style:table-cell-properties fo:border-bottom="0.5pt solid #D9E2F3" style:vertical-align="middle" fo:padding-left="0.15cm" fo:padding-right="0.10cm"/>
   <style:paragraph-properties fo:text-align="left"/>
   <style:text-properties style:font-name="Liberation Sans" fo:font-size="10pt" fo:color="#1F2937"/>
  </style:style>
  <style:style style:name="ceNumber" style:family="table-cell" style:parent-style-name="Default" style:data-style-name="N2">
   <style:table-cell-properties fo:border-bottom="0.5pt solid #D9E2F3" style:vertical-align="middle" fo:padding-left="0.10cm" fo:padding-right="0.15cm"/>
   <style:paragraph-properties fo:text-align="right"/>
   <style:text-properties style:font-name="Liberation Sans" fo:font-size="10pt" fo:color="#1F2937"/>
  </style:style>
  <style:style style:name="cePValue" style:family="table-cell" style:parent-style-name="Default" style:data-style-name="N5">
   <style:table-cell-properties fo:border-bottom="0.5pt solid #D9E2F3" style:vertical-align="middle" fo:padding-left="0.10cm" fo:padding-right="0.15cm"/>
   <style:paragraph-properties fo:text-align="right"/>
   <style:text-properties style:font-name="Liberation Sans" fo:font-size="10pt" fo:color="#1F2937"/>
  </style:style>
  <style:style style:name="ceHelperHeader" style:family="table-cell" style:parent-style-name="Default">
   <style:table-cell-properties fo:background-color="#E2E8F0" fo:border="0.5pt solid #FFFFFF" style:vertical-align="middle" fo:padding="0.08cm"/>
   <style:paragraph-properties fo:text-align="center"/>
   <style:text-properties style:font-name="Liberation Sans" fo:font-size="9pt" fo:font-weight="bold" fo:color="#334155"/>
  </style:style>
  <style:style style:name="ceHelperText" style:family="table-cell" style:parent-style-name="Default">
   <style:table-cell-properties fo:border-bottom="0.5pt solid #D9E2F3" style:vertical-align="middle" fo:padding-left="0.10cm"/>
   <style:paragraph-properties fo:text-align="left"/>
   <style:text-properties style:font-name="Liberation Sans" fo:font-size="9pt" fo:color="#475569"/>
  </style:style>
  <style:style style:name="ceHelperNumber" style:family="table-cell" style:parent-style-name="Default" style:data-style-name="N2">
   <style:table-cell-properties fo:border-bottom="0.5pt solid #D9E2F3" style:vertical-align="middle" fo:padding-left="0.10cm" fo:padding-right="0.10cm"/>
   <style:paragraph-properties fo:text-align="right"/>
   <style:text-properties style:font-name="Liberation Sans" fo:font-size="9pt" fo:color="#475569"/>
  </style:style>
  <style:style style:name="fr1" style:family="graphic"/>
  <style:style style:name="ceChart" style:family="table-cell" style:parent-style-name="Default"/>
 </office:automatic-styles>
 <office:body>
  <office:spreadsheet>
   <table:table table:name="mr_kidney" table:style-name="ta1">
    <table:table-column table:style-name="coGene"/>
    <table:table-column table:style-name="coOR"/>
    <table:table-column table:style-name="coLo"/>
    <table:table-column table:style-name="coHi"/>
    <table:table-column table:style-name="coP"/>
    <table:table-row table:style-name="roHeader">
     {text_cell("ceHeader", "gene")}
     {text_cell("ceHeader", "OR")}
     {text_cell("ceHeader", "lo")}
     {text_cell("ceHeader", "hi")}
     {text_cell("ceHeader", "p")}
    </table:table-row>
{chr(10).join(data_rows)}
    <table:table-row table:style-name="roSpacer">
     <table:table-cell table:style-name="ceChart"/>
     <table:table-cell table:style-name="ceChart"/>
     <table:table-cell table:style-name="ceChart"/>
     <table:table-cell table:style-name="ceChart"/>
     <table:table-cell table:style-name="ceChart"/>
    </table:table-row>
    <table:table-row table:style-name="roChart">
     <table:table-cell table:style-name="ceChart">
      <draw:frame draw:style-name="fr1" draw:name="Object 1" text:anchor-type="paragraph" svg:x="0.12cm" svg:y="0.08cm" svg:width="17.0cm" svg:height="9.8cm" draw:z-index="0">
       <draw:object xlink:href="./Object 1" xlink:type="simple" xlink:show="embed" xlink:actuate="onLoad"/>
      </draw:frame>
     </table:table-cell>
     <table:table-cell table:style-name="ceChart"/>
     <table:table-cell table:style-name="ceChart"/>
     <table:table-cell table:style-name="ceChart"/>
     <table:table-cell table:style-name="ceChart"/>
    </table:table-row>
    <calcext:conditional-formats>
     <calcext:conditional-format calcext:target-range-address="$mr_kidney.$A$2:$E$7">
      <table:conditional-formatting table:condition="of:is-true-formula([.$E2]&lt;0.05)" table:base-cell-address="$mr_kidney.$A$2">
       <style:style style:name="ceSignificant" style:family="table-cell" style:parent-style-name="Default">
        <style:table-cell-properties fo:background-color="#FFC7CE"/>
        <style:text-properties fo:color="#9C0006" fo:font-weight="bold"/>
       </style:style>
      </table:conditional-formatting>
     </calcext:conditional-format>
    </calcext:conditional-formats>
   </table:table>
   <table:table table:name="_chart_data" table:style-name="taHidden">
    <table:table-column table:style-name="coHelperNarrow"/>
    <table:table-column table:style-name="coHelperNarrow"/>
    <table:table-column table:style-name="coHelperNarrow"/>
    <table:table-column table:style-name="coHelperLabel"/>
    {helper_header}
{chr(10).join(helper_rows)}
   </table:table>
  </office:spreadsheet>
 </office:body>
</office:document-content>
'''


def build_styles_xml() -> str:
    return '''<?xml version="1.0" encoding="UTF-8"?>
<office:document-styles
 xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
 xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
 xmlns:xlink="http://www.w3.org/1999/xlink"
 xmlns:dc="http://purl.org/dc/elements/1.1/"
 xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0"
 xmlns:number="urn:oasis:names:tc:opendocument:xmlns:datastyle:1.0"
 xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
 xmlns:chart="urn:oasis:names:tc:opendocument:xmlns:chart:1.0"
 xmlns:dr3d="urn:oasis:names:tc:opendocument:xmlns:dr3d:1.0"
 xmlns:math="http://www.w3.org/1998/Math/MathML"
 xmlns:form="urn:oasis:names:tc:opendocument:xmlns:form:1.0"
 xmlns:script="urn:oasis:names:tc:opendocument:xmlns:script:1.0"
 xmlns:ooo="http://openoffice.org/2004/office"
 xmlns:ooow="http://openoffice.org/2004/writer"
 xmlns:oooc="http://openoffice.org/2004/calc"
 xmlns:dom="http://www.w3.org/2001/xml-events"
 xmlns:xforms="http://www.w3.org/2002/xforms"
 xmlns:xsd="http://www.w3.org/2001/XMLSchema"
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
 xmlns:rpt="http://openoffice.org/2005/report"
 xmlns:of="urn:oasis:names:tc:opendocument:xmlns:of:1.2"
 xmlns:xhtml="http://www.w3.org/1999/xhtml"
 xmlns:grddl="http://www.w3.org/2003/g/data-view#"
 xmlns:tableooo="http://openoffice.org/2009/table"
 xmlns:calcext="urn:org:documentfoundation:names:experimental:calc:xmlns:calcext:1.0"
 xmlns:loext="urn:org:documentfoundation:names:experimental:office:xmlns:loext:1.0"
 office:version="1.3">
 <office:font-face-decls>
  <style:font-face style:name="Liberation Sans" svg:font-family="'Liberation Sans'" style:font-family-generic="swiss" style:font-pitch="variable"/>
 </office:font-face-decls>
 <office:styles>
  <style:default-style style:family="table-cell">
   <style:table-cell-properties style:vertical-align="middle" fo:padding="0.08cm" fo:border="none"/>
   <style:paragraph-properties fo:text-align="start"/>
   <style:text-properties style:font-name="Liberation Sans" fo:font-size="10pt" fo:language="en" fo:country="US"/>
  </style:default-style>
  <style:style style:name="Default" style:family="table-cell"/>
  <style:style style:name="Default" style:family="paragraph"/>
  <style:style style:name="Default" style:family="graphic"/>
  <style:style style:name="Default" style:family="table-row"/>
  <style:page-layout style:name="pm1">
   <style:page-layout-properties fo:page-width="29.7cm" fo:page-height="21cm" style:print-orientation="landscape" fo:margin-top="1.2cm" fo:margin-bottom="1.2cm" fo:margin-left="1.2cm" fo:margin-right="1.2cm" style:writing-mode="lr-tb"/>
  </style:page-layout>
 </office:styles>
 <office:automatic-styles>
  <style:style style:name="Mpm1" style:family="page-layout" style:parent-style-name="pm1"/>
 </office:automatic-styles>
 <office:master-styles>
  <style:master-page style:name="Default" style:page-layout-name="Mpm1"/>
 </office:master-styles>
</office:document-styles>
'''


def build_chart_content_xml() -> str:
    return '''<?xml version="1.0" encoding="UTF-8"?>
<office:document-content
 xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
 xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
 xmlns:xlink="http://www.w3.org/1999/xlink"
 xmlns:dc="http://purl.org/dc/elements/1.1/"
 xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0"
 xmlns:number="urn:oasis:names:tc:opendocument:xmlns:datastyle:1.0"
 xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
 xmlns:chart="urn:oasis:names:tc:opendocument:xmlns:chart:1.0"
 xmlns:dr3d="urn:oasis:names:tc:opendocument:xmlns:dr3d:1.0"
 xmlns:math="http://www.w3.org/1998/Math/MathML"
 xmlns:form="urn:oasis:names:tc:opendocument:xmlns:form:1.0"
 xmlns:script="urn:oasis:names:tc:opendocument:xmlns:script:1.0"
 xmlns:ooo="http://openoffice.org/2004/office"
 xmlns:ooow="http://openoffice.org/2004/writer"
 xmlns:oooc="http://openoffice.org/2004/calc"
 xmlns:dom="http://www.w3.org/2001/xml-events"
 xmlns:xforms="http://www.w3.org/2002/xforms"
 xmlns:xsd="http://www.w3.org/2001/XMLSchema"
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
 xmlns:rpt="http://openoffice.org/2005/report"
 xmlns:of="urn:oasis:names:tc:opendocument:xmlns:of:1.2"
 xmlns:xhtml="http://www.w3.org/1999/xhtml"
 xmlns:grddl="http://www.w3.org/2003/g/data-view#"
 xmlns:tableooo="http://openoffice.org/2009/table"
 xmlns:calcext="urn:org:documentfoundation:names:experimental:calc:xmlns:calcext:1.0"
 xmlns:loext="urn:org:documentfoundation:names:experimental:office:xmlns:loext:1.0"
 office:version="1.3">
 <office:scripts/>
 <office:font-face-decls>
  <style:font-face style:name="Liberation Sans" svg:font-family="'Liberation Sans'" style:font-family-generic="swiss" style:font-pitch="variable"/>
 </office:font-face-decls>
 <office:automatic-styles>
  <number:number-style style:name="N0">
   <number:number number:decimal-places="0" number:min-integer-digits="1"/>
  </number:number-style>
  <number:number-style style:name="N1">
   <number:number number:decimal-places="1" number:min-integer-digits="1"/>
  </number:number-style>
  <style:style style:name="chChart" style:family="chart">
   <style:graphic-properties draw:stroke="none" draw:fill="none"/>
  </style:style>
  <style:style style:name="chTitle" style:family="chart">
   <style:paragraph-properties fo:text-align="center"/>
   <style:text-properties style:font-name="Liberation Sans" fo:font-size="14pt" fo:font-weight="bold" fo:color="#1F4E79"/>
  </style:style>
  <style:style style:name="chSubtitle" style:family="chart">
   <style:paragraph-properties fo:text-align="center"/>
   <style:text-properties style:font-name="Liberation Sans" fo:font-size="8.5pt" fo:color="#475569"/>
  </style:style>
  <style:style style:name="chLegend" style:family="chart">
   <style:text-properties style:font-name="Liberation Sans" fo:font-size="9pt" fo:color="#334155"/>
  </style:style>
  <style:style style:name="chPlot" style:family="chart">
   <style:chart-properties chart:series-source="columns"/>
   <style:graphic-properties draw:stroke="none" draw:fill="none"/>
  </style:style>
  <style:style style:name="chAxisX" style:family="chart" style:data-style-name="N0">
   <style:chart-properties chart:auto-min="false" chart:min="0.5" chart:auto-max="false" chart:max="6.5" chart:interval-major="1" chart:display-label="true" chart:reverse-direction="false" chart:link-data-style-to-source="false"/>
   <style:graphic-properties draw:stroke="solid" svg:stroke-color="#7F8C8D" svg:stroke-width="0.02cm"/>
   <style:text-properties style:font-name="Liberation Sans" fo:font-size="9pt" fo:color="#404040"/>
  </style:style>
  <style:style style:name="chAxisY" style:family="chart" style:data-style-name="N1">
   <style:chart-properties chart:auto-min="false" chart:min="0.7" chart:auto-max="false" chart:max="1.7" chart:interval-major="0.1" chart:display-label="true" chart:reverse-direction="false" chart:link-data-style-to-source="false"/>
   <style:graphic-properties draw:stroke="solid" svg:stroke-color="#7F8C8D" svg:stroke-width="0.02cm"/>
   <style:text-properties style:font-name="Liberation Sans" fo:font-size="9pt" fo:color="#404040"/>
  </style:style>
  <style:style style:name="chAxisTitle" style:family="chart">
   <style:paragraph-properties fo:text-align="center"/>
   <style:text-properties style:font-name="Liberation Sans" fo:font-size="10pt" fo:font-weight="bold" fo:color="#334155"/>
  </style:style>
  <style:style style:name="chGrid" style:family="chart">
   <style:graphic-properties draw:stroke="solid" svg:stroke-color="#DDE3EA" svg:stroke-width="0.015cm"/>
  </style:style>
  <style:style style:name="chSeries" style:family="chart">
   <style:chart-properties chart:symbol-type="chart:circle" chart:symbol-size="0.34cm"/>
   <style:graphic-properties draw:fill="solid" draw:fill-color="#1F4E79" draw:stroke="none"/>
  </style:style>
  <style:style style:name="chError" style:family="chart">
   <style:graphic-properties draw:stroke="solid" svg:stroke-color="#1F4E79" svg:stroke-width="0.045cm"/>
  </style:style>
 </office:automatic-styles>
 <office:body>
  <office:chart>
   <chart:chart chart:class="chart:scatter" chart:style-name="chChart" svg:width="17.0cm" svg:height="9.8cm">
    <chart:title chart:style-name="chTitle">
     <text:p>Kidney MR: Odds Ratios with 95% Confidence Intervals</text:p>
    </chart:title>
    <chart:subtitle chart:style-name="chSubtitle">
     <text:p>Sorted by p ascending: 1 MUC1 · 2 UMOD · 3 DAB2 · 4 SLC34A1 · 5 SHROOM3 · 6 GATM</text:p>
    </chart:subtitle>
    <chart:legend chart:legend-position="bottom" chart:style-name="chLegend"/>
    <chart:plot-area chart:style-name="chPlot" chart:data-source-has-labels="none">
     <chart:axis chart:dimension="x" chart:class="chart:value" chart:name="x" chart:style-name="chAxisX">
      <chart:title chart:style-name="chAxisTitle"><text:p>Gene index (p-sorted)</text:p></chart:title>
      <chart:grid chart:class="chart:major" chart:style-name="chGrid"/>
     </chart:axis>
     <chart:axis chart:dimension="y" chart:class="chart:value" chart:name="y" chart:style-name="chAxisY">
      <chart:title chart:style-name="chAxisTitle"><text:p>Odds ratio (OR)</text:p></chart:title>
      <chart:grid chart:class="chart:major" chart:style-name="chGrid"/>
     </chart:axis>
     <chart:series chart:style-name="chSeries" chart:values-cell-range-address="$mr_kidney.$B$2:$B$7" chart:label-cell-address="$_chart_data.$D$2" chart:class="chart:scatter" chart:attached-axis="y">
      <chart:domain table:cell-range-address="$_chart_data.$A$2:$A$7"/>
      <chart:error-bars chart:style-name="chError" chart:dimension="y">
       <chart:error-upper-range table:cell-range-address="$_chart_data.$C$2:$C$7"/>
       <chart:error-lower-range table:cell-range-address="$_chart_data.$B$2:$B$7"/>
      </chart:error-bars>
     </chart:series>
    </chart:plot-area>
   </chart:chart>
  </office:chart>
 </office:body>
</office:document-content>
'''


def build_chart_styles_xml() -> str:
    return '''<?xml version="1.0" encoding="UTF-8"?>
<office:document-styles
 xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
 xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
 xmlns:xlink="http://www.w3.org/1999/xlink"
 xmlns:dc="http://purl.org/dc/elements/1.1/"
 xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0"
 xmlns:number="urn:oasis:names:tc:opendocument:xmlns:datastyle:1.0"
 xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
 xmlns:chart="urn:oasis:names:tc:opendocument:xmlns:chart:1.0"
 xmlns:dr3d="urn:oasis:names:tc:opendocument:xmlns:dr3d:1.0"
 xmlns:math="http://www.w3.org/1998/Math/MathML"
 xmlns:form="urn:oasis:names:tc:opendocument:xmlns:form:1.0"
 xmlns:script="urn:oasis:names:tc:opendocument:xmlns:script:1.0"
 xmlns:ooo="http://openoffice.org/2004/office"
 xmlns:ooow="http://openoffice.org/2004/writer"
 xmlns:oooc="http://openoffice.org/2004/calc"
 xmlns:dom="http://www.w3.org/2001/xml-events"
 xmlns:xforms="http://www.w3.org/2002/xforms"
 xmlns:xsd="http://www.w3.org/2001/XMLSchema"
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
 xmlns:rpt="http://openoffice.org/2005/report"
 xmlns:of="urn:oasis:names:tc:opendocument:xmlns:of:1.2"
 xmlns:xhtml="http://www.w3.org/1999/xhtml"
 xmlns:grddl="http://www.w3.org/2003/g/data-view#"
 xmlns:tableooo="http://openoffice.org/2009/table"
 xmlns:calcext="urn:org:documentfoundation:names:experimental:calc:xmlns:calcext:1.0"
 xmlns:loext="urn:org:documentfoundation:names:experimental:office:xmlns:loext:1.0"
 office:version="1.3">
 <office:font-face-decls>
  <style:font-face style:name="Liberation Sans" svg:font-family="'Liberation Sans'" style:font-family-generic="swiss" style:font-pitch="variable"/>
 </office:font-face-decls>
 <office:styles>
  <style:default-style style:family="chart">
   <style:chart-properties/>
   <style:graphic-properties/>
   <style:paragraph-properties/>
   <style:text-properties style:font-name="Liberation Sans" fo:font-size="10pt"/>
  </style:default-style>
 </office:styles>
</office:document-styles>
'''


def build_meta_xml() -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<office:document-meta
 xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0"
 xmlns:dc="http://purl.org/dc/elements/1.1/"
 office:version="1.3">
 <office:meta>
  <meta:generator>LibreOffice/7.6.7.2$Linux_X86_64 LibreOffice_project</meta:generator>
  <dc:title>Kidney Mendelian randomization summary</dc:title>
  <dc:subject>p-sorted OR estimates with confidence intervals</dc:subject>
  <meta:creation-date>{now}</meta:creation-date>
  <dc:date>{now}</dc:date>
  <meta:editing-cycles>1</meta:editing-cycles>
 </office:meta>
</office:document-meta>
'''


def build_settings_xml() -> str:
    return '''<?xml version="1.0" encoding="UTF-8"?>
<office:document-settings
 xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:config="urn:oasis:names:tc:opendocument:xmlns:config:1.0"
 xmlns:ooo="http://openoffice.org/2004/office"
 office:version="1.3">
 <office:settings>
  <config:config-item-set config:name="ooo:view-settings">
   <config:config-item config:name="ActiveTable" config:type="string">mr_kidney</config:config-item>
   <config:config-item config:name="ShowGrid" config:type="boolean">true</config:config-item>
   <config:config-item config:name="ShowHeadings" config:type="boolean">true</config:config-item>
  </config:config-item-set>
 </office:settings>
</office:document-settings>
'''


def build_manifest_xml() -> str:
    return '''<?xml version="1.0" encoding="UTF-8"?>
<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.3">
 <manifest:file-entry manifest:full-path="/" manifest:version="1.3" manifest:media-type="application/vnd.oasis.opendocument.spreadsheet"/>
 <manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>
 <manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/>
 <manifest:file-entry manifest:full-path="meta.xml" manifest:media-type="text/xml"/>
 <manifest:file-entry manifest:full-path="settings.xml" manifest:media-type="text/xml"/>
 <manifest:file-entry manifest:full-path="Object 1/" manifest:version="1.3" manifest:media-type="application/vnd.oasis.opendocument.chart"/>
 <manifest:file-entry manifest:full-path="Object 1/content.xml" manifest:media-type="text/xml"/>
 <manifest:file-entry manifest:full-path="Object 1/styles.xml" manifest:media-type="text/xml"/>
</manifest:manifest>
'''


def write_entry(zf: zipfile.ZipFile, name: str, data: str | bytes, compress: bool = True) -> None:
    if isinstance(data, str):
        data = data.encode("utf-8")
    info = zipfile.ZipInfo(name, date_time=(2026, 12, 16, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED if compress else zipfile.ZIP_STORED
    info.external_attr = 0o644 << 16
    zf.writestr(info, data)


def main() -> None:
    rows = read_sorted_rows()
    OUTPUT_ODS.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(OUTPUT_ODS, "w") as zf:
        write_entry(zf, "mimetype", "application/vnd.oasis.opendocument.spreadsheet", compress=False)
        write_entry(zf, "content.xml", build_content_xml(rows))
        write_entry(zf, "styles.xml", build_styles_xml())
        write_entry(zf, "meta.xml", build_meta_xml())
        write_entry(zf, "settings.xml", build_settings_xml())
        write_entry(zf, "Object 1/content.xml", build_chart_content_xml())
        write_entry(zf, "Object 1/styles.xml", build_chart_styles_xml())
        write_entry(zf, "META-INF/manifest.xml", build_manifest_xml())

    print(f"Wrote {OUTPUT_ODS} ({OUTPUT_ODS.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
