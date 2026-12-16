"""Helpers for GUI-centric visualization tasks (ODS/ODT/PNG checks, stdlib)."""
from __future__ import annotations

import io
import re
import struct
import zipfile


def png_info(data: bytes):
    """Return (width, height) for a valid PNG or None."""
    if not data or len(data) < 24 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return None
    if data[12:16] != b"IHDR":
        return None
    w, h = struct.unpack(">II", data[16:24])
    return (w, h)


def zip_text(data: bytes, name: str = "content.xml") -> str | None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            if name not in names:
                return None
            return zf.read(name).decode("utf-8", errors="ignore")
    except Exception:
        return None


def zip_names(data: bytes):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            return zf.namelist()
    except Exception:
        return []


def ods_has_chart(data: bytes) -> bool:
    """LibreOffice embeds charts as an Object N/content.xml entry (or chart tags)."""
    names = zip_names(data)
    if any(n.startswith("Object ") and n.endswith("/content.xml") for n in names):
        return True
    txt = zip_text(data) or ""
    return "<chart:" in txt or "Chart" in txt


def numbers_in_text(text: str):
    """Extract numeric tokens (also handles 53.3% -> 53.3)."""
    out = []
    for m in re.finditer(r"[-+]?\d+(?:\.\d+)?", text or ""):
        try:
            out.append(float(m.group(0)))
        except ValueError:
            pass
    return out


def has_number_close(text: str, value: float, tol: float, pct: bool = False) -> bool:
    """Check whether text contains a numeric token close to value (optionally as %)."""
    targets = [value, value * 100.0] if pct else [value]
    for tok in numbers_in_text(text):
        for t in targets:
            if abs(tok - t) <= tol or (t != 0 and abs(tok - t) / abs(t) <= tol):
                return True
    return False


def build_ods(sheets, chart=False) -> bytes:
    """Minimal ODS archive with one or more sheets (dict name -> rows)."""
    ns = (
        'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
        'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"'
    )
    tables = []
    for name, rows in sheets.items():
        trs = []
        for row in rows:
            cells = []
            for v in row:
                if isinstance(v, (int, float)):
                    cells.append(f'<table:table-cell office:value-type="float" office:value="{v}"><text:p>{v}</text:p></table:table-cell>')
                else:
                    s = str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                    cells.append(f'<table:table-cell office:value-type="string"><text:p>{s}</text:p></table:table-cell>')
            trs.append("<table:table-row>" + "".join(cells) + "</table:table-row>")
        tables.append(f'<table:table table:name="{name}">' + "".join(trs) + "</table:table>")
    content = f'<?xml version="1.0" encoding="UTF-8"?><office:document-content {ns}><office:body><office:spreadsheet>{"".join(tables)}</office:spreadsheet></office:body></office:document-content>'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet")
        zf.writestr("content.xml", content)
        if chart:
            zf.writestr("Object 1/content.xml", '<chart:chart xmlns:chart="urn:oasis:names:tc:opendocument:xmlns:chart:1.0"/>')
    return buf.getvalue()


def build_odt(paragraphs, image_png: bytes | None = None) -> bytes:
    def esc(s):
        return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    body = "".join(f"<text:p>{esc(p)}</text:p>" for p in paragraphs)
    if image_png is not None:
        body += '<text:p><draw:frame draw:name="Figure1"><draw:image xlink:href="Pictures/figure.png"/></draw:frame></text:p>'
    content = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
        'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
        'xmlns:xlink="http://www.w3.org/1999/xlink">'
        f"<office:body><office:text>{body}</office:text></office:body></office:document-content>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("mimetype", "application/vnd.oasis.opendocument.text")
        zf.writestr("content.xml", content)
        if image_png is not None:
            zf.writestr("Pictures/figure.png", image_png)
    return buf.getvalue()


def build_odp(slide_texts, image_png: bytes | None = None) -> bytes:
    """Minimal ODP with one draw:page per slide."""
    def esc(s):
        return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    pages = []
    for i, texts in enumerate(slide_texts):
        body = "".join(f"<text:p>{esc(t)}</text:p>" for t in texts)
        if image_png is not None and i == 2:
            body += '<draw:frame draw:name="Fig"><draw:image xlink:href="Pictures/figure.png"/></draw:frame>'
        pages.append(f'<draw:page draw:name="Slide{i+1}">{body}</draw:page>')
    content = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
        'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
        'xmlns:xlink="http://www.w3.org/1999/xlink">'
        f"<office:body><office:presentation>{''.join(pages)}</office:presentation></office:body></office:document-content>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("mimetype", "application/vnd.oasis.opendocument.presentation")
        zf.writestr("content.xml", content)
        if image_png is not None:
            zf.writestr("Pictures/figure.png", image_png)
    return buf.getvalue()

