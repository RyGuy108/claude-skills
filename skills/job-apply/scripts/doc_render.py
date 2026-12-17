"""Render resume blocks to a one-page PDF and a matching DOCX, stdlib only.

Both formats use the same measured layout (Helvetica metrics, exact line
heights), so the PDF's page check also holds for the DOCX. Text stays real
text in both, which is what applicant tracking systems parse.

Blocks are tuples:
  ("name", text) ("contact", text) ("section", title) ("para", text)
  ("entry", bold, rest, right) ("sub", text) ("bullet", text) ("line", label, text)
"""
from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass
from xml.sax.saxutils import escape

PAGE_W, PAGE_H = 612.0, 792.0
MARGIN_X, MARGIN_Y = 40.0, 36.0
TEXT_W = PAGE_W - 2 * MARGIN_X

# Adobe AFM advance widths (1/1000 em) for WinAnsi 32..126.
_HELV = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556,
         556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778,
         722, 278, 500, 667, 556, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278,
         278, 278, 469, 556, 333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
         556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]
_BOLD = [278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556,
         556, 556, 556, 556, 556, 556, 333, 333, 584, 584, 584, 611, 975, 722, 722, 722, 722, 667, 611, 778,
         722, 278, 556, 722, 611, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333,
         278, 333, 584, 556, 333, 556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611,
         611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584]
_EXTRA = {0x91: (222, 278), 0x92: (222, 278), 0x93: (333, 500), 0x94: (333, 500), 0x95: (350, 350),
          0x96: (556, 556), 0x97: (1000, 1000), 0xA0: (278, 278), 0xB7: (278, 278), 0xE9: (556, 556)}
FONTS = {"regular": ("F1", "Helvetica"), "bold": ("F2", "Helvetica-Bold"), "italic": ("F3", "Helvetica-Oblique")}

# size, line height, space before (points)
STYLE = {
    "name": (17, 20, 0), "contact": (9.5, 12, 0), "section": (10.5, 13, 7), "para": (9.5, 11.6, 4),
    "entry": (10, 12.4, 3), "sub": (9.5, 11.4, 0), "bullet": (9.5, 11.6, 0), "line": (9.5, 11.6, 0),
}
BULLET_INDENT = 12.0


SUBSTITUTES = str.maketrans({"→": "->", "≈": "~", "×": "x"})
HEADING_GAP = 6.0


def encode(text: str) -> bytes:
    return text.translate(SUBSTITUTES).encode("cp1252", errors="replace")


def unprintable(text: str) -> list[str]:
    """Characters the PDF's WinAnsi fonts cannot show (they would print as '?')."""
    return sorted({c for c in text.translate(SUBSTITUTES) if not c.encode("cp1252", errors="ignore")})


def width(text: str, font: str, size: float) -> float:
    table = _BOLD if font == "bold" else _HELV
    total = 0
    for byte in encode(text):
        if 32 <= byte <= 126:
            total += table[byte - 32]
        else:
            total += _EXTRA.get(byte, (556, 556))[1 if font == "bold" else 0]
    return total * size / 1000


def wrap(text: str, font: str, size: float, first: float, rest: float) -> list[str]:
    lines, current, limit = [], "", first
    for word in text.split():
        candidate = f"{current} {word}" if current else word
        if current and width(candidate, font, size) > limit:
            lines.append(current)
            current, limit = word, rest
        else:
            current = candidate
    return lines + [current] if current else lines or [""]


def pack(parts: list[str], sep: str, font: str, size: float, limit: float) -> list[str]:
    """Greedily join parts with sep into rows no wider than limit."""
    rows: list[str] = []
    for part in parts:
        candidate = f"{rows[-1]}{sep}{part}" if rows else part
        if rows and width(candidate, font, size) <= limit:
            rows[-1] = candidate
        else:
            rows.append(part)
    return rows or [""]


@dataclass
class Run:
    x: float
    text: str
    font: str
    size: float


@dataclass
class Line:
    y: float  # baseline
    runs: list[Run]
    rule: bool = False


class LayoutError(Exception):
    pass


class PageOverflow(LayoutError):
    pass


def layout(blocks: list[tuple]) -> tuple[list[Line], float]:
    """Place blocks on one Letter page. Returns lines and the fraction of the
    page used; raises PageOverflow with the overflow in lines if it doesn't fit,
    or LayoutError if an entry heading would overprint its dates."""
    lines: list[Line] = []
    y = PAGE_H - MARGIN_Y
    for block in blocks:
        kind = block[0]
        size, lead, before = STYLE[kind]
        if lines:
            y -= before
        if kind in ("name", "contact"):
            font = "bold" if kind == "name" else "regular"
            # A long contact line wraps at its " · " separators; each line is centred.
            rows = [block[1]] if kind == "name" else pack(block[1].split(" · "), " · ", font, size, TEXT_W)
            for row in rows:
                y -= lead
                lines.append(Line(y, [Run((PAGE_W - width(row, font, size)) / 2, row, font, size)]))
        elif kind == "section":
            y -= lead
            lines.append(Line(y, [Run(MARGIN_X, block[1].upper(), "bold", size)], rule=True))
            y -= 3
        elif kind == "entry":
            _, bold, rest, right = block
            left = width(bold, "bold", size) + width(rest, "regular", size)
            if left + (HEADING_GAP + width(right, "regular", size) if right else 0) > TEXT_W:
                raise LayoutError(f"entry heading '{bold}{rest}' is too wide to share a line with '{right}'; "
                                  "shorten its title, org or location in the profile")
            y -= lead
            runs = [Run(MARGIN_X, bold, "bold", size)]
            if rest:
                runs.append(Run(MARGIN_X + width(bold, "bold", size), rest, "regular", size))
            if right:
                runs.append(Run(PAGE_W - MARGIN_X - width(right, "regular", size), right, "regular", size))
            lines.append(Line(y, runs))
        elif kind in ("para", "sub", "bullet"):
            font = "italic" if kind == "sub" else "regular"
            indent = BULLET_INDENT if kind == "bullet" else 0
            for i, text in enumerate(wrap(block[1], font, size, TEXT_W - indent, TEXT_W - indent)):
                y -= lead
                runs = [Run(MARGIN_X + indent, text, font, size)]
                if kind == "bullet" and i == 0:
                    runs.insert(0, Run(MARGIN_X + 2, "•", "regular", size))
                lines.append(Line(y, runs))
        elif kind == "line":
            _, label, text = block
            label = f"{label}: "
            offset = width(label, "bold", size)
            for i, chunk in enumerate(wrap(text, "regular", size, TEXT_W - offset, TEXT_W)):
                y -= lead
                runs = [Run(MARGIN_X + (offset if i == 0 else 0), chunk, "regular", size)]
                if i == 0:
                    runs.insert(0, Run(MARGIN_X, label, "bold", size))
                lines.append(Line(y, runs))
        else:
            raise ValueError(f"unknown block kind {kind!r}")
    if y < MARGIN_Y:
        over = (MARGIN_Y - y) / STYLE["bullet"][1]
        raise PageOverflow(f"content runs about {over:.1f} lines past one page; drop or shorten bullets")
    used = (PAGE_H - MARGIN_Y - y) / (PAGE_H - 2 * MARGIN_Y)
    return lines, used


def _pdf_string(text: str) -> bytes:
    out = bytearray(b"(")
    for byte in encode(text):
        if byte in b"()\\":
            out += b"\\" + bytes([byte])
        elif 32 <= byte <= 126:
            out.append(byte)
        else:
            out += f"\\{byte:03o}".encode()
    return bytes(out + b")")


def render_pdf(lines: list[Line], title: str, author: str) -> bytes:
    stream = bytearray()
    for line in lines:
        for run in line.runs:
            stream += f"BT /{FONTS[run.font][0]} {run.size:g} Tf {run.x:.2f} {line.y:.2f} Td ".encode()
            stream += _pdf_string(run.text) + b" Tj ET\n"
        if line.rule:
            ry = line.y - 3
            stream += f"0.6 w {MARGIN_X:.2f} {ry:.2f} m {PAGE_W - MARGIN_X:.2f} {ry:.2f} l S\n".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W:g} {PAGE_H:g}] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R /F2 6 0 R /F3 7 0 R >> >> >>".encode(),
        f"<< /Length {len(stream)} >>\nstream\n".encode() + bytes(stream) + b"endstream",
    ]
    for key in ("regular", "bold", "italic"):
        objects.append(f"<< /Type /Font /Subtype /Type1 /BaseFont /{FONTS[key][1]} /Encoding /WinAnsiEncoding >>".encode())
    objects.append(b"<< /Title " + _pdf_string(title) + b" /Author " + _pdf_string(author) + b" /Producer (job-apply) >>")
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info {len(objects)} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def _twips(points: float) -> int:
    return round(points * 20)


def _run(text: str, font: str, size: float, tab_before: bool = False) -> str:
    props = "<w:rFonts w:ascii=\"Arial\" w:hAnsi=\"Arial\" w:cs=\"Arial\"/>"
    props += "<w:b/>" if font == "bold" else "<w:i/>" if font == "italic" else ""
    props += f"<w:sz w:val=\"{round(size * 2)}\"/>"
    tab = "<w:tab/>" if tab_before else ""
    return f"<w:r><w:rPr>{props}</w:rPr>{tab}<w:t xml:space=\"preserve\">{escape(text)}</w:t></w:r>"


