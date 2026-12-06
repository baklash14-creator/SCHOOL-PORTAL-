"""One-click export files, written in plain Python (no extra libraries needed).

    export_file("pdf" | "xlsx", title=..., subtitle=..., headers=[...], rows=[[...], ...]) -> Path
"""
from __future__ import annotations

import re
import zipfile
import zlib
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

EXPORT_DIR = Path.home() / "Documents" / "School Portal Exports"
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_NUMBER = re.compile(r"-?(0|[1-9]\d{0,14})(\.\d+)?")


def _text(value) -> str:
    if value is None:
        return ""
    return _CONTROL.sub("", str(value))


def export_path(title: str, extension: str) -> Path:
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", title).strip("_") or "export"
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    try:
        EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        folder = EXPORT_DIR
    except OSError:
        folder = Path.home()
    return folder / f"{name}_{stamp}.{extension}"


def export_file(kind: str, title: str, subtitle: str, headers: list, rows: list) -> Path:
    path = export_path(title, "pdf" if kind == "pdf" else "xlsx")
    if kind == "pdf":
        write_pdf(path, title, subtitle, headers, rows)
    else:
        write_xlsx(path, headers, rows, sheet_name=title)
    return path


# ===================================================================================== Excel
def _column_letter(index: int) -> str:
    letters = ""
    index += 1
    while index:
        index, remainder = divmod(index - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


def write_xlsx(path, headers: list, rows: list, sheet_name: str = "Data") -> None:
    sheet_name = re.sub(r"[\[\]:*?/\\]", " ", _text(sheet_name)).strip()[:31] or "Data"
    count = len(headers)
    widths = [max(len(_text(h)), 6) for h in headers]
    for row in rows:
        for i in range(count):
            widths[i] = max(widths[i], min(len(_text(row[i] if i < len(row) else "")), 60))

    def cell(ref: str, value, style: int) -> str:
        if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
            return f'<c r="{ref}" s="{style}"><v>{value}</v></c>'
        text = _text(value)
        if _NUMBER.fullmatch(text):
            return f'<c r="{ref}" s="{style}"><v>{text}</v></c>'
        return f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{escape(text)}</t></is></c>'

    sheet_rows = ['<row r="1" ht="22" customHeight="1">'
                  + "".join(cell(f"{_column_letter(i)}1", h, 1) for i, h in enumerate(headers)) + "</row>"]
    for r, row in enumerate(rows, start=2):
        style = 2 if r % 2 else 0  # light stripes
        cells = "".join(cell(f"{_column_letter(i)}{r}", row[i] if i < len(row) else "", style)
                        for i in range(count))
        sheet_rows.append(f'<row r="{r}">{cells}</row>')

    last_ref = f"{_column_letter(max(count - 1, 0))}{len(rows) + 1}"
    columns = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w + 3}" customWidth="1"/>'
                      for i, w in enumerate(widths))
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    sheet = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<worksheet xmlns="{ns}">'
        '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" '
        'activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
        '<sheetFormatPr defaultRowHeight="18"/>'
        f"<cols>{columns}</cols>"
        f'<sheetData>{"".join(sheet_rows)}</sheetData>'
        f'<autoFilter ref="A1:{last_ref}"/>'
        "</worksheet>"
    )
    styles = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<styleSheet xmlns="{ns}">'
        '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts>'
        '<fills count="4"><fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF2563EB"/><bgColor indexed="64"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFF1F5F9"/><bgColor indexed="64"/></patternFill></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="3">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1">'
        '<alignment vertical="center"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="3" borderId="0" xfId="0" applyFill="1"/>'
        "</cellXfs>"
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        "</styleSheet>"
    )
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<workbook xmlns="{ns}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets><sheet name="{escape(sheet_name)}" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/>'
        f'<Relationship Id="rId2" Type="{rel}/styles" Target="styles.xml"/></Relationships>'
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>'
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        "</Types>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", root_rels)
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        archive.writestr("xl/styles.xml", styles)
        archive.writestr("xl/worksheets/sheet1.xml", sheet)


# ======================================================================================= PDF
def _char_width(ch: str) -> float:
    """Rough Helvetica character width (in em) - enough for neat columns."""
    if ch in "ijl.,:;'|!":
        return 0.25
    if ch in " ()[]/\\-ftI":
        return 0.30
    if ch in "mMwW@%":
        return 0.84
    if ch.isupper():
        return 0.69
    if ch.isdigit():
        return 0.556
    return 0.55


def _text_width(text: str, size: float, bold: bool = False) -> float:
    return sum(_char_width(c) for c in text) * size * (1.06 if bold else 1.0)


