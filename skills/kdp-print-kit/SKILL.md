---
name: kdp-print-kit
description: Build and check Amazon KDP print files. Use when making a KDP paperback or hardcover wraparound cover (spine width, cover size, template with guides), checking a cover or interior PDF before upload to KDP, or sizing a Kindle ebook cover. Covers trim sizes, bleed, safe margins, barcode area, page-count limits and paper types from KDP's help pages.
---

# KDP Print Kit

Three scripts and one spec file. Every KDP number lives in `specs.json` with the KDP help page it came from; the scripts read it, so update the specs there, not in code.

```
specs.json            KDP specs, dated, with source URLs and "confirmed" flags
scripts/kdpspecs.py   spec loader + cover/interior geometry (shared)
scripts/cover.py      dims | template | build | ebook
scripts/preflight.py  cover | interior
tests/                pytest suite (python -m pytest tests)
```

## Setup (do this first)

Needs Python 3.9+ and five packages. Before running any script, install them from this skill's folder:

```
pip install -r requirements.txt
```

That installs `reportlab`, `pypdf`, `pypdfium2`, `Pillow` and `numpy` (`pytest` too, for the tests). If an import fails later, run that line again. The cover builder also needs one TrueType font on the machine (DejaVu or Liberation on Linux, Arial or Helvetica on Mac/Windows), or pass `--font` and `--body-font` with your own `.ttf` files.

## Inputs to collect first

- **Trim** (e.g. `6x9`, `8.5x11`), **page count** of the final interior, **paper/ink**: `white`, `cream`, `groundwood`, `standard` (standard color), `premium` (premium color), **binding**: paperback (default) or hardcover.
- For a cover: front image (and optional back image or back colour), title, author, back text.
- If the interior PDF exists, take the page count from it (`preflight.py interior` prints it). The spine depends on it, so build the cover last.

## Workflow

1. **Sizes**: `python scripts/cover.py dims --trim 8.5x8.5 --pages 32 --paper premium`
   Gives full cover size, spine width, whether spine text is allowed (79+ pages), barcode box position. `--json` for machine output. Impossible combinations (e.g. 30 pages standard color, groundwood hardcover) stop with a plain reason.
2. **Template** (for someone designing in Canva, Affinity, Photoshop): `python scripts/cover.py template --trim 6x9 --pages 200 --paper cream --out cover-template` writes a 300 DPI PNG and a PDF with bleed (red), trim (blue), safe area (green), spine folds (magenta), spine text area and barcode box (yellow).
3. **Build**:
   ```
   python scripts/cover.py build --trim 8.5x11 --pages 120 --paper white \
     --front front.png [--back back.png | --back-color "#1d3557"] \
     --title "Big Print Word Search" --author "Name" --blurb @blurb.txt \
     [--front-text] [--spine-text "..."] [--font Title.ttf --body-font Body.ttf] \
     --out cover.pdf --preview
   ```
   - `cover.pdf` is the print file: one page, exact size, 300 DPI images, fonts embedded, alpha flattened, CMYK (use `--rgb` to keep RGB). No guides.
   - `--preview` adds `cover-preview.pdf/.png` with guides on top. Show the PNG to the user before they upload anything.
   - Images fill their panel including bleed and are centre-cropped; the builder warns when a crop is large or an image is under 300 DPI at print size (it says how many pixels are needed).
   - Spine text is added only when allowed and at 7 pt or more; it reads top to bottom. Spine colour defaults to the front image's left edge.
   - Back text is kept inside the safe area and above the barcode box; if it doesn't fit, the builder says so.
4. **Preflight** every file before upload, including ones made elsewhere:
   ```
   python scripts/preflight.py cover cover.pdf --trim 8.5x11 --pages 120 --paper white
   python scripts/preflight.py interior interior.pdf --trim 8.5x11 --paper white   # bleed auto-detected
   ```
   Exit code 1 if anything FAILs; `--json` for structured output.
5. **Ebook cover**: `python scripts/cover.py ebook --front front.png --out ebook.jpg` → 1600 x 2560 px RGB JPEG; adds KDP's suggested 3 px gray border when the edges are very light.

## What preflight checks

Cover: single page; page size vs trim + spine + bleed (on a mismatch it reports the page count the width implies); fonts embedded; text under 7 pt; image DPI (under 150 fail, under 300 warn); front/back text inside the 0.125 in safe line; text crossing a spine fold; spine text under 79 pages or too close to the spine edges; text or art in the barcode box; art not reaching the bleed; placeholder text; spot colours; RGB/mixed colour spaces; live transparency; file size (40 MB recommended, 650 MB max).

Interior: page count vs KDP limits for trim and paper; every page the same size, trim or trim + bleed (0.125 wide, 0.25 tall); text inside margins with the gutter from the page-count table (page 1 is a right-hand page, gutter on the left; bleed on the outside edge); art running to the edge without bleed; art that reaches the trim but stops short of the bleed; fonts, 7 pt, DPI, placeholder text, colour in black-ink books, transparency, blank pages.

Not checked: line weights (0.75 pt min) and gray fills (10% min), ink coverage, image content. Image bounds ignore clipping paths, so a clipped image can show as touching an edge.

When reporting to the user, lead with FAILs in plain words and say how to fix each (the report's wording is written for that). For a design made in another tool, fixes usually go back to that tool; for covers built here, rebuild with corrected inputs.

## Guardrails

- A clean preflight is a check against known rejection causes, not a promise KDP will accept the file. Say so.
- Hardcover sizes use third-party formulas because KDP publishes no formula (see `specs.json`, `"confirmed": false`). For hardcovers, have the user read the exact cover size from KDP's cover calculator and pass `--cover-size W H` to `build` and `preflight`.
- CMYK conversion is a simple formula without an ICC profile; bright blues and greens can print duller. If colour matters, the user should convert in a tool with a print profile.
- Don't upload to KDP, publish, or fill in KDP's forms for the user. The AI-content disclosure on KDP is the user's to answer: text an AI assistant wrote and images an AI model drew count as AI-generated there, even after edits.
- Low-content books (no ISBN): KDP places its barcode itself; keep the barcode box clear anyway.

## Spec values not confirmed on KDP's own pages

Four values could not be confirmed on Amazon's KDP help pages. Tell the user about the ones that touch their book:

- Hardcover wrap (0.591 in; KDP's page says "0.51 in (15 mm)", and 15 mm is 0.591 in), board overhang (+0.197 in width, +0.236 in height per panel) and spine board allowance (+0.189 in): third-party.
- Paperback barcode box offset (0.25 in from the spine fold and bottom trim): KDP gives only "lower right of the back cover".
- Standard color spine: 0.002252 in/page per the cover page; the trim page lists only "color 0.002347".
- Spine text threshold: "at least 79 pages" (cover page) vs "more than 79 pages" (trim page). KDP's spine-shift figure "0.0125 in (3.2 mm)" is internally inconsistent.

Re-check `specs.json` against the source URLs in its `meta.sources` when KDP changes its pages; the `checked` date shows when they were last read.
