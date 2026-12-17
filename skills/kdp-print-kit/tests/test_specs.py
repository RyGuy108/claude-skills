import pytest

import kdpspecs as K


@pytest.mark.parametrize("pages,paper,expected", [
    (120, "white", 0.27024),           # 120 x 0.002252
    (32, "premium", 0.075104),         # 32 x 0.002347
    (300, "cream", 0.75),              # 300 x 0.0025
    (100, "groundwood", 0.235),        # 100 x 0.00235
    (72, "standard", 0.162144),        # 72 x 0.002252
    (828, "white", 1.864656),
    (25, "white", 26 * 0.002252),      # odd count rounds up to 26
])
def test_paperback_spine_width(pages, paper, expected):
    trim = "6x9"
    b = K.Book.make(trim, pages, paper)
    assert b.spine_width() == pytest.approx(expected, abs=1e-9)


@pytest.mark.parametrize("trim,pages,paper,w,h", [
    ("8.5x8.5", 32, "premium", 17.325104, 8.75),   # worked example in the research write-up
    ("8.5x11", 120, "white", 17.52024, 11.25),
    ("6x9", 300, "cream", 13.0, 9.25),
    ("5x8", 24, "white", 10.304048, 8.25),
])
def test_paperback_full_cover(trim, pages, paper, w, h):
    g = K.cover_geometry(K.Book.make(trim, pages, paper))
    assert g.width == pytest.approx(w, abs=1e-6)
    assert g.height == pytest.approx(h, abs=1e-9)
    # panels add up
    assert g.front_trim[2] + g.edge == pytest.approx(g.width)
    assert g.spine_rect[2] - g.spine_rect[0] == pytest.approx(g.spine)


def test_hardcover_matches_third_party_worked_example():
    # coverlabpro.com: 6x9, 200 pages, white -> 14.214 x 10.417 in
    g = K.cover_geometry(K.Book.make("6x9", 200, "white", "hardcover"))
    assert g.width == pytest.approx(14.2154, abs=1e-3)
    assert g.height == pytest.approx(10.418, abs=1e-3)
    assert g.spine == pytest.approx(200 * 0.002252 + 0.189)


def test_override_size_moves_difference_into_spine():
    b = K.Book.make("6x9", 200, "white", "hardcover")
    g = K.cover_geometry(b, override_size=(14.25, 10.417))
    assert g.overridden and g.width == 14.25
    assert g.spine == pytest.approx(14.25 - 2 * 0.591 - 2 * 6.197)


@pytest.mark.parametrize("trim,pages,paper,binding,msg", [
    ("6x9", 30, "standard", "paperback", "at least 72"),
    ("6x9", 20, "white", "paperback", "at least 24"),
    ("8.5x11", 600, "white", "paperback", "at most 590"),
    ("8.27x11.69", 100, "standard", "paperback", "isn't offered"),
    ("6x9", 60, "white", "hardcover", "75 to 550"),
    ("8.5x11", 100, "white", "hardcover", "trim"),
    ("6x9", 100, "groundwood", "hardcover", "isn't offered"),
    ("6.5x9.5", 100, "white", "paperback", "custom"),
])
def test_rejects_impossible_books(trim, pages, paper, binding, msg):
    with pytest.raises(K.SpecError, match=msg):
        K.Book.make(trim, pages, paper, binding)


def test_custom_trim_allowed_with_flag():
    b = K.Book.make("6.5x9.5", 100, "white", allow_custom=True)
    assert any("Custom trim" in n for n in b.notes)


def test_spine_text_threshold():
    assert not K.Book.make("6x9", 78, "white").spine_text_allowed()[0]
    # KDP rounds odd counts up, so 79 pages prints as 80 and may carry spine text.
    assert K.Book.make("6x9", 79, "white").spine_text_allowed()[0]
    assert K.Book.make("6x9", 80, "white").spine_text_allowed()[0]


def test_gutter_table():
    assert K.gutter_margin(24) == 0.375
    assert K.gutter_margin(150) == 0.375
    assert K.gutter_margin(151) == 0.5
    assert K.gutter_margin(500) == 0.625
    assert K.gutter_margin(828) == 0.875


def test_interior_live_area_mirrors_gutter():
    b = K.Book.make("6x9", 200, "white")
    trim0, live0 = K.interior_live_area(b, 0, bleed=False)
    trim1, live1 = K.interior_live_area(b, 1, bleed=False)
    assert live0[0] == pytest.approx(0.5) and live0[2] == pytest.approx(6 - 0.25)    # recto: gutter left
    assert live1[0] == pytest.approx(0.25) and live1[2] == pytest.approx(6 - 0.5)    # verso: gutter right
    tb, lb = K.interior_live_area(b, 1, bleed=True)
    assert tb[0] == pytest.approx(0.125)   # verso bleed sits on the left (outside)
    assert lb[0] == pytest.approx(0.125 + 0.375)


def test_every_listed_trim_builds():
    s = K.specs()["paperback"]["trims_us"]
    for key, t in s.items():
        if "x" not in key:
            continue
        for paper, mx in t["max_pages"].items():
            if mx is None:
                continue
            lo = K.specs()["papers"][paper]["min_pages"]
            for pages in (lo, mx):
                g = K.cover_geometry(K.Book.make(key, pages, paper))
                assert g.width > 2 * t["w"] and g.height == pytest.approx(t["h"] + 0.25)
