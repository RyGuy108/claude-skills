#!/usr/bin/env python3
"""KDP preflight: check a cover or interior PDF against KDP's print specs.

  python preflight.py cover  cover.pdf    --trim 8.5x8.5 --pages 32 --paper premium
  python preflight.py interior interior.pdf --trim 8.5x8.5 --paper premium
  add --json for machine-readable output; exit code 1 when anything FAILs.

Each check reports PASS, WARN or FAIL. FAIL means KDP is likely to reject the
file or print it wrong; WARN means it may print badly or KDP asks you not to do
it. Passing is a check against known rejection causes, not a promise that KDP
will accept the file.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import math
import os
import re
import sys
from dataclasses import dataclass, field, asdict
from typing import Iterator, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kdpspecs as K  # noqa: E402

import pypdfium2 as pdfium  # noqa: E402
import pypdfium2.raw as R  # noqa: E402
from pypdf import PdfReader  # noqa: E402
from pypdf.generic import ContentStream, IndirectObject  # noqa: E402

PT = K.PT
SIZE_TOL_IN = 0.01      # page size tolerance
EDGE_TOL_IN = 0.02      # "touches the edge" tolerance
POS_TOL_IN = 0.005      # rounding slack for margin checks
DPI_FAIL = 150
PLACEHOLDER_RE = re.compile(
    r"lorem ipsum|your (book )?title( here)?|author name|insert (text|image|title)|placeholder|"
    r"sample text|click to edit|type here|\[title\]|\[author\]|barcode here|template", re.I)


# ------------------------------------------------------------------ report
@dataclass
class Check:
    name: str
    status: str            # PASS | WARN | FAIL | INFO
    detail: str
    items: List[str] = field(default_factory=list)


@dataclass
class Report:
    file: str
    kind: str
    summary: str
    checks: List[Check] = field(default_factory=list)

    def add(self, name, status, detail, items=None):
        self.checks.append(Check(name, status, detail, list(items or [])[:12]))

    @property
    def result(self) -> str:
        st = [c.status for c in self.checks]
        return "FAIL" if "FAIL" in st else "WARN" if "WARN" in st else "PASS"

    def counts(self):
        return {s: sum(1 for c in self.checks if c.status == s) for s in ("PASS", "WARN", "FAIL", "INFO")}

    def text(self) -> str:
        lines = [f"KDP preflight: {os.path.basename(self.file)}", f"  {self.summary}", ""]
        order = {"FAIL": 0, "WARN": 1, "PASS": 2, "INFO": 3}
        for c in sorted(self.checks, key=lambda c: order[c.status]):
            lines.append(f"  {c.status:<4}  {c.name}: {c.detail}")
            for it in c.items:
                lines.append(f"          - {it}")
        n = self.counts()
        lines += ["", f"Result: {self.result}  ({n['FAIL']} fail, {n['WARN']} warn, {n['PASS']} pass)",
                  "A pass means no known rejection cause was found, not that KDP is sure to accept the file."]
        return "\n".join(lines)

    def to_dict(self):
        return {"file": self.file, "kind": self.kind, "summary": self.summary, "result": self.result,
                "counts": self.counts(), "checks": [asdict(c) for c in self.checks]}


# ------------------------------------------------------------------ geometry helpers
def mat_mul(m1, m2):
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return (a1 * a2 + b1 * c2, a1 * b2 + b1 * d2, c1 * a2 + d1 * c2, c1 * b2 + d1 * d2,
            e1 * a2 + f1 * c2 + e2, e1 * b2 + f1 * d2 + f2)


def apply_bbox(bb, m):
    x0, y0, x1, y1 = bb
    pts = [(x0, y0), (x0, y1), (x1, y0), (x1, y1)]
    a, b, c, d, e, f = m
    xs = [x * a + y * c + e for x, y in pts]
    ys = [x * b + y * d + f for x, y in pts]
    return min(xs), min(ys), max(xs), max(ys)


IDENT = (1, 0, 0, 1, 0, 0)


def to_in(bb):
    return tuple(v / PT for v in bb)


def overlaps(a, b, tol=0.0):
    return a[0] < b[2] - tol and a[2] > b[0] + tol and a[1] < b[3] - tol and a[3] > b[1] + tol


def inside(a, b, tol=POS_TOL_IN):
    return a[0] >= b[0] - tol and a[1] >= b[1] - tol and a[2] <= b[2] + tol and a[3] <= b[3] + tol


def area(r):
    return max(0, r[2] - r[0]) * max(0, r[3] - r[1])


def fmt_rect(r):
    return f"({r[0]:.3f}, {r[1]:.3f})-({r[2]:.3f}, {r[3]:.3f}) in"


# ------------------------------------------------------------------ pdfium object walk
@dataclass
class Obj:
    kind: str                 # text | image | path | shading
    bbox: Tuple[float, ...]   # inches, page space
    matrix: Tuple[float, ...]
    text: str = ""
    font: str = ""
    embedded: bool = True
    size_pt: float = 0.0
    px: Tuple[int, int] = (0, 0)
    dpi: float = 0.0
    colorspace: int = 0
    white_fill: bool = False


def _get_matrix(o):
    m = R.FS_MATRIX()
    if not R.FPDFPageObj_GetMatrix(o, ctypes.byref(m)):
        return IDENT
    return (m.a, m.b, m.c, m.d, m.e, m.f)


def _get_bounds(o):
    l, b, r, t = (ctypes.c_float() for _ in range(4))
    R.FPDFPageObj_GetBounds(o, ctypes.byref(l), ctypes.byref(b), ctypes.byref(r), ctypes.byref(t))
    return l.value, b.value, r.value, t.value


def _text_of(o, textpage):
    n = R.FPDFTextObj_GetText(o, textpage, None, 0)
    if n <= 2:
        return ""
    buf = (ctypes.c_ushort * n)()
    R.FPDFTextObj_GetText(o, textpage, buf, n)
    return bytes(buf).decode("utf-16-le", errors="ignore").rstrip("\x00")


def _font_info(o):
    f = R.FPDFTextObj_GetFont(o)
    if not f:
        return "?", True
    n = R.FPDFFont_GetBaseFontName(f, None, 0)
    name = "?"
    if n > 1:
        buf = ctypes.create_string_buffer(n)
        R.FPDFFont_GetBaseFontName(f, buf, n)
        name = buf.value.decode("latin-1", errors="ignore")
    return name, bool(R.FPDFFont_GetIsEmbedded(f))


def walk(page, textpage) -> Iterator[Obj]:
    def rec(get_count, get_obj, parent_m, depth):
        for i in range(get_count()):
            o = get_obj(i)
            t = R.FPDFPageObj_GetType(o)
            m = _get_matrix(o)
            if t == R.FPDF_PAGEOBJ_FORM:
                if depth > 12:
                    continue
                fm = mat_mul(m, parent_m)
                yield from rec(lambda o=o: R.FPDFFormObj_CountObjects(o),
                               lambda k, o=o: R.FPDFFormObj_GetObject(o, k), fm, depth + 1)
                continue
            bb = to_in(apply_bbox(_get_bounds(o), parent_m))
            full = mat_mul(m, parent_m)
            if t == R.FPDF_PAGEOBJ_TEXT:
                if R.FPDFTextObj_GetTextRenderMode(o) == R.FPDF_TEXTRENDERMODE_INVISIBLE:
                    continue
                txt = _text_of(o, textpage)
                if not txt.strip():
                    continue
                sz = ctypes.c_float()
                R.FPDFTextObj_GetFontSize(o, ctypes.byref(sz))
                scale = math.sqrt(abs(full[0] * full[3] - full[1] * full[2]))
                name, emb = _font_info(o)
                yield Obj("text", bb, full, text=txt, font=name, embedded=emb, size_pt=sz.value * scale)
            elif t == R.FPDF_PAGEOBJ_IMAGE:
                w, h = ctypes.c_uint(), ctypes.c_uint()
                R.FPDFImageObj_GetImagePixelSize(o, ctypes.byref(w), ctypes.byref(h))
                wpt = math.hypot(full[0], full[1]); hpt = math.hypot(full[2], full[3])
                dpi = min(w.value / (wpt / PT) if wpt else 0, h.value / (hpt / PT) if hpt else 0)
                meta = R.FPDF_IMAGEOBJ_METADATA()
                cs = 0
                if R.FPDFImageObj_GetImageMetadata(o, page.raw, ctypes.byref(meta)):
                    cs = meta.colorspace
                yield Obj("image", bb, full, px=(w.value, h.value), dpi=dpi, colorspace=cs)
            elif t == R.FPDF_PAGEOBJ_PATH:
                fillmode, stroke = ctypes.c_int(), ctypes.c_int()
                R.FPDFPath_GetDrawMode(o, ctypes.byref(fillmode), ctypes.byref(stroke))
                r, g, b, a = (ctypes.c_uint() for _ in range(4))
                white = False
                if fillmode.value and not stroke.value:
                    R.FPDFPageObj_GetFillColor(o, ctypes.byref(r), ctypes.byref(g), ctypes.byref(b), ctypes.byref(a))
                    white = r.value > 250 and g.value > 250 and b.value > 250
                if not fillmode.value and not stroke.value:
                    continue  # clip-only path
                yield Obj("path", bb, full, white_fill=white)
            elif t == R.FPDF_PAGEOBJ_SHADING:
                yield Obj("shading", bb, full)

    yield from rec(lambda: R.FPDFPage_CountObjects(page.raw), lambda k: R.FPDFPage_GetObject(page.raw, k), IDENT, 0)


# ------------------------------------------------------------------ pypdf colour / transparency scan
def _resolve(o):
    return o.get_object() if isinstance(o, IndirectObject) else o


def _cs_kind(cs, resources) -> str:
    cs = _resolve(cs)
    name = str(cs[0] if hasattr(cs, "__getitem__") and not isinstance(cs, str) else cs)
    if name in ("/DeviceRGB", "/CalRGB", "/RGB"):
        return "rgb"
    if name in ("/DeviceCMYK", "/CMYK"):
        return "cmyk"
    if name in ("/DeviceGray", "/CalGray", "/G"):
        return "gray"
    if name == "/ICCBased":
        try:
            n = int(_resolve(cs[1]).get("/N", 3))
            return {1: "gray", 3: "rgb", 4: "cmyk"}.get(n, "other")
        except Exception:
            return "other"
    if name in ("/Separation", "/DeviceN"):
        return "spot"
    if name == "/Indexed":
        return _cs_kind(cs[1], resources)
    if name == "/Pattern":
        return "pattern"
    if name == "/Lab":
        return "lab"
    if resources is not None:
        named = _resolve(resources.get("/ColorSpace", {})) if hasattr(resources, "get") else {}
        if named and name in named:
            return _cs_kind(named[name], None)
    return "other"


def scan_pdf_objects(reader: PdfReader):
    """Return per-page sets of colour kinds and transparency findings."""
    out = []
    for pno, page in enumerate(reader.pages):
        kinds, trans, notes, colored_vector = set(), [], [], False
        seen = set()

        def scan(container, resources, depth=0):
            nonlocal colored_vector
            if depth > 10:
                return
            resources = _resolve(resources) or {}
            # ExtGState
            for gname, gs in (_resolve(resources.get("/ExtGState", {})) or {}).items():
                gs = _resolve(gs)
                ca = [float(gs.get(k, 1)) for k in ("/CA", "/ca")]
                if min(ca) < 0.999:
                    trans.append(f"opacity {min(ca):.2f} (graphics state {gname})")
                sm = gs.get("/SMask")
                if sm is not None and str(_resolve(sm)) != "/None":
                    trans.append(f"soft mask (graphics state {gname})")
                bm = gs.get("/BM")
                if bm is not None and str(_resolve(bm)) not in ("/Normal", "/Compatible"):
                    trans.append(f"blend mode {bm} (graphics state {gname})")
            for nm, cs in (_resolve(resources.get("/ColorSpace", {})) or {}).items():
                k = _cs_kind(cs, None)
                if k == "spot":
                    kinds.add("spot")
            for xname, xo in (_resolve(resources.get("/XObject", {})) or {}).items():
                ref = getattr(xo, "idnum", None)
                xo = _resolve(xo)
                if ref is not None:
                    if ref in seen:
                        continue
                    seen.add(ref)
                st = str(xo.get("/Subtype"))
                if st == "/Image":
                    if xo.get("/ImageMask"):
                        continue
                    kinds.add(_cs_kind(xo.get("/ColorSpace", "/DeviceGray"), resources))
                    if xo.get("/SMask") is not None:
                        trans.append(f"image {xname} has a soft mask (alpha channel)")
                elif st == "/Form":
                    grp = _resolve(xo.get("/Group"))
                    if grp is not None and str(grp.get("/S")) == "/Transparency":
                        notes.append(f"form {xname} is a transparency group")
                    scan(xo, xo.get("/Resources", resources), depth + 1)
            # content stream operators
            try:
                cs_obj = container.get_contents() if container is page else ContentStream(container, reader)
                if cs_obj is None:
                    return
                for operands, op in cs_obj.operations:
                    op = op.decode("latin-1") if isinstance(op, bytes) else op
                    if op in ("rg", "RG"):
                        kinds.add("rgb")
                        vals = [float(v) for v in operands]
                        if max(vals) - min(vals) > 0.02:
                            colored_vector = True
                    elif op in ("k", "K"):
                        kinds.add("cmyk")
                        if any(float(v) > 0.02 for v in operands[:3]):
                            colored_vector = True
                    elif op in ("g", "G"):
                        kinds.add("gray")
                    elif op in ("cs", "CS") and operands:
                        k = _cs_kind(operands[0], resources)
                        if k not in ("pattern", "other"):
                            kinds.add(k)
                    elif op == "sh":
                        kinds.add("shading")
            except Exception as ex:  # unusual streams shouldn't stop the report
                notes.append(f"couldn't parse a content stream ({type(ex).__name__})")

        scan(page, page.get("/Resources", {}))
        grp = _resolve(page.get("/Group"))
        if grp is not None and str(grp.get("/S")) == "/Transparency":
            notes.append("page is a transparency group")
        out.append({"page": pno + 1, "kinds": kinds, "transparency": trans, "notes": notes,
                    "colored_vector": colored_vector})
    return out


# ------------------------------------------------------------------ shared checks
def check_file_basics(rep: Report, path: str, hard_mb: float, soft_mb: Optional[float]) -> Optional[PdfReader]:
    mb = os.path.getsize(path) / 1e6
    if mb > hard_mb:
        rep.add("File size", "FAIL", f"{mb:.0f} MB; KDP won't convert files over {hard_mb:.0f} MB.")
    elif soft_mb and mb > soft_mb:
        rep.add("File size", "WARN", f"{mb:.1f} MB; KDP recommends {soft_mb:.0f} MB or less.")
    else:
        rep.add("File size", "PASS", f"{mb:.1f} MB.")
    try:
        reader = PdfReader(path)
    except Exception as ex:
        rep.add("Opens as PDF", "FAIL", f"Couldn't read the file as a PDF ({ex}).")
        return None
    if reader.is_encrypted:
        rep.add("Not password-protected", "FAIL", "The PDF is encrypted; KDP needs an unlocked file.")
        return None
    return reader


def check_fonts(rep: Report, objs_by_page, label="Fonts embedded"):
    bad = {}
    small = []
    for pno, objs in objs_by_page:
        for o in objs:
            if o.kind != "text":
                continue
            if not o.embedded:
                bad.setdefault(o.font, []).append(pno)
            if 0 < o.size_pt < 7 - 0.05:
                small.append(f"page {pno}: {o.size_pt:.1f} pt \"{o.text.strip()[:40]}\"")
    if bad:
        rep.add(label, "FAIL", f"{len(bad)} font(s) not embedded. Re-export with fonts embedded (or outlined).",
                [f"{f} (pages {', '.join(map(str, sorted(set(p))[:8]))})" for f, p in bad.items()])
    else:
        rep.add(label, "PASS", "All fonts used are embedded.")
    if small:
        rep.add("Minimum text size", "WARN", f"{len(small)} text run(s) under KDP's 7 pt minimum.", small)
    else:
        rep.add("Minimum text size", "PASS", "No text under 7 pt.")


def check_dpi(rep: Report, objs_by_page):
    low, bad = [], []
    for pno, objs in objs_by_page:
        for o in objs:
            if o.kind != "image" or o.dpi <= 0:
                continue
            w_in, h_in = o.bbox[2] - o.bbox[0], o.bbox[3] - o.bbox[1]
            if w_in < 0.15 and h_in < 0.15:
                continue
            msg = f"page {pno}: {o.px[0]}x{o.px[1]} px image at {w_in:.2f}x{h_in:.2f} in = {o.dpi:.0f} DPI"
            if o.dpi < DPI_FAIL:
                bad.append(msg)
            elif o.dpi < 299.5:
                low.append(msg)
    if bad:
        rep.add("Image resolution", "FAIL", f"{len(bad)} image(s) under {DPI_FAIL} DPI; they will print visibly blurry "
                "(KDP's minimum is 300).", bad + low)
    elif low:
        rep.add("Image resolution", "WARN", f"{len(low)} image(s) under KDP's 300 DPI minimum.", low)
    else:
        rep.add("Image resolution", "PASS", "All images 300 DPI or more at their printed size.")


def check_color_and_transparency(rep: Report, scan, cover: bool, ink: str):
    kinds = set().union(*(s["kinds"] for s in scan)) if scan else set()
    trans = [f"page {s['page']}: {t}" for s in scan for t in s["transparency"]]
    notes = [f"page {s['page']}: {n}" for s in scan for n in s["notes"]]
    if "spot" in kinds:
        rep.add("Spot colours", "FAIL", "Spot (Separation/DeviceN) colours found; KDP needs them converted to CMYK.")
    else:
        rep.add("Spot colours", "PASS", "None.")
    process = kinds & {"rgb", "cmyk"}
    if cover:
        if process == {"rgb", "cmyk"}:
            rep.add("Colour space", "WARN", "Mixes RGB and CMYK; KDP asks for one colour space. Rebuild in CMYK.")
        elif "rgb" in process:
            rep.add("Colour space", "WARN", "RGB content. KDP asks for CMYK; it converts RGB itself, so colours may shift "
                    "(bright blues and greens most).")
        elif "lab" in kinds:
            rep.add("Colour space", "WARN", "Lab colour found; convert to CMYK.")
        else:
            rep.add("Colour space", "PASS", f"{'CMYK' if 'cmyk' in kinds else 'Grayscale'} only.")
    else:
        if ink == "bw":
            colored = any(s["colored_vector"] for s in scan)
            if colored or process:
                rep.add("Colour in a black-ink book", "WARN" if colored else "INFO",
                        "Colour content found in a black-ink interior; it will print in grayscale. "
                        "Check contrast, and that colour-coded content still reads." if colored else
                        "Images or text are stored in a colour space; they'll print in grayscale.")
            else:
                rep.add("Colour in a black-ink book", "PASS", "Grayscale only.")
        else:
            if process == {"rgb", "cmyk"}:
                rep.add("Colour space", "WARN", "Mixes RGB and CMYK; colour may shift between pages.")
            else:
                rep.add("Colour space", "PASS", (" and ".join(k.upper() for k in sorted(process)) + " only.")
                        if process else "Grayscale only.")
    if trans:
        rep.add("Transparency flattened", "WARN", "Live transparency found. KDP asks for all transparency to be "
                "flattened; it can print with missing or wrong content.", trans)
    else:
        rep.add("Transparency flattened", "PASS", "No live transparency.")
    if notes:
        rep.add("Other", "INFO", "Notes from the PDF structure.", notes)


def page_sizes(reader: PdfReader):
    out = []
    for p in reader.pages:
        mb = p.mediabox
        cb = p.cropbox
        rot = int(p.get("/Rotate", 0) or 0) % 360
        w, h = float(mb.width) / PT, float(mb.height) / PT
        if rot in (90, 270):
            w, h = h, w
        out.append({"w": w, "h": h, "crop_differs": [float(v) for v in cb] != [float(v) for v in mb], "rotate": rot})
    return out


def collect_objects(path: str):
    pdf = pdfium.PdfDocument(path)
    res = []
    texts = []
    for i in range(len(pdf)):
        page = pdf[i]
        tp = page.get_textpage()
        objs = list(walk(page, tp.raw))
        try:
            texts.append(tp.get_text_range())
        except Exception:
            texts.append("")
        res.append((i + 1, objs))
        tp.close()
        page.close()
    pdf.close()
    return res, texts


# ------------------------------------------------------------------ cover
def preflight_cover(path: str, book: K.Book, override_size=None) -> Report:
    g = K.cover_geometry(book, override_size)
    summary = (f"{book.binding} cover, trim {book.trim} in, {book.print_pages} pages, {book.paper_spec['label']}. "
               f"Expected {g.width:.4f} x {g.height:.4f} in (spine {g.spine:.4f} in).")
    rep = Report(path, "cover", summary)
    for n in book.notes:
        rep.add("Book", "INFO", n)
    if book.binding == "hardcover" and not g.overridden:
        rep.add("Hardcover size source", "INFO", "Hardcover size uses third-party formulas (KDP publishes none). "
                "Pass --cover-size W H from KDP's cover calculator for an exact check.")
    lim = K.specs()["cover"]["file_size_mb"]
    reader = check_file_basics(rep, path, lim["hard_max"], lim["recommended_max"])
    if reader is None:
        return rep
    sizes = page_sizes(reader)
    if len(sizes) != 1:
        rep.add("Single page", "FAIL", f"Cover PDF has {len(sizes)} pages; KDP wants back, spine and front as one page.")
    else:
        rep.add("Single page", "PASS", "One page.")
    s0 = sizes[0]
    dw, dh = s0["w"] - g.width, s0["h"] - g.height
    if abs(dw) <= SIZE_TOL_IN and abs(dh) <= SIZE_TOL_IN:
        rep.add("Page size", "PASS", f"{s0['w']:.4f} x {s0['h']:.4f} in matches.")
    else:
        items = []
        if abs(dh) > SIZE_TOL_IN:
            items.append(f"height is {s0['h']:.4f} in; expected {g.height:.4f} (trim height + "
                         f"{'2 x wrap' if book.binding == 'hardcover' else '0.125 bleed top and bottom'}).")
        if abs(dw) > SIZE_TOL_IN:
            implied_spine = g.spine + dw
            per = book.paper_spec["spine_in_per_page"]
            if book.binding == "hardcover":
                implied_pages = (implied_spine - K.specs()["hardcover"]["spine_board_add"]["value"]) / per
            else:
                implied_pages = implied_spine / per
            items.append(f"width is {s0['w']:.4f} in; expected {g.width:.4f}. That width implies a "
                         f"{implied_spine:.4f} in spine (~{implied_pages:.0f} pages of this paper) vs "
                         f"{g.spine:.4f} in for {book.print_pages} pages.")
            if abs(dw) < 0.03 and abs(dh) <= SIZE_TOL_IN:
                items.append("Small difference: often a page count or paper type that changed after the cover was made.")
        rep.add("Page size", "FAIL", "Cover size doesn't match trim, page count and paper.", items)
    if s0["crop_differs"]:
        rep.add("Page boxes", "WARN", "CropBox differs from MediaBox; KDP uses the full page. Export without crop marks or slug.")
    if s0["rotate"]:
        rep.add("Page rotation", "INFO", f"Page has /Rotate {s0['rotate']}; size checked after rotation.")

    objs_by_page, texts = collect_objects(path)
    objs = objs_by_page[0][1] if objs_by_page else []
    # Without a matching size the rest of the geometry checks are unreliable, but still useful when close.
    check_fonts(rep, objs_by_page)
    check_dpi(rep, objs_by_page)

    # Text placement
    ok_spine, why_spine = book.spine_text_allowed()
    spine = g.spine_rect
    bad_safe, spine_bad, on_spine, crosses = [], [], [], []
    for o in objs:
        if o.kind != "text":
            continue
        t = o.text.strip()[:40]
        bb = o.bbox
        if bb[0] < spine[2] and bb[2] > spine[0]:
            if bb[0] < spine[0] - POS_TOL_IN or bb[2] > spine[2] + POS_TOL_IN:
                crosses.append(f"\"{t}\" at {fmt_rect(bb)} runs across a spine fold")
                continue
            on_spine.append(t)
            if not inside(bb, g.spine_text_area):
                spine_bad.append(f"\"{t}\" at {fmt_rect(bb)}: keep {K.specs()['cover']['spine_text']['clearance']} in "
                                 "from each spine edge and inside the top/bottom safe line")
            continue
        if not (inside(bb, g.back_safe) or inside(bb, g.front_safe)):
            where = "back" if bb[2] <= spine[0] + POS_TOL_IN else "front"
            bad_safe.append(f"{where}: \"{t}\" at {fmt_rect(bb)}")
    m = K.specs()["cover"]["text_inside_trim"]["value"]
    if bad_safe:
        msg = (f"Text closer than {m} in to the trim or spine fold" if book.binding == "paperback"
               else "Text outside the hardcover safe area (wrap, board edge or hinge)")
        rep.add("Text inside safe area", "FAIL", msg + "; it can be cut off.", bad_safe)
    else:
        rep.add("Text inside safe area", "PASS", "All front and back text is inside the safe area.")
    if crosses:
        rep.add("Text across spine folds", "FAIL", "Text crosses from a cover panel onto the spine.", crosses)
    if on_spine:
        if not ok_spine:
            rep.add("Spine text", "FAIL", why_spine + " Remove the spine text.", on_spine)
        elif spine_bad:
            rep.add("Spine text", "FAIL", "Spine text too close to the spine edges.", spine_bad)
        elif book.print_pages == K.specs()["cover"]["spine_text"]["min_pages"]:
            rep.add("Spine text", "WARN", why_spine, on_spine)
        else:
            rep.add("Spine text", "PASS", f"{len(on_spine)} text run(s) on the spine, with clearance.")
    else:
        rep.add("Spine text", "INFO", "No spine text found (fine for any page count)."
                if ok_spine else why_spine)

    # Barcode area
    bc = g.barcode
    back_area = area(g.back_trim)
    blockers_fail, blockers_warn = [], []
    for o in objs:
        if not overlaps(o.bbox, bc, tol=0.01):
            continue
        if o.kind == "text":
            blockers_fail.append(f"text \"{o.text.strip()[:40]}\" at {fmt_rect(o.bbox)}")
        elif o.kind in ("image", "path", "shading"):
            if o.kind == "path" and o.white_fill:
                continue
            clipped = (min(o.bbox[2], g.back_trim[2]) - max(o.bbox[0], g.back_trim[0])) * \
                      (min(o.bbox[3], g.back_trim[3]) - max(o.bbox[1], g.back_trim[1]))
            if clipped >= 0.6 * back_area:
                continue  # full-panel background is fine under KDP's white box
            blockers_warn.append(f"{o.kind} at {fmt_rect(o.bbox)}")
    where = f"{fmt_rect(bc)} (2 x 1.2 in, lower right of the back cover)"
    if blockers_fail:
        rep.add("Barcode area clear", "FAIL", f"Text inside the barcode area {where}; KDP's barcode will cover it.",
                blockers_fail + blockers_warn)
    elif blockers_warn:
        rep.add("Barcode area clear", "WARN", f"Artwork overlaps the barcode area {where}; it will be covered by "
                "KDP's white barcode box.", blockers_warn)
    else:
        rep.add("Barcode area clear", "PASS", f"Nothing but background in {where}.")
    if not K.specs()["cover"]["barcode"]["confirmed"] and book.binding == "paperback":
        rep.add("Barcode position", "INFO", "Box assumed 0.25 in from the spine fold and bottom trim; KDP states only "
                "'lower right of the back cover'. Keep the whole lower-right corner simple.")

    # Bleed coverage: something should reach every outer edge
    edge = g.edge
    W, H = g.width, g.height
    fills = [o for o in objs if o.kind in ("image", "path", "shading") and not (o.kind == "path" and o.white_fill)]
    missing = []
    for name, test in (("left", lambda b: b[0] <= EDGE_TOL_IN), ("right", lambda b: b[2] >= W - EDGE_TOL_IN),
                       ("bottom", lambda b: b[1] <= EDGE_TOL_IN), ("top", lambda b: b[3] >= H - EDGE_TOL_IN)):
        if not any(test(o.bbox) for o in fills):
            missing.append(name)
    if missing and fills:
        rep.add("Artwork reaches the bleed", "WARN", f"Nothing extends to the {', '.join(missing)} edge of the "
                f"{'wrap' if book.binding == 'hardcover' else 'bleed'}; a white sliver may show after trimming. "
                "(White backgrounds are fine.)")
    elif fills:
        rep.add("Artwork reaches the bleed", "PASS", "Background artwork reaches all four outside edges.")

    # Leftover template text
    hits = [m.group(0) for m in PLACEHOLDER_RE.finditer(" ".join(texts))]
    if hits:
        rep.add("Leftover template text", "WARN", "Looks like placeholder text.", sorted(set(hits)))
    else:
        rep.add("Leftover template text", "PASS", "None found.")

    check_color_and_transparency(rep, scan_pdf_objects(reader), cover=True, ink=book.ink)
    return rep


# ------------------------------------------------------------------ interior
def preflight_interior(path: str, trim: str, paper: str, marketplace="us", allow_custom=False,
                       bleed: Optional[bool] = None, binding: str = "paperback") -> Report:
    rep = Report(path, "interior", "")
    lim = K.specs()["interior"]["max_file_mb"]["value"]
    reader = check_file_basics(rep, path, lim, None)
    if reader is None:
        rep.summary = f"interior, trim {trim}"
        return rep
    n = len(reader.pages)
    try:
        book = K.Book.make(trim, max(n, 1), paper, binding, marketplace, allow_custom)
        rep.add("Page count", "PASS", f"{n} pages ({book.print_pages} printed) is within KDP's range for "
                f"{book.paper_spec['label']} at {book.trim}.")
        for note in book.notes:
            rep.add("Page count note", "INFO", note)
    except K.SpecError as e:
        rep.add("Page count", "FAIL", str(e))
        try:
            w, h = K.parse_trim(trim)
            book = K.Book(w, h, max(n, 24), K.norm_paper(paper), binding, marketplace)
        except K.SpecError as e2:
            rep.add("Trim / paper", "FAIL", str(e2))
            rep.summary = f"interior, trim {trim}"
            return rep
    sizes = page_sizes(reader)
    nb = K.interior_page_size(book, False)
    wb = K.interior_page_size(book, True)

    def match(s, t):
        return abs(s["w"] - t[0]) <= SIZE_TOL_IN and abs(s["h"] - t[1]) <= SIZE_TOL_IN

    n_nb = sum(match(s, nb) for s in sizes)
    n_wb = sum(match(s, wb) for s in sizes)
    if bleed is None:
        bleed = n_wb > n_nb
    expect = wb if bleed else nb
    wrong = [f"page {i + 1}: {s['w']:.3f} x {s['h']:.3f} in" for i, s in enumerate(sizes) if not match(s, expect)]
    distinct = {(round(s["w"], 3), round(s["h"], 3)) for s in sizes}
    rep.summary = (f"interior, trim {book.trim} in, {n} pages, {book.paper_spec['label']}, "
                   f"{'with bleed' if bleed else 'no bleed'} (expected page {expect[0]:.3f} x {expect[1]:.3f} in), "
                   f"gutter {K.gutter_margin(book.print_pages)} in.")
    if wrong:
        detail = (f"{len(wrong)} page(s) aren't {expect[0]:.3f} x {expect[1]:.3f} in "
                  f"({'trim + 0.125 wide, + 0.25 tall' if bleed else 'the trim size'}).")
        if len(distinct) > 1:
            detail += " The file mixes page sizes; KDP needs every page the same size."
        rep.add("Page size", "FAIL", detail, wrong)
    else:
        rep.add("Page size", "PASS", f"All pages {expect[0]:.3f} x {expect[1]:.3f} in.")
    if any(s["crop_differs"] for s in sizes):
        rep.add("Page boxes", "WARN", "Some pages have a CropBox different from the MediaBox; export without crop marks.")

    objs_by_page, texts = collect_objects(path)
    check_fonts(rep, objs_by_page)
    check_dpi(rep, objs_by_page)

    text_bad, img_margin, edge_no_bleed, short_bleed, blank = [], [], [], [], []
    for pno, objs in objs_by_page:
        idx = pno - 1
        pw, ph = sizes[idx]["w"], sizes[idx]["h"]
        trim_r, live = K.interior_live_area(book, idx, bleed, book.print_pages)
        if not objs:
            blank.append(pno)
        for o in objs:
            bb = o.bbox
            if o.kind == "text":
                if not inside(bb, live):
                    text_bad.append(f"page {pno} ({'right' if idx % 2 == 0 else 'left'}-hand): "
                                    f"\"{o.text.strip()[:40]}\" at {fmt_rect(bb)}")
                continue
            if o.kind == "path" and o.white_fill:
                continue
            touches = [bb[0] <= EDGE_TOL_IN, bb[2] >= pw - EDGE_TOL_IN, bb[1] <= EDGE_TOL_IN, bb[3] >= ph - EDGE_TOL_IN]
            if not bleed:
                if any(touches):
                    edge_no_bleed.append(f"page {pno}: {o.kind} at {fmt_rect(bb)}")
                elif not inside(bb, live):
                    img_margin.append(f"page {pno}: {o.kind} at {fmt_rect(bb)}")
            else:
                # crosses trim on some side but stops short of the bleed edge?
                reaches_trim = [bb[0] <= trim_r[0] + EDGE_TOL_IN, bb[2] >= trim_r[2] - EDGE_TOL_IN,
                                bb[1] <= trim_r[1] + EDGE_TOL_IN, bb[3] >= trim_r[3] - EDGE_TOL_IN]
                # The gutter side has no bleed: reaching trim there is fine.
                gutter_side = 0 if idx % 2 == 0 else 1
                for side in range(4):
                    if side == gutter_side:
                        continue
                    if reaches_trim[side] and not touches[side]:
                        short_bleed.append(f"page {pno}: {o.kind} reaches the {['left', 'right', 'bottom', 'top'][side]} "
                                           f"trim but not the bleed edge ({fmt_rect(bb)})")
                        break
                if not any(reaches_trim) and not inside(bb, live):
                    img_margin.append(f"page {pno}: {o.kind} at {fmt_rect(bb)}")
    g = K.gutter_margin(book.print_pages)
    om = K.specs()["interior"]["outside_margin"]["bleed" if bleed else "no_bleed"]
    if text_bad:
        rep.add("Text inside margins", "FAIL", f"Text outside the live area (gutter {g} in, other margins {om} in "
                "from the trim). Page 1 is a right-hand page with its gutter on the left.", text_bad)
    else:
        rep.add("Text inside margins", "PASS", f"All text inside the margins (gutter {g} in, outside {om} in).")
    if edge_no_bleed:
        rep.add("Bleed setup", "FAIL", "Artwork runs to the page edge but the file isn't set up with bleed. Make every "
                f"page {wb[0]:.3f} x {wb[1]:.3f} in and extend that art 0.125 in past the trim.", edge_no_bleed)
    elif short_bleed:
        rep.add("Bleed setup", "WARN", "Artwork reaches the trim but stops short of the bleed edge; a white sliver "
                "may show.", short_bleed)
    else:
        rep.add("Bleed setup", "PASS", "With bleed: art that meets the trim continues to the bleed edge."
                if bleed else "No art runs to the page edge.")
    if img_margin:
        rep.add("Art inside margins", "WARN", "Images or shapes sit partly in the margin without bleeding off the page.",
                img_margin)
    hits = sorted({m.group(0) for t in texts for m in PLACEHOLDER_RE.finditer(t)})
    if hits:
        rep.add("Leftover template text", "WARN", "Looks like placeholder text.", hits)
    else:
        rep.add("Leftover template text", "PASS", "None found.")
    if blank:
        rep.add("Blank pages", "INFO", f"{len(blank)} blank page(s): {', '.join(map(str, blank[:20]))}"
                + (" ..." if len(blank) > 20 else "") + ". KDP may question many blank pages, especially at the end.")
    if n % 2:
        rep.add("Even page count", "INFO", f"{n} pages; KDP adds a blank page at the end to make {n + 1}.")
    check_color_and_transparency(rep, scan_pdf_objects(reader), cover=False, ink=book.ink)
    rep.add("Line weight", "INFO", "Not checked automatically: keep lines at least 0.75 pt and gray fills at least 10%.")
    return rep


# ------------------------------------------------------------------ CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pc = sub.add_parser("cover", help="Check a wraparound cover PDF")
    pc.add_argument("pdf")
    pc.add_argument("--trim", required=True)
    pc.add_argument("--pages", type=int, required=True, help="Interior page count")
    pc.add_argument("--paper", default="white")
    pc.add_argument("--binding", default="paperback", choices=["paperback", "hardcover"])
    pc.add_argument("--marketplace", default="us", choices=["us", "jp"])
    pc.add_argument("--custom-trim", action="store_true")
    pc.add_argument("--cover-size", nargs=2, type=float, metavar=("W", "H"),
                    help="Exact size from KDP's cover calculator")
    pc.add_argument("--json", action="store_true")
    pi = sub.add_parser("interior", help="Check an interior PDF")
    pi.add_argument("pdf")
    pi.add_argument("--trim", required=True)
    pi.add_argument("--paper", default="white")
    pi.add_argument("--binding", default="paperback", choices=["paperback", "hardcover"])
    pi.add_argument("--marketplace", default="us", choices=["us", "jp"])
    pi.add_argument("--custom-trim", action="store_true")
    g = pi.add_mutually_exclusive_group()
    g.add_argument("--bleed", dest="bleed", action="store_true", default=None)
    g.add_argument("--no-bleed", dest="bleed", action="store_false")
    pi.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if not os.path.exists(a.pdf):
        raise SystemExit(f"No such file: {a.pdf}")
    if a.cmd == "cover":
        try:
            book = K.Book.make(a.trim, a.pages, a.paper, a.binding, a.marketplace, a.custom_trim)
        except K.SpecError as e:
            raise SystemExit(f"Error: {e}")
        rep = preflight_cover(a.pdf, book, tuple(a.cover_size) if a.cover_size else None)
    else:
        rep = preflight_interior(a.pdf, a.trim, a.paper, a.marketplace, a.custom_trim, a.bleed, a.binding)
    print(json.dumps(rep.to_dict(), indent=2) if a.json else rep.text())
    return 1 if rep.result == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
