"""Shared KDP spec loading and cover/interior geometry.

All lengths are inches. PDF points = inches * 72. The origin for every
rectangle is the bottom-left corner of the full cover (bleed included),
matching PDF coordinates.
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
SPECS_PATH = os.environ.get("KDP_SPECS", os.path.join(HERE, "..", "specs.json"))
PT = 72.0

PAPER_ALIASES = {
    "white": "bw_white", "bw": "bw_white", "bw_white": "bw_white", "black_white": "bw_white",
    "cream": "bw_cream", "bw_cream": "bw_cream",
    "groundwood": "bw_groundwood", "bw_groundwood": "bw_groundwood",
    "standard": "standard_color", "standard_color": "standard_color", "std_color": "standard_color",
    "premium": "premium_color", "premium_color": "premium_color", "color": "premium_color",
}


class SpecError(ValueError):
    """Raised when a requested book can't be made on KDP as described."""


_SPECS: Optional[dict] = None


def specs() -> dict:
    global _SPECS
    if _SPECS is None:
        with open(SPECS_PATH, encoding="utf-8") as f:
            _SPECS = json.load(f)
    return _SPECS


def source_url(key: str) -> str:
    return specs()["meta"]["sources"].get(key, key)


def norm_paper(paper: str) -> str:
    key = PAPER_ALIASES.get(paper.strip().lower().replace("-", "_").replace(" ", "_"))
    if not key:
        raise SpecError(f"Unknown paper/ink '{paper}'. Use one of: {', '.join(sorted(specs()['papers'].keys()) )}"
                        " (or white, cream, groundwood, standard, premium).")
    return key


def parse_trim(trim: str) -> Tuple[float, float]:
    t = trim.lower().replace("in", "").replace('"', "").replace(" ", "").replace("×", "x")
    try:
        w, h = t.split("x")
        return float(w), float(h)
    except ValueError:
        raise SpecError(f"Trim '{trim}' should look like 6x9 or 8.5x11 (width x height, inches).")


def trim_key(w: float, h: float) -> str:
    def f(v):
        s = f"{v:.2f}".rstrip("0").rstrip(".")
        return s
    return f"{f(w)}x{f(h)}"


def is_large_trim(w: float, h: float) -> bool:
    r = specs()["paperback"]["large_trim_rule"]
    return w > r["width_over"] or h > r["height_over"]


def even_pages(pages: int) -> int:
    return pages + (pages % 2)


@dataclass
class Book:
    trim_w: float
    trim_h: float
    pages: int
    paper: str
    binding: str = "paperback"   # paperback | hardcover
    marketplace: str = "us"      # us | jp
    notes: List[str] = field(default_factory=list)

    @classmethod
    def make(cls, trim: str, pages: int, paper: str, binding: str = "paperback",
             marketplace: str = "us", allow_custom: bool = False) -> "Book":
        w, h = parse_trim(trim)
        b = cls(w, h, int(pages), norm_paper(paper), binding.lower(), marketplace.lower())
        b.validate(allow_custom=allow_custom)
        return b

    @property
    def trim(self) -> str:
        return trim_key(self.trim_w, self.trim_h)

    @property
    def paper_spec(self) -> dict:
        return specs()["papers"][self.paper]

    @property
    def ink(self) -> str:
        return self.paper_spec["ink"]

    @property
    def print_pages(self) -> int:
        return even_pages(self.pages)

    def validate(self, allow_custom: bool = False) -> None:
        s = specs()
        p = self.paper_spec
        if self.pages < 1:
            raise SpecError("Page count must be positive.")
        if self.pages % 2:
            self.notes.append(f"KDP rounds {self.pages} pages up to {self.print_pages}; spine math uses {self.print_pages}.")
        if self.binding == "hardcover":
            hc = s["hardcover"]
            if not p["hardcover"]:
                raise SpecError(f"{p['label']} isn't offered for hardcover. Hardcover papers: {', '.join(hc['pages']['papers'])}.")
            if self.trim not in hc["trims"]:
                raise SpecError(f"Hardcover trim {self.trim} isn't offered. Hardcover trims: "
                                + ", ".join(k for k in hc["trims"] if "x" in k))
            if not hc["pages"]["min"] <= self.print_pages <= hc["pages"]["max"]:
                raise SpecError(f"Hardcover needs {hc['pages']['min']} to {hc['pages']['max']} pages; got {self.print_pages}.")
            return
        if self.binding != "paperback":
            raise SpecError("Binding must be paperback or hardcover.")
        if not p["paperback"]:
            raise SpecError(f"{p['label']} isn't offered for paperback.")
        if self.marketplace == "jp":
            trims = s["paperback"]["trims_jp"]
            if self.paper == "standard_color":
                raise SpecError("Standard color isn't offered on kdp.amazon.co.jp.")
            if self.trim not in trims and not allow_custom:
                raise SpecError(f"Trim {self.trim} isn't a kdp.amazon.co.jp paperback trim.")
            max_pages = 780 if self.trim.startswith("8.27") else 828
            if self.paper == "bw_cream":
                max_pages = 730 if self.trim.startswith("8.27") else 776
            if self.paper == "bw_groundwood":
                max_pages = 764 if self.trim.startswith("8.27") else 812
        else:
            trims = s["paperback"]["trims_us"]
            if self.trim in trims:
                max_pages = trims[self.trim]["max_pages"].get(self.paper)
                if max_pages is None:
                    raise SpecError(f"{p['label']} isn't offered at {self.trim}.")
            else:
                c = s["paperback"]["custom_trim"]
                if not allow_custom:
                    raise SpecError(f"{self.trim} isn't a standard KDP trim. Standard trims: "
                                    + ", ".join(k for k in trims if "x" in k)
                                    + ". Pass --custom-trim to use a custom size.")
                if not (c["width_min"] <= self.trim_w <= c["width_max"] and c["height_min"] <= self.trim_h <= c["height_max"]):
                    raise SpecError(f"Custom trims must be {c['width_min']}-{c['width_max']} in wide and "
                                    f"{c['height_min']}-{c['height_max']} in tall.")
                big = self.trim_w > 8.25
                max_pages = {"bw_white": 590 if big else 828, "bw_cream": 550 if big else 776,
                             "bw_groundwood": 578 if big else 812, "standard_color": 600,
                             "premium_color": 590 if big else 828}[self.paper]
                self.notes.append("Custom trim: the page limit used here is an estimate from the nearest standard size.")
        if self.print_pages < p["min_pages"]:
            raise SpecError(f"{p['label']} needs at least {p['min_pages']} pages; got {self.print_pages}.")
        if self.print_pages > max_pages:
            raise SpecError(f"{p['label']} at {self.trim} allows at most {max_pages} pages; got {self.print_pages}.")

    # ---------------- spine -----------------
    def spine_width(self) -> float:
        base = self.print_pages * self.paper_spec["spine_in_per_page"]
        if self.binding == "hardcover":
            return base + specs()["hardcover"]["spine_board_add"]["value"]
        return base

    def spine_text_allowed(self) -> Tuple[bool, str]:
        st = specs()["cover"]["spine_text"]
        if self.binding == "hardcover":
            return True, "Hardcover: spine text allowed (min 75 pages)."
        if self.print_pages < st["min_pages"]:
            return False, f"Spine text needs at least {st['min_pages']} pages; this book has {self.print_pages}."
        if self.print_pages == st["min_pages"]:
            return True, ("Exactly 79 pages: KDP's cover page allows spine text, but its trim page says 'more than 79'. "
                          "Safer to leave the spine blank or add a page.")
        return True, "Spine text allowed."


Rect = Tuple[float, float, float, float]  # x0, y0, x1, y1 (inches)


@dataclass
class CoverGeometry:
    binding: str
    width: float
    height: float
    spine: float
    edge: float          # bleed (paperback) or wrap (hardcover)
    back_trim: Rect
    spine_rect: Rect
    front_trim: Rect
    back_safe: Rect
    front_safe: Rect
    spine_text_area: Rect
    barcode: Rect
    hinge_back: Optional[Rect] = None
    hinge_front: Optional[Rect] = None
    overridden: bool = False

    @property
    def panels(self) -> Dict[str, Rect]:
        return {"back": self.back_trim, "spine": self.spine_rect, "front": self.front_trim}

    def to_dict(self) -> dict:
        d = asdict(self)
        d["width_pt"] = round(self.width * PT, 3)
        d["height_pt"] = round(self.height * PT, 3)
        return d