def _fit(text: str, max_width: float, size: float, bold: bool = False) -> str:
    if _text_width(text, size, bold) <= max_width:
        return text
    while text and _text_width(text + "...", size, bold) > max_width:
        text = text[:-1]
    return text + "..."


def _pdf_string(text: str) -> bytes:
    data = text.encode("cp1252", "replace")
    return data.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def write_pdf(path, title: str, subtitle: str, headers: list, rows: list) -> None:
    margin, size, row_h, head_h = 36.0, 9.0, 21.0, 26.0
    title, subtitle = _text(title), _text(subtitle)
    headers = [_text(h) for h in headers]
    body = [[_text(row[i]) if i < len(row) else "" for i in range(len(headers))] for row in rows]

    natural = []
    for i, header in enumerate(headers):
        longest = max([_text_width(header, size, True)] + [_text_width(r[i], size) for r in body[:400]])
        natural.append(min(max(longest + 16, 44.0), 240.0))
    landscape = sum(natural) > 595 - 2 * margin
    page_w, page_h = (842.0, 595.0) if landscape else (595.0, 842.0)
    avail = page_w - 2 * margin
    scale = avail / sum(natural) if natural else 1.0
    widths = [w * scale for w in natural]

    def text_op(x: float, y: float, text: str, font: str, font_size: float, color: tuple) -> bytes:
        r, g, b = color
        return (f"{r} {g} {b} rg BT /{font} {font_size} Tf {x:.2f} {y:.2f} Td (".encode("latin-1")
                + _pdf_string(text) + b") Tj ET\n")

    def rect_op(x: float, y: float, w: float, h: float, color: tuple) -> bytes:
        r, g, b = color
        return f"{r} {g} {b} rg {x:.2f} {y:.2f} {w:.2f} {h:.2f} re f\n".encode("latin-1")

    blue, stripe, ink, gray, white = (0.145, 0.388, 0.922), (0.945, 0.961, 0.976), (0.06, 0.09, 0.16), (0.42, 0.47, 0.56), (1, 1, 1)
    pages: list[list[bytes]] = []

    def new_page(first: bool) -> tuple[list[bytes], float]:
        ops: list[bytes] = []
        top = page_h - margin
        if first:
            ops.append(text_op(margin, top - 16, _fit(title, avail, 18, True), "F2", 18, ink))
            stamp = datetime.now().strftime("%d %b %Y, %H:%M")
            line = f"{subtitle}   |   Generated {stamp}   |   {len(body)} rows" if subtitle else f"Generated {stamp}   |   {len(body)} rows"
            ops.append(text_op(margin, top - 34, _fit(line, avail, 9.5), "F1", 9.5, gray))
            top -= 52
        # header row
        ops.append(rect_op(margin, top - head_h, avail, head_h, blue))
        x = margin
        for header, width in zip(headers, widths):
            ops.append(text_op(x + 7, top - head_h / 2 - 3.2, _fit(header, width - 12, size, True), "F2", size, white))
            x += width
        pages.append(ops)
        return ops, top - head_h

    ops, y = new_page(True)
    bottom = margin + 22
    for index, row in enumerate(body):
        if y - row_h < bottom:
            ops, y = new_page(False)
        if index % 2 == 0:
            ops.append(rect_op(margin, y - row_h, avail, row_h, stripe))
        x = margin
        for value, width in zip(row, widths):
            ops.append(text_op(x + 7, y - row_h / 2 - 3.2, _fit(value, width - 12, size), "F1", size, ink))
            x += width
        y -= row_h
    if not body:
        ops.append(text_op(margin + 7, y - 16, "No rows to show.", "F1", size, gray))

    total_pages = len(pages)
    for number, ops in enumerate(pages, start=1):
        ops.append(text_op(margin, margin - 4, "School Portal", "F1", 8, gray))
        label = f"Page {number} of {total_pages}"
        ops.append(text_op(page_w - margin - _text_width(label, 8), margin - 4, label, "F1", 8, gray))

    objects: list[bytes] = [b"", b"", b"", b""]  # 1 catalog, 2 pages, 3 and 4 fonts (filled in below)
    kids = []
    for ops in pages:
        stream = zlib.compress(b"".join(ops))
        content_id = len(objects) + 2
        page_id = len(objects) + 1
        kids.append(f"{page_id} 0 R")
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_w:.0f} {page_h:.0f}] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content_id} 0 R >>".encode("latin-1"))
        objects.append(f"<< /Filter /FlateDecode /Length {len(stream)} >>\nstream\n".encode("latin-1")
                       + stream + b"\nendstream")
    objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>".encode("latin-1")
    objects[2] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    objects[3] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode("latin-1") + obj + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1")
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode("latin-1")
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n").encode("latin-1")
    Path(path).write_bytes(bytes(out))