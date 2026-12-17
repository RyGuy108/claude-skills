import os

import pytest
from pypdf import PdfReader
from PIL import Image
from reportlab.pdfgen import canvas

import cover
import kdpspecs as K
import preflight as P

PT = 72.0


def status(rep, name):
    hits = [c for c in rep.checks if c.name == name]
    assert hits, f"no check named {name!r}: {[c.name for c in rep.checks]}"
    return hits[0].status


# ---------------------------------------------------------------- builder
@pytest.mark.parametrize("trim,pages,paper,binding", [
    ("8.5x8.5", 32, "premium", "paperback"),
    ("8.5x11", 120, "white", "paperback"),
    ("6x9", 300, "cream", "paperback"),
    ("6x9", 200, "white", "hardcover"),
])
def test_generated_cover_has_exact_page_size(tmp_path, art, trim, pages, paper, binding):
    book = K.Book.make(trim, pages, paper, binding)
    g = K.cover_geometry(book)
    out = tmp_path / "c.pdf"
    front = art(int((g.width - g.spine_rect[2]) * 300) + 2, int(g.height * 300) + 2)
    cover.build_cover(book, str(out), front=front, back_color="#223344", title="Test Title", author="A. Writer",
                      blurb="A short back cover text.", preview=str(tmp_path / "p.pdf"),
                      preview_png=str(tmp_path / "p.png"))
    r = PdfReader(str(out))
    assert len(r.pages) == 1
    mb = r.pages[0].mediabox
    assert float(mb.width) == pytest.approx(g.width * PT, abs=0.01)
    assert float(mb.height) == pytest.approx(g.height * PT, abs=0.01)
    assert (tmp_path / "p.png").exists()


def test_generated_cover_passes_preflight(tmp_path, art):
    book = K.Book.make("8.5x11", 120, "white")
    g = K.cover_geometry(book)
    out = tmp_path / "c.pdf"
    front = art(int((g.width - g.spine_rect[2]) * 300) + 2, int(g.height * 300) + 2)
    back = art(int(g.spine_rect[0] * 300) + 2, int(g.height * 300) + 2, name="back.png", color=(20, 40, 60))
    r = cover.build_cover(book, str(out), front=front, back=back, title="Big Word Search", author="R. S.",
                          blurb="Two hundred puzzles.\n\nAnswer key at the back.", front_text=True)
    assert not [w for w in r["warnings"] if "DPI" in w]
    rep = P.preflight_cover(str(out), book)
    assert rep.result == "PASS", rep.text()
    assert status(rep, "Spine text") == "PASS"
    assert status(rep, "Colour space") == "PASS"   # CMYK only


def test_spine_text_left_off_under_79_pages(tmp_path, art):
    book = K.Book.make("8.5x8.5", 32, "premium")
    r = cover.build_cover(book, str(tmp_path / "c.pdf"), title="Tiny", author="Me")
    assert any("Spine text left off" in w for w in r["warnings"])
    rep = P.preflight_cover(str(tmp_path / "c.pdf"), book)
    assert status(rep, "Spine text") == "INFO"
    assert rep.result in ("PASS", "WARN")


def test_rgb_mode_is_flagged_but_not_failed(tmp_path, art):
    book = K.Book.make("6x9", 200, "cream")
    g = K.cover_geometry(book)
    front = art(int((g.width - g.spine_rect[2]) * 300) + 2, int(g.height * 300) + 2)
    cover.build_cover(book, str(tmp_path / "c.pdf"), front=front, cmyk=False)
    rep = P.preflight_cover(str(tmp_path / "c.pdf"), book)
    assert status(rep, "Colour space") == "WARN"
    assert rep.result == "WARN"


def test_low_res_front_image_warns_in_builder_and_fails_preflight(tmp_path, art):
    book = K.Book.make("6x9", 100, "white")
    r = cover.build_cover(book, str(tmp_path / "c.pdf"), front=art(400, 600))
    assert any("DPI" in w for w in r["warnings"])
    rep = P.preflight_cover(str(tmp_path / "c.pdf"), book)
    assert status(rep, "Image resolution") == "FAIL"


def test_template_png_is_300_dpi_full_size(tmp_path):
    book = K.Book.make("6x9", 200, "cream")
    r = cover.build_template(book, str(tmp_path / "tpl"))
    im = Image.open(r["png"])
    assert abs(im.size[0] - 12.75 * 300) <= 2 and abs(im.size[1] - 9.25 * 300) <= 2


def test_ebook_cover_size(tmp_path, art):
    r = cover.build_ebook(art(2000, 3000), str(tmp_path / "e.jpg"))
    im = Image.open(r["out"])
    assert im.size == (1600, 2560) and im.mode == "RGB"


def test_ebook_light_cover_gets_border(tmp_path, art):
    r = cover.build_ebook(art(1600, 2560, color=(255, 255, 255)), str(tmp_path / "e.jpg"))
    assert any("border" in w for w in r["warnings"])


# ---------------------------------------------------------------- planted cover errors
def blank_cover(path, g, ttf=None):
    c = canvas.Canvas(str(path), pagesize=(g.width * PT, g.height * PT))
    c.setFillColorCMYK(0.6, 0.2, 0, 0.2)
    c.rect(0, 0, g.width * PT, g.height * PT, stroke=0, fill=1)
    c.setFillColorCMYK(0, 0, 0, 1)
    return c


def test_wrong_page_count_fails_size_and_reports_implied_pages(tmp_path):
    built = K.Book.make("8.5x11", 120, "white")
    cover.build_cover(built, str(tmp_path / "c.pdf"))
    claimed = K.Book.make("8.5x11", 200, "white")
    rep = P.preflight_cover(str(tmp_path / "c.pdf"), claimed)
    assert status(rep, "Page size") == "FAIL"
    detail = [c for c in rep.checks if c.name == "Page size"][0]
    assert any("~120 pages" in i for i in detail.items)


def test_unembedded_font_fails(tmp_path):
    book = K.Book.make("6x9", 100, "white")
    g = K.cover_geometry(book)
    c = blank_cover(tmp_path / "c.pdf", g)
    c.setFont("Helvetica", 24)          # base-14 font: never embedded
    c.drawString((g.front_safe[0] + 0.5) * PT, 5 * PT, "Title")
    c.save()
    rep = P.preflight_cover(str(tmp_path / "c.pdf"), book)
    assert status(rep, "Fonts embedded") == "FAIL"


def test_text_too_close_to_trim_fails(tmp_path, ttf):
    book = K.Book.make("6x9", 100, "white")
    g = K.cover_geometry(book)
    c = blank_cover(tmp_path / "c.pdf", g)
    c.setFont(ttf, 20)
    c.drawString((g.front_trim[2] - 0.6) * PT, 5 * PT, "EDGE TEXT")   # runs past the trim
    c.save()
    rep = P.preflight_cover(str(tmp_path / "c.pdf"), book)
    assert status(rep, "Text inside safe area") == "FAIL"


def test_text_in_barcode_area_fails(tmp_path, ttf):
    book = K.Book.make("6x9", 100, "white")
    g = K.cover_geometry(book)
    c = blank_cover(tmp_path / "c.pdf", g)
    c.setFont(ttf, 12)
    bc = g.barcode
    c.drawString((bc[0] + 0.2) * PT, (bc[1] + 0.5) * PT, "www.example.com")
    c.save()
    rep = P.preflight_cover(str(tmp_path / "c.pdf"), book)
    assert status(rep, "Barcode area clear") == "FAIL"


def test_small_logo_in_barcode_area_warns(tmp_path, art):
    book = K.Book.make("6x9", 100, "white")
    g = K.cover_geometry(book)
    c = blank_cover(tmp_path / "c.pdf", g)
    bc = g.barcode
    c.drawImage(art(300, 300, "logo.png"), (bc[0] + 0.5) * PT, (bc[1] + 0.2) * PT, 0.8 * PT, 0.8 * PT)
    c.save()
    rep = P.preflight_cover(str(tmp_path / "c.pdf"), book)
    assert status(rep, "Barcode area clear") == "WARN"


def test_spine_text_on_thin_book_fails(tmp_path, ttf):
    book = K.Book.make("6x9", 60, "cream")      # 0.15 in spine, under 79 pages
    g = K.cover_geometry(book)
    c = blank_cover(tmp_path / "c.pdf", g)
    c.saveState()
    c.translate((g.spine_rect[0] + g.spine_rect[2]) / 2 * PT, g.height / 2 * PT)
    c.rotate(-90)
    c.setFont(ttf, 7)
    c.drawCentredString(0, -2.5, "SPINE TITLE")
    c.restoreState()
    c.save()
    rep = P.preflight_cover(str(tmp_path / "c.pdf"), book)
    assert status(rep, "Spine text") == "FAIL"


def test_text_across_spine_fold_fails(tmp_path, ttf):
    book = K.Book.make("6x9", 200, "white")
    g = K.cover_geometry(book)
    c = blank_cover(tmp_path / "c.pdf", g)
    c.setFont(ttf, 20)
    c.drawString((g.spine_rect[0] - 0.3) * PT, 5 * PT, "ACROSS THE FOLD")
    c.save()
    rep = P.preflight_cover(str(tmp_path / "c.pdf"), book)
    assert status(rep, "Text across spine folds") == "FAIL"