def cover_geometry(book: Book, override_size: Optional[Tuple[float, float]] = None) -> CoverGeometry:
    s = specs()
    tw, th = book.trim_w, book.trim_h
    if book.binding == "hardcover":
        hc = s["hardcover"]
        wrap = hc["wrap"]["value"]
        pw, ph = tw + hc["panel_add_width"]["value"], th + hc["panel_add_height"]["value"]
        spine = book.spine_width()
        W, H = 2 * wrap + 2 * pw + spine, 2 * wrap + ph
        overridden = False
        if override_size:
            # Trust KDP's calculator: keep wrap and panels, put the difference in the spine.
            W2, H2 = override_size
            spine = W2 - 2 * wrap - 2 * pw
            ph = H2 - 2 * wrap
            W, H, overridden = W2, H2, True
        back = (wrap, wrap, wrap + pw, wrap + ph)
        sp = (back[2], wrap, back[2] + spine, wrap + ph)
        front = (sp[2], wrap, sp[2] + pw, wrap + ph)
        hinge = hc["hinge"]["value"]
        edge_safe = max(hc["content_from_edge"]["value"], wrap + 0.125)
        back_safe = (edge_safe, edge_safe, back[2] - hinge, H - edge_safe)
        front_safe = (front[0] + hinge, edge_safe, W - edge_safe, H - edge_safe)
        bc = hc["barcode"]
        bx1 = back[2] - hinge - bc["min_from_hinge"]
        by0 = bc["min_from_bottom"]
        barcode = (bx1 - bc["w"], by0, bx1, by0 + bc["h"])
        clr = s["cover"]["spine_text"]["clearance"]
        spine_text = (sp[0] + clr, wrap + 0.125, sp[2] - clr, H - wrap - 0.125)
        return CoverGeometry("hardcover", W, H, spine, wrap, back, sp, front, back_safe, front_safe,
                             spine_text, barcode,
                             (back[2] - hinge, wrap, back[2], wrap + ph), (front[0], wrap, front[0] + hinge, wrap + ph),
                             overridden)

    b = s["paperback"]["bleed"]["value"]
    spine = book.spine_width()
    W, H = 2 * b + 2 * tw + spine, 2 * b + th
    overridden = False
    if override_size:
        W, H = override_size
        spine = W - 2 * b - 2 * tw
        overridden = True
    back = (b, b, b + tw, b + th)
    sp = (back[2], b, back[2] + spine, b + th)
    front = (sp[2], b, sp[2] + tw, b + th)
    m = s["cover"]["text_inside_trim"]["value"]
    back_safe = (back[0] + m, back[1] + m, back[2] - m, back[3] - m)
    front_safe = (front[0] + m, front[1] + m, front[2] - m, front[3] - m)
    bc = s["cover"]["barcode"]
    bx1 = back[2] - bc["offset_from_spine_fold"]
    by0 = back[1] + bc["offset_from_bottom_trim"]
    barcode = (bx1 - bc["w"], by0, bx1, by0 + bc["h"])
    clr = s["cover"]["spine_text"]["clearance"]
    spine_text = (sp[0] + clr, b + m, sp[2] - clr, H - b - m)
    return CoverGeometry("paperback", W, H, spine, b, back, sp, front, back_safe, front_safe,
                         spine_text, barcode, overridden=overridden)


# ---------------- interior -----------------
def gutter_margin(pages: int) -> float:
    for lo, hi, m in specs()["interior"]["gutter_by_pages"]["rows"]:
        if lo <= pages <= hi:
            return m
    rows = specs()["interior"]["gutter_by_pages"]["rows"]
    return rows[0][2] if pages < rows[0][0] else rows[-1][2]


def interior_page_size(book: Book, bleed: bool) -> Tuple[float, float]:
    ib = specs()["interior"]["bleed"]
    if bleed:
        return book.trim_w + ib["add_width"], book.trim_h + ib["add_height"]
    return book.trim_w, book.trim_h


def interior_live_area(book: Book, page_index: int, bleed: bool, pages: Optional[int] = None) -> Tuple[Rect, Rect]:
    """Return (trim_rect, live_rect) in page coordinates (inches) for a 0-based page index.

    Page 1 (index 0) is a right-hand (recto) page: gutter on its left edge.
    With bleed, the extra 0.125 in sits on the outside edge (right on recto,
    left on verso) and 0.125 in on top and bottom.
    """
    pages = pages or book.print_pages
    g = gutter_margin(pages)
    om = specs()["interior"]["outside_margin"]["bleed" if bleed else "no_bleed"]
    recto = page_index % 2 == 0
    tw, th = book.trim_w, book.trim_h
    if bleed:
        bx = 0.0 if recto else specs()["interior"]["bleed"]["add_width"]
        by = specs()["interior"]["bleed"]["add_height"] / 2
    else:
        bx = by = 0.0
    trim = (bx, by, bx + tw, by + th)
    if recto:
        live = (trim[0] + g, trim[1] + om, trim[2] - om, trim[3] - om)
    else:
        live = (trim[0] + om, trim[1] + om, trim[2] - g, trim[3] - om)
    return trim, live


def ebook_spec() -> dict:
    return specs()["ebook_cover"]


def fmt_in(v: float) -> str:
    return f"{v:.4f} in ({v * 25.4:.2f} mm)"
