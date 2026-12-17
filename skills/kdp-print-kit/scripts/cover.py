#!/usr/bin/env python3
"""KDP wraparound cover builder.

Subcommands
  dims      print cover size, spine width and every guide rectangle (JSON or text)
  template  blank template with guides, like KDP's template generator (PNG + PDF)
  build     wraparound cover PDF (back, spine, front) from images and text,
            plus an optional preview PDF/PNG with guides drawn on top
  ebook     Kindle ebook cover JPEG (1600 x 2560 px) from the front image

Examples
  python cover.py dims --trim 8.5x8.5 --pages 32 --paper premium
  python cover.py template --trim 6x9 --pages 200 --paper cream --out tpl
  python cover.py build --trim 8.5x11 --pages 120 --paper white \
      --front front.png --back-color "#1d3557" --blurb blurb.txt \
      --title "Big Word Search" --author "R. Shankar" --out cover.pdf --preview
  python cover.py ebook --front front.png --out ebook.jpg
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
import tempfile
from typing import Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kdpspecs as K  # noqa: E402

from PIL import Image, ImageDraw, ImageFont, ImageOps  # noqa: E402

PT = K.PT
DPI = 300
MAX_PLACE_DPI = 600  # downsample anything sharper than this to keep files small

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/arial.ttf",
]
BODY_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
    "/System/Library/Fonts/Supplemental/Georgia.ttf",
    "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
    "C:/Windows/Fonts/georgia.ttf",
    "C:/Windows/Fonts/times.ttf",
] + FONT_CANDIDATES


def find_font(explicit: Optional[str], candidates) -> str:
    if explicit:
        if not os.path.exists(explicit):
            raise SystemExit(f"Font file not found: {explicit}")
        return explicit
    for c in candidates:
        if os.path.exists(c):
            return c
    raise SystemExit("No TrueType font found. Pass --font /path/to/font.ttf (KDP needs embedded fonts, "
                     "so the built-in PDF fonts can't be used).")


# ---------------------------------------------------------------- colour
def parse_hex(h: str) -> Tuple[float, float, float]:
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        raise SystemExit(f"Colour '{h}' should be a hex colour like #1d3557.")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def rgb_to_cmyk(r: float, g: float, b: float) -> Tuple[float, float, float, float]:
    """Simple GCR conversion (no ICC profile). Pure black maps to K only."""
    k = 1 - max(r, g, b)
    if k >= 0.9999:
        return 0.0, 0.0, 0.0, 1.0
    return ((1 - r - k) / (1 - k), (1 - g - k) / (1 - k), (1 - b - k) / (1 - k), k)


def luminance(rgb) -> float:
    r, g, b = rgb
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def image_to_cmyk(img: Image.Image) -> Image.Image:
    img = img.convert("RGB")
    try:
        import numpy as np
        a = np.asarray(img, dtype=np.float32) / 255.0
        k = 1 - a.max(axis=2)
        denom = np.where(k < 0.9999, 1 - k, 1.0)
        c = (1 - a[..., 0] - k) / denom
        m = (1 - a[..., 1] - k) / denom
        y = (1 - a[..., 2] - k) / denom
        out = np.stack([c, m, y, k], axis=2)
        out[k >= 0.9999] = (0, 0, 0, 1)
        return Image.fromarray(np.clip(out * 255 + 0.5, 0, 255).astype("uint8"), "CMYK")
    except ImportError:
        return img.convert("CMYK")


class Ink:
    """Colour helper that keeps the whole PDF in one colour space."""

    def __init__(self, cmyk: bool):
        self.cmyk = cmyk

    def color(self, rgb):
        from reportlab.lib.colors import CMYKColor, Color
        if self.cmyk:
            return CMYKColor(*rgb_to_cmyk(*rgb))
        return Color(*rgb)

    def black(self):
        from reportlab.lib.colors import CMYKColor, Color
        return CMYKColor(0, 0, 0, 1) if self.cmyk else Color(0, 0, 0)

    def white(self):
        from reportlab.lib.colors import CMYKColor, Color
        return CMYKColor(0, 0, 0, 0) if self.cmyk else Color(1, 1, 1)

    def image(self, img: Image.Image) -> Image.Image:
        return image_to_cmyk(img) if self.cmyk else img.convert("RGB")


# ---------------------------------------------------------------- images
def load_flat(path: str, bg=(1, 1, 1)) -> Image.Image:
    img = Image.open(path)
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P", "PA") or "transparency" in img.info:
        img = img.convert("RGBA")
        base = Image.new("RGBA", img.size, tuple(int(c * 255) for c in bg) + (255,))
        base.alpha_composite(img)
        img = base
    if img.mode == "CMYK":
        return img.convert("RGB")
    return img.convert("RGB")


def fit_cover(img: Image.Image, w_in: float, h_in: float, warnings: list, label: str) -> Image.Image:
    """Scale and centre-crop the image to fill w x h inches. Warn if under 300 DPI."""
    target = w_in / h_in
    iw, ih = img.size
    if iw / ih > target:
        nw = int(round(ih * target))
        x0 = (iw - nw) // 2
        img = img.crop((x0, 0, x0 + nw, ih))
        if (iw - nw) / iw > 0.02:
            warnings.append(f"{label}: cropped {100 * (iw - nw) / iw:.0f}% of the width to fit the panel shape.")
    else:
        nh = int(round(iw / target))
        y0 = (ih - nh) // 2
        img = img.crop((0, y0, iw, y0 + nh))
        if (ih - nh) / ih > 0.02:
            warnings.append(f"{label}: cropped {100 * (ih - nh) / ih:.0f}% of the height to fit the panel shape.")
    dpi = img.size[0] / w_in
    if dpi < 300:
        warnings.append(f"{label}: only {dpi:.0f} DPI at print size (KDP minimum is 300). "
                        f"Needs at least {int(w_in * 300 + 1)} x {int(h_in * 300 + 1)} px.")
    if dpi > MAX_PLACE_DPI:
        img = img.resize((int(w_in * DPI), int(h_in * DPI)), Image.LANCZOS)
    return img


def avg_edge_color(img: Image.Image, side: str = "left") -> Tuple[float, float, float]:
    w, h = img.size
    strip = img.crop((0, 0, max(1, w // 50), h)) if side == "left" else img.crop((w - max(1, w // 50), 0, w, h))
    r, g, b = strip.convert("RGB").resize((1, 1), Image.BOX).getpixel((0, 0))
    return r / 255, g / 255, b / 255


# ---------------------------------------------------------------- guides
def draw_guides(c, g: K.CoverGeometry, book: K.Book, mode: str = "template"):
    labels = True
    from reportlab.lib.colors import Color
    from reportlab.pdfbase.pdfmetrics import stringWidth
    c.saveState()
    # bleed / wrap zone tint
    c.setFillColor(Color(1, 0.3, 0.3, alpha=0.18))
    W, H, e = g.width * PT, g.height * PT, g.edge * PT
    for r in [(0, 0, W, e), (0, H - e, W, e), (0, e, e, H - 2 * e), (W - e, e, e, H - 2 * e)]:
        c.rect(*r, stroke=0, fill=1)
    # trim / board edge
    c.setStrokeColor(Color(0, 0.35, 1)); c.setLineWidth(0.8); c.setDash()
    c.rect(e, e, W - 2 * e, H - 2 * e, stroke=1, fill=0)
    # spine folds
    c.setStrokeColor(Color(0.85, 0, 0.85)); c.setLineWidth(0.8)
    for x in (g.spine_rect[0], g.spine_rect[2]):
        c.line(x * PT, 0, x * PT, H)
    # safe areas
    c.setStrokeColor(Color(0, 0.6, 0.1)); c.setDash(4, 3); c.setLineWidth(0.7)
    for r in (g.back_safe, g.front_safe):
        c.rect(r[0] * PT, r[1] * PT, (r[2] - r[0]) * PT, (r[3] - r[1]) * PT, stroke=1, fill=0)
    ok, _ = book.spine_text_allowed()
    st = g.spine_text_area
    if ok and st[2] > st[0]:
        c.setStrokeColor(Color(0.6, 0, 0.8))
        c.rect(st[0] * PT, st[1] * PT, (st[2] - st[0]) * PT, (st[3] - st[1]) * PT, stroke=1, fill=0)
    if g.hinge_back:
        c.setFillColor(Color(1, 0.6, 0, alpha=0.18))
        for r in (g.hinge_back, g.hinge_front):
            c.rect(r[0] * PT, r[1] * PT, (r[2] - r[0]) * PT, (r[3] - r[1]) * PT, stroke=0, fill=1)
    # barcode
    c.setDash()
    bc = g.barcode
    c.setFillColor(Color(1, 0.85, 0, alpha=0.55)); c.setStrokeColor(Color(0.6, 0.45, 0))
    c.rect(bc[0] * PT, bc[1] * PT, (bc[2] - bc[0]) * PT, (bc[3] - bc[1]) * PT, stroke=1, fill=1)
    if labels:
        fs = 9
        c.setFillColor(Color(0.2, 0.2, 0.2))
        c.setFont("Helvetica-Bold", fs)
        c.drawCentredString((bc[0] + bc[2]) / 2 * PT, (bc[1] + bc[3]) / 2 * PT - 3, "BARCODE AREA 2 x 1.2 in")
        c.setFont("Helvetica-Bold", 14)
        for name, r in [] if mode == "preview" else (("BACK COVER", g.back_trim), ("FRONT COVER", g.front_trim)):
            c.drawCentredString((r[0] + r[2]) / 2 * PT, (r[1] + r[3]) / 2 * PT, name)
        c.setFont("Helvetica", 8)
        info = (f"{book.binding} {book.trim} in, {book.print_pages} pp, {book.paper_spec['label']}. "
                f"Cover {g.width:.4f} x {g.height:.4f} in, spine {g.spine:.4f} in. "
                f"Red = {'wrap' if book.binding == 'hardcover' else 'bleed'}, blue = trim, green = safe, "
                f"magenta = spine folds, yellow = barcode.")
        # Caption sits on the back cover, left of the barcode box, so it never hides front artwork.
        x = g.back_safe[0] * PT + 3
        y = g.barcode[1] * PT - 15
        maxw = (g.barcode[0] - g.back_safe[0] - 0.2) * PT
        words, line, lines = info.split(), "", []
        for wd in words:
            t = (line + " " + wd).strip()
            if stringWidth(t, "Helvetica", 8) > maxw:
                lines.append(line); line = wd
            else:
                line = t
        lines.append(line)
        c.setFillColor(Color(1, 1, 1, alpha=0.8))
        c.rect(x - 3, y + 15, maxw + 6, len(lines) * 9.5 + 4, stroke=0, fill=1)
        c.setFillColor(Color(0.15, 0.15, 0.15))
        for i, ln in enumerate(reversed(lines)):
            c.drawString(x, y + i * 9.5 + 18, ln)
        if g.spine * PT > 14 and mode == "template":
            c.saveState()
            c.translate((g.spine_rect[0] + g.spine_rect[2]) / 2 * PT, H / 2)
            c.rotate(-90)
            c.setFont("Helvetica-Bold", min(10, g.spine * PT * 0.5))
            c.drawCentredString(0, -3, f"SPINE {g.spine:.4f} in")
            c.restoreState()
    c.restoreState()


# ---------------------------------------------------------------- build
def register_font(path: str, name: str) -> str:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    if name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(name, path))
    return name


def fit_font_size(text: str, font: str, max_w_pt: float, start: float, min_size: float = 7) -> float:
    from reportlab.pdfbase.pdfmetrics import stringWidth
    size = start
    while size > min_size and stringWidth(text, font, size) > max_w_pt:
        size -= 0.5
    return size


def place_image(c, img: Image.Image, rect_in, ink: Ink):
    from reportlab.lib.utils import ImageReader
    img = ink.image(img)
    x0, y0, x1, y1 = rect_in
    c.drawImage(ImageReader(img), x0 * PT, y0 * PT, (x1 - x0) * PT, (y1 - y0) * PT)


def build_cover(book: K.Book, out: str, front: Optional[str] = None, back: Optional[str] = None,
                back_color: str = "#ffffff", spine_color: str = "auto", title: str = "", author: str = "",
                spine_text: Optional[str] = None, blurb: str = "", blurb_size: float = 11,
                front_text: bool = False, text_color: str = "auto", font: Optional[str] = None,
                body_font: Optional[str] = None, cmyk: bool = True, preview: Optional[str] = None,
                preview_png: Optional[str] = None, override_size=None, guides: bool = False) -> dict:
    """Write the print PDF (and optional preview). Returns a report dict."""
    from reportlab.pdfgen import canvas
    from reportlab.platypus import Paragraph, Frame
    from reportlab.lib.styles import ParagraphStyle

    g = K.cover_geometry(book, override_size)
    warnings = list(book.notes)
    if g.overridden:
        warnings.append(f"Using the cover size you gave ({g.width:.4f} x {g.height:.4f} in); spine taken as {g.spine:.4f} in.")
    ink = Ink(cmyk)
    head_font = register_font(find_font(font, FONT_CANDIDATES), "KDPHead")
    body = register_font(find_font(body_font or font, BODY_FONT_CANDIDATES), "KDPBody")
    e = g.edge
    W, H = g.width, g.height

    front_img = load_flat(front) if front else None
    back_rgb = parse_hex(back_color)
    if spine_color == "auto":
        spine_rgb = avg_edge_color(front_img) if front_img else back_rgb
    else:
        spine_rgb = parse_hex(spine_color)

    def draw(c, with_guides: bool):
        # Back panel: from the left image edge to the spine fold, full height.
        back_rect = (0, 0, g.spine_rect[0], H)
        c.setFillColor(ink.color(back_rgb))
        c.rect(0, 0, back_rect[2] * PT, H * PT, stroke=0, fill=1)
        if back:
            bimg = fit_cover(load_flat(back), back_rect[2], H, warnings if not with_guides else [], "Back image")
            place_image(c, bimg, back_rect, ink)
        # Spine
        c.setFillColor(ink.color(spine_rgb))
        c.rect(g.spine_rect[0] * PT, 0, g.spine * PT, H * PT, stroke=0, fill=1)
        # Front panel: from the spine fold to the right image edge.
        front_rect = (g.spine_rect[2], 0, W, H)
        if front_img is not None:
            fimg = fit_cover(front_img, W - g.spine_rect[2], H, warnings if not with_guides else [], "Front image")
            place_image(c, fimg, front_rect, ink)
        # Spine text
        st_text = spine_text if spine_text is not None else "    ".join(t for t in (title, author) if t)
        if st_text:
            ok, why = book.spine_text_allowed()
            if not ok:
                if not with_guides:
                    warnings.append(f"Spine text left off: {why}")
            else:
                if not with_guides and book.print_pages == 79:
                    warnings.append(why)
                sx0, sy0, sx1, sy1 = g.spine_text_area
                avail_w = (sx1 - sx0) * PT
                size = min(avail_w * 0.72, 24)
                size = fit_font_size(st_text, head_font, (sy1 - sy0) * PT, size, 1)
                if size < 7:
                    if not with_guides:
                        warnings.append(f"Spine text left off: it would be {size:.1f} pt, under KDP's 7 pt minimum.")
                else:
                    col = text_rgb_for(spine_rgb)
                    c.saveState()
                    c.setFillColor(ink.color(col))
                    c.translate((sx0 + sx1) / 2 * PT, (sy0 + sy1) / 2 * PT)
                    c.rotate(-90)  # reads top to bottom, US convention
                    c.setFont(head_font, size)
                    c.drawCentredString(0, -size * 0.35, st_text)
                    c.restoreState()
        # Back blurb, kept in the safe area and above the barcode box
        if blurb:
            bs = g.back_safe
            frame_bottom = g.barcode[3] + 0.25
            col = parse_hex(text_color) if text_color != "auto" else text_rgb_for(back_rgb)
            style = ParagraphStyle("blurb", fontName=body, fontSize=blurb_size, leading=blurb_size * 1.35,
                                   textColor=ink.color(col), spaceAfter=blurb_size * 0.6)
            paras = [Paragraph(p.strip().replace("\n", " ").replace("&", "&amp;").replace("<", "&lt;"), style)
                     for p in blurb.split("\n\n") if p.strip()]
            pad = 0.15
            fr = Frame(bs[0] * PT, frame_bottom * PT, (bs[2] - bs[0]) * PT, (bs[3] - frame_bottom) * PT,
                       leftPadding=pad * PT, rightPadding=pad * PT, topPadding=pad * PT, bottomPadding=0, showBoundary=0)
            fr.addFromList(paras, c)  # leaves anything that didn't fit in paras
            if paras and not with_guides:
                warnings.append("Back text didn't fit above the barcode area; shorten it or lower --blurb-size.")
        # Optional front title / author
        if front_text and (title or author):
            fs = g.front_safe
            col = parse_hex(text_color) if text_color != "auto" else text_rgb_for(
                avg_edge_color(front_img, "right") if front_img else back_rgb)
            c.setFillColor(ink.color(col))
            cx = (fs[0] + fs[2]) / 2 * PT
            maxw = (fs[2] - fs[0] - 0.3) * PT
            if title:
                size = fit_font_size(title, head_font, maxw, 54, 7)
                c.setFont(head_font, size)
                c.drawCentredString(cx, (fs[3] - 0.4) * PT - size, title)
            if author:
                size = fit_font_size(author, head_font, maxw, 24, 7)
                c.setFont(head_font, size)
                c.drawCentredString(cx, (fs[1] + 0.4) * PT, author)
        if with_guides:
            draw_guides(c, g, book, mode="preview")

    c = canvas.Canvas(out, pagesize=(W * PT, H * PT), pageCompression=1)
    c.setTitle(title or "Cover")
    c.setAuthor(author or "")
    c.setCreator("kdp-print-kit")
    c.setProducer("kdp-print-kit")
    draw(c, with_guides=guides)
    c.showPage()
    c.save()
    if preview:
        pc = canvas.Canvas(preview, pagesize=(W * PT, H * PT), pageCompression=1)
        pc.setCreator("kdp-print-kit")
        pc.setProducer("kdp-print-kit")
        draw(pc, with_guides=True)
        pc.showPage()
        pc.save()
        if preview_png:
            render_png(preview, preview_png, dpi=100)
    size_mb = os.path.getsize(out) / 1e6
    lim = K.specs()["cover"]["file_size_mb"]
    if size_mb > lim["hard_max"]:
        warnings.append(f"File is {size_mb:.0f} MB; KDP won't convert files over {lim['hard_max']} MB.")
    elif size_mb > lim["recommended_max"]:
        warnings.append(f"File is {size_mb:.0f} MB; KDP recommends {lim['recommended_max']} MB or less.")
    if cmyk:
        warnings.append("Colours converted to CMYK with a simple formula (no ICC profile); bright RGB colours, "
                        "especially blues and greens, may print duller. Check the preview.")
    return {"out": out, "preview": preview, "preview_png": preview_png, "geometry": g.to_dict(),
            "warnings": dedupe(warnings)}


def dedupe(items):
    seen, out = set(), []
    for i in items:
        if i not in seen:
            seen.add(i); out.append(i)
    return out


def text_rgb_for(bg_rgb) -> Tuple[float, float, float]:
    return (0, 0, 0) if luminance(bg_rgb) > 0.55 else (1, 1, 1)


def render_png(pdf_path: str, png_path: str, dpi: int = 100):
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument(pdf_path)
    page = pdf[0]
    bmp = page.render(scale=dpi / 72.0)
    bmp.to_pil().convert("RGB").save(png_path, dpi=(dpi, dpi))
    pdf.close()


# ---------------------------------------------------------------- template
def build_template(book: K.Book, out_base: str, override_size=None) -> dict:
    from reportlab.pdfgen import canvas
    g = K.cover_geometry(book, override_size)
    pdf_path = out_base + ".pdf"
    c = canvas.Canvas(pdf_path, pagesize=(g.width * PT, g.height * PT))
    c.setCreator("kdp-print-kit")
    c.setProducer("kdp-print-kit")
    draw_guides(c, g, book)
    c.showPage()
    c.save()
    png_path = out_base + ".png"
    render_png(pdf_path, png_path, dpi=DPI)
    return {"pdf": pdf_path, "png": png_path, "geometry": g.to_dict(), "notes": book.notes}


# ---------------------------------------------------------------- ebook
def build_ebook(front: str, out: str, width: int = 1600, border: str = "auto") -> dict:
    spec = K.ebook_spec()
    height = int(round(width * spec["ratio_h_over_w"]))
    img = load_flat(front)
    warnings = []
    iw, ih = img.size
    if iw < spec["min_px"]["w"] or ih < spec["min_px"]["h"]:
        warnings.append(f"Source is {iw} x {ih} px; KDP's minimum is {spec['min_px']['w']} x {spec['min_px']['h']}.")
    if iw < width:
        warnings.append(f"Source is narrower than {width} px, so the ebook cover is upscaled and may look soft.")
    img = ImageOps.fit(img, (width, height), Image.LANCZOS, centering=(0.5, 0.5))
    if border == "auto":
        edge = ImageOps.grayscale(img)
        w, h = edge.size
        strips = [edge.crop((0, 0, w, 8)), edge.crop((0, h - 8, w, h)), edge.crop((0, 0, 8, h)), edge.crop((w - 8, 0, w, h))]
        mean = sum(s.resize((1, 1), Image.BOX).getpixel((0, 0)) for s in strips) / 4
        border = "yes" if mean > 230 else "no"
    if border == "yes":
        d = ImageDraw.Draw(img)
        for i in range(3):
            d.rectangle((i, i, width - 1 - i, height - 1 - i), outline=(128, 128, 128))
        warnings.append("Light edges: added a 3 px medium-gray border, as KDP suggests for light covers.")
    img.save(out, "JPEG", quality=92, dpi=(300, 300), optimize=True)
    mb = os.path.getsize(out) / 1e6
    if mb >= spec["max_mb"]:
        warnings.append(f"Ebook cover is {mb:.1f} MB; KDP needs under {spec['max_mb']} MB.")
    return {"out": out, "px": [width, height], "mb": round(mb, 2), "warnings": warnings}


# ---------------------------------------------------------------- CLI
def add_book_args(p):
    p.add_argument("--trim", required=True, help="Trim size, e.g. 6x9, 8.5x11")
    p.add_argument("--pages", type=int, required=True, help="Interior page count")
    p.add_argument("--paper", default="white",
                   help="white | cream | groundwood | standard | premium (ink + paper)")
    p.add_argument("--binding", default="paperback", choices=["paperback", "hardcover"])
    p.add_argument("--marketplace", default="us", choices=["us", "jp"])
    p.add_argument("--custom-trim", action="store_true", help="Allow a non-standard paperback trim")
    p.add_argument("--cover-size", nargs=2, type=float, metavar=("W", "H"),
                   help="Exact full cover size in inches from KDP's cover calculator (overrides the math)")


def make_book(a) -> K.Book:
    try:
        return K.Book.make(a.trim, a.pages, a.paper, a.binding, a.marketplace, a.custom_trim)
    except K.SpecError as e:
        raise SystemExit(f"Error: {e}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("dims", help="Print cover dimensions and guide rectangles")
    add_book_args(p)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("template", help="Blank template with guides (PNG at 300 DPI + PDF)")
    add_book_args(p)
    p.add_argument("--out", required=True, help="Output path without extension")

    p = sub.add_parser("build", help="Build the wraparound cover PDF")
    add_book_args(p)
    p.add_argument("--front", help="Front cover image (fills front panel incl. bleed)")
    p.add_argument("--back", help="Back cover image (fills back panel incl. bleed)")
    p.add_argument("--back-color", default="#ffffff")
    p.add_argument("--spine-color", default="auto", help="Hex colour, or auto = front image's left edge")
    p.add_argument("--title", default="")
    p.add_argument("--author", default="")
    p.add_argument("--spine-text", help="Text for the spine (default: title and author)")
    p.add_argument("--blurb", help="Back cover text, or @file.txt to read it from a file")
    p.add_argument("--blurb-size", type=float, default=11)
    p.add_argument("--front-text", action="store_true", help="Also print title/author on the front")
    p.add_argument("--text-color", default="auto")
    p.add_argument("--font", help="TTF/OTF for title and spine")
    p.add_argument("--body-font", help="TTF/OTF for back text")
    p.add_argument("--rgb", action="store_true", help="Keep RGB instead of converting to CMYK")
    p.add_argument("--out", required=True, help="Print-ready PDF (no guides)")
    p.add_argument("--preview", action="store_true", help="Also write <out>-preview.pdf/.png with guides")

    p = sub.add_parser("ebook", help="Kindle ebook cover JPEG")
    p.add_argument("--front", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--width", type=int, default=1600)
    p.add_argument("--border", default="auto", choices=["auto", "yes", "no"])

    a = ap.parse_args(argv)

    if a.cmd == "ebook":
        r = build_ebook(a.front, a.out, a.width, a.border)
        print(json.dumps(r, indent=2))
        return 0

    book = make_book(a)
    override = tuple(a.cover_size) if a.cover_size else None

    if a.cmd == "dims":
        g = K.cover_geometry(book, override)
        ok, why = book.spine_text_allowed()
        if a.json:
            print(json.dumps({"book": {"trim": book.trim, "pages": book.print_pages, "paper": book.paper,
                                       "binding": book.binding}, "geometry": g.to_dict(),
                              "spine_text_allowed": ok, "spine_text_note": why, "notes": book.notes}, indent=2))
        else:
            print(f"{book.binding.title()} {book.trim} in, {book.print_pages} pages, {book.paper_spec['label']}")
            print(f"  Full cover : {g.width:.4f} x {g.height:.4f} in  ({g.width * 300:.0f} x {g.height * 300:.0f} px at 300 DPI)")
            print(f"  Spine      : {K.fmt_in(g.spine)}")
            print(f"  {'Wrap' if book.binding == 'hardcover' else 'Bleed':<11}: {g.edge} in each outside edge")
            print(f"  Spine text : {why}")
            bc = g.barcode
            print(f"  Barcode box: x {bc[0]:.3f}-{bc[2]:.3f}, y {bc[1]:.3f}-{bc[3]:.3f} in from bottom-left")
            for n in book.notes:
                print(f"  Note: {n}")
            if book.binding == "hardcover":
                print("  Note: hardcover math is from third-party guides (KDP publishes no formula). "
                      "Check against KDP's cover calculator and pass --cover-size if it differs.")
        return 0

    if a.cmd == "template":
        r = build_template(book, a.out, override)
        print(json.dumps({k: v for k, v in r.items() if k != "geometry"}, indent=2))
        return 0

    if a.cmd == "build":
        blurb = a.blurb or ""
        if blurb.startswith("@"):
            with open(blurb[1:], encoding="utf-8") as f:
                blurb = f.read()
        base, _ = os.path.splitext(a.out)
        r = build_cover(book, a.out, front=a.front, back=a.back, back_color=a.back_color,
                        spine_color=a.spine_color, title=a.title, author=a.author, spine_text=a.spine_text,
                        blurb=blurb, blurb_size=a.blurb_size, front_text=a.front_text, text_color=a.text_color,
                        font=a.font, body_font=a.body_font, cmyk=not a.rgb,
                        preview=base + "-preview.pdf" if a.preview else None,
                        preview_png=base + "-preview.png" if a.preview else None, override_size=override)
        g = r["geometry"]
        print(f"Wrote {r['out']}  ({g['width']:.4f} x {g['height']:.4f} in, spine {g['spine']:.4f} in)")
        if r["preview"]:
            print(f"Preview with guides: {r['preview']} and {r['preview_png']}")
        for w in r["warnings"]:
            print(f"  ! {w}")
        print("Next: python preflight.py cover", r["out"], f"--trim {book.trim} --pages {book.print_pages} "
              f"--paper {book.paper} --binding {book.binding}")
        return 0


if __name__ == "__main__":
    sys.exit(main())