def test_transparency_and_two_pages_flagged(tmp_path, ttf):
    book = K.Book.make("6x9", 100, "white")
    g = K.cover_geometry(book)
    c = blank_cover(tmp_path / "c.pdf", g)
    c.setFillAlpha(0.5)
    c.rect(2 * PT, 2 * PT, 2 * PT, 2 * PT, stroke=0, fill=1)
    c.showPage()
    c.rect(0, 0, 10, 10, fill=1)
    c.save()
    rep = P.preflight_cover(str(tmp_path / "c.pdf"), book)
    assert status(rep, "Transparency flattened") == "WARN"
    assert status(rep, "Single page") == "FAIL"


def test_cli_exit_codes(tmp_path):
    book = K.Book.make("8.5x11", 120, "white")
    cover.build_cover(book, str(tmp_path / "c.pdf"))
    ok = P.main(["cover", str(tmp_path / "c.pdf"), "--trim", "8.5x11", "--pages", "120", "--paper", "white"])
    bad = P.main(["cover", str(tmp_path / "c.pdf"), "--trim", "8.5x11", "--pages", "300", "--paper", "white"])
    assert ok == 0 and bad == 1


# ---------------------------------------------------------------- interiors
def make_interior(path, w, h, pages, ttf, text_xy=None, sizes=None, full_bleed_image=None, font=None):
    c = canvas.Canvas(str(path), pagesize=(w * PT, h * PT))
    for i in range(pages):
        pw, ph = sizes[i] if sizes and i < len(sizes) else (w, h)
        c.setPageSize((pw * PT, ph * PT))
        if full_bleed_image:
            c.drawImage(full_bleed_image, 0, 0, pw * PT, ph * PT)
        c.setFont(font or ttf, 11)
        x, y = text_xy(i, pw, ph) if text_xy else (pw / 2, ph / 2)
        c.drawCentredString(x * PT, y * PT, f"Page {i + 1}")
        c.showPage()
    c.save()


def test_clean_interior_passes(tmp_path, ttf):
    make_interior(tmp_path / "i.pdf", 6, 9, 24, ttf)
    rep = P.preflight_interior(str(tmp_path / "i.pdf"), "6x9", "white")
    assert rep.result == "PASS", rep.text()


def test_full_bleed_picture_book_passes(tmp_path, ttf, art):
    img = art(int(8.625 * 300) + 2, int(8.75 * 300) + 2)
    make_interior(tmp_path / "i.pdf", 8.625, 8.75, 24, ttf, full_bleed_image=img)
    rep = P.preflight_interior(str(tmp_path / "i.pdf"), "8.5x8.5", "premium")
    assert "with bleed" in rep.summary
    assert rep.result in ("PASS", "WARN"), rep.text()
    assert status(rep, "Bleed setup") == "PASS"
    assert status(rep, "Image resolution") == "PASS"


def test_too_few_pages_fails(tmp_path, ttf):
    make_interior(tmp_path / "i.pdf", 6, 9, 20, ttf)
    rep = P.preflight_interior(str(tmp_path / "i.pdf"), "6x9", "white")
    assert status(rep, "Page count") == "FAIL"


def test_mixed_page_sizes_fail(tmp_path, ttf):
    make_interior(tmp_path / "i.pdf", 6, 9, 24, ttf, sizes=[(6, 9)] * 10 + [(8.5, 11)] + [(6, 9)] * 13)
    rep = P.preflight_interior(str(tmp_path / "i.pdf"), "6x9", "white")
    assert status(rep, "Page size") == "FAIL"


def test_text_in_gutter_fails(tmp_path, ttf):
    # Page 1 is a right-hand page: its gutter is the left edge.
    make_interior(tmp_path / "i.pdf", 6, 9, 24, ttf, text_xy=lambda i, w, h: (0.45, 4.5) if i == 0 else (3, 4.5))
    rep = P.preflight_interior(str(tmp_path / "i.pdf"), "6x9", "white")
    assert status(rep, "Text inside margins") == "FAIL"
    detail = [c for c in rep.checks if c.name == "Text inside margins"][0]
    assert detail.items and detail.items[0].startswith("page 1 (right-hand)")


def test_art_to_edge_without_bleed_fails(tmp_path, ttf, art):
    img = art(1800, 2700)
    make_interior(tmp_path / "i.pdf", 6, 9, 24, ttf, full_bleed_image=img)
    rep = P.preflight_interior(str(tmp_path / "i.pdf"), "6x9", "white")
    assert status(rep, "Bleed setup") == "FAIL"


def test_interior_unembedded_font_and_placeholder(tmp_path, ttf):
    c = canvas.Canvas(str(tmp_path / "i.pdf"), pagesize=(6 * PT, 9 * PT))
    for i in range(24):
        c.setFont("Times-Roman", 11)
        c.drawString(1 * PT, 4 * PT, "Lorem ipsum dolor sit amet")
        c.showPage()
    c.save()
    rep = P.preflight_interior(str(tmp_path / "i.pdf"), "6x9", "cream")
    assert status(rep, "Fonts embedded") == "FAIL"
    assert status(rep, "Leftover template text") == "WARN"