def _paragraph(kind: str, runs: str, first: bool, *, border: bool = False, tab: tuple[str, float] | None = None,
               hanging: float = 0, center: bool = False) -> str:
    """One paragraph; pPr children are emitted in the order the schema requires."""
    size, lead, before = STYLE[kind]
    ppr = ""
    if border:
        ppr += "<w:pBdr><w:bottom w:val=\"single\" w:sz=\"6\" w:space=\"1\" w:color=\"000000\"/></w:pBdr>"
    if tab:
        ppr += f"<w:tabs><w:tab w:val=\"{tab[0]}\" w:pos=\"{_twips(tab[1])}\"/></w:tabs>"
    ppr += (f"<w:spacing w:before=\"{0 if first else _twips(before)}\" w:after=\"0\" "
            f"w:line=\"{_twips(lead)}\" w:lineRule=\"exact\"/>")
    if hanging:
        ppr += f"<w:ind w:left=\"{_twips(hanging)}\" w:hanging=\"{_twips(hanging)}\"/>"
    if center:
        ppr += "<w:jc w:val=\"center\"/>"
    return f"<w:p><w:pPr>{ppr}</w:pPr>{runs}</w:p>"


def render_docx(blocks: list[tuple], title: str, author: str) -> bytes:
    body = []
    for i, block in enumerate(blocks):
        kind = block[0]
        size = STYLE[kind][0]
        first = i == 0
        if kind in ("name", "contact"):
            font = "bold" if kind == "name" else "regular"
            body.append(_paragraph(kind, _run(block[1], font, size), first, center=True))
        elif kind == "section":
            body.append(_paragraph(kind, _run(block[1].upper(), "bold", size), first, border=True))
        elif kind == "entry":
            _, bold, rest, right = block
            runs = _run(bold, "bold", size) + (_run(rest, "regular", size) if rest else "")
            runs += _run(right, "regular", size, tab_before=True) if right else ""
            body.append(_paragraph(kind, runs, first, tab=("right", TEXT_W)))
        elif kind == "bullet":
            runs = _run("•", "regular", size) + _run(block[1], "regular", size, tab_before=True)
            body.append(_paragraph(kind, runs, first, tab=("left", BULLET_INDENT), hanging=BULLET_INDENT))
        elif kind == "line":
            body.append(_paragraph(kind, _run(f"{block[1]}: ", "bold", size) + _run(block[2], "regular", size), first))
        else:
            body.append(_paragraph(kind, _run(block[1], "italic" if kind == "sub" else "regular", size), first))
    section = (f"<w:sectPr><w:pgSz w:w=\"{_twips(PAGE_W)}\" w:h=\"{_twips(PAGE_H)}\"/>"
               f"<w:pgMar w:top=\"{_twips(MARGIN_Y)}\" w:right=\"{_twips(MARGIN_X)}\" w:bottom=\"{_twips(MARGIN_Y)}\" "
               f"w:left=\"{_twips(MARGIN_X)}\" w:header=\"0\" w:footer=\"0\" w:gutter=\"0\"/></w:sectPr>")
    document = ("<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
                "<w:document xmlns:w=\"http://schemas.openxmlformats.org/wordprocessingml/2006/main\">"
                f"<w:body>{''.join(body)}{section}</w:body></w:document>")
    core = ("<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
            "<cp:coreProperties xmlns:cp=\"http://schemas.openxmlformats.org/package/2006/metadata/core-properties\" "
            "xmlns:dc=\"http://purl.org/dc/elements/1.1/\">"
            f"<dc:title>{escape(title)}</dc:title><dc:creator>{escape(author)}</dc:creator></cp:coreProperties>")
    content_types = ("<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
                     "<Types xmlns=\"http://schemas.openxmlformats.org/package/2006/content-types\">"
                     "<Default Extension=\"rels\" ContentType=\"application/vnd.openxmlformats-package.relationships+xml\"/>"
                     "<Default Extension=\"xml\" ContentType=\"application/xml\"/>"
                     "<Override PartName=\"/word/document.xml\" ContentType=\"application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml\"/>"
                     "<Override PartName=\"/docProps/core.xml\" ContentType=\"application/vnd.openxmlformats-package.core-properties+xml\"/>"
                     "</Types>")
    rels = ("<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
            "<Relationships xmlns=\"http://schemas.openxmlformats.org/package/2006/relationships\">"
            "<Relationship Id=\"rId1\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument\" Target=\"word/document.xml\"/>"
            "<Relationship Id=\"rId2\" Type=\"http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties\" Target=\"docProps/core.xml\"/>"
            "</Relationships>")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("word/document.xml", document)
        archive.writestr("docProps/core.xml", core)
    return buffer.getvalue()
