import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import cover  # noqa: E402

FONT = cover.find_font(None, cover.FONT_CANDIDATES)


@pytest.fixture
def ttf():
    """Register an embeddable TrueType font and return its reportlab name."""
    return cover.register_font(FONT, "TestTTF")


@pytest.fixture
def art(tmp_path):
    """Return a function that writes a PNG of the given pixel size."""
    from PIL import Image, ImageDraw

    def make(w, h, name="art.png", color=(40, 120, 200)):
        img = Image.new("RGB", (w, h), color)
        d = ImageDraw.Draw(img)
        d.ellipse((w * 0.2, h * 0.2, w * 0.8, h * 0.8), fill=(250, 200, 80))
        p = tmp_path / name
        img.save(p)
        return str(p)

    return make
