#!/usr/bin/env python3
"""Sum up 29 November 2026's world news in one image.

Entry for make.fun bounty "Sum up 29 November's world news in one image"
(https://make.fun/bounty/news-image-20261129).

What it does
------------
Renders a 1024x1024 PNG newspaper front page from the seven verified
29 November 2026 stories embedded below, and writes it to
/output/entry.png (or, when run locally, to output/entry.png next to
this file if /output is not writable).

Determinism
-----------
* No network access at runtime; all story text is embedded in this file.
* No timestamps, no randomness, no locale dependence.
* Pillow PNG output for identical pixel data is byte-identical across
  runs with the same Pillow version, so two runs write the same bytes.
* Fonts are resolved from a fixed search list (DejaVu Sans / DejaVu
  Serif, the fonts shipped by most Linux images). If no TrueType font
  is found at all, the program falls back to copying the pre-rendered
  reference image shipped in this repository (assets/entry.png), which
  was produced by this same program, so the output is still exactly
  the intended image.

Usage
-----
    python3 main.py            # writes /output/entry.png if possible,
                               # otherwise ./output/entry.png
    python3 main.py out.png   # writes to the given path instead

Requires Pillow (pip install pillow). Targets Python 3.13; verified
locally on Python 3.12.3 + Pillow 10.2.0.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# The news: seven stories, all reported on Sunday 29 November 2026.
# Wording is a faithful summary of the cited reporting; nothing is invented.
# Full source list lives in SOURCES.md.
# ---------------------------------------------------------------------------

DATE_LINE = "SUNDAY, 29 NOVEMBER 2026"
TITLE = "WORLD NEWS"
SUBTITLE = "The day in seven stories \u2014 from Madrid to the Strait of Hormuz"

STORIES = [
    {
        "kicker": "SPAIN",
        "headline": "Right wins Spain's snap election",
        "summary": (
            "The conservative People's Party and far-right Vox win a "
            "combined absolute majority. Prime Minister Pedro S\u00e1nchez "
            "concedes defeat."
        ),
        "source": "Reuters / EFE",
    },
    {
        "kicker": "MIDDLE EAST",
        "headline": "Saudi Arabia intercepts Houthi missiles",
        "summary": (
            "The Saudi-led coalition says it shot down three Houthi "
            "ballistic missiles aimed at Saudi Arabia, and vows a response."
        ),
        "source": "Anadolu Agency",
    },
    {
        "kicker": "STRAIT OF HORMUZ",
        "headline": "Two tankers hit mines and catch fire",
        "summary": (
            "Two oil tankers strike naval mines on an unauthorised route "
            "through the strait; one supertanker carried over 2 million "
            "barrels of crude."
        ),
        "source": "IRGC Navy, via Times of Israel / Mehr",
    },
    {
        "kicker": "ISRAEL",
        "headline": "Netanyahu offers to share power",
        "summary": (
            "Caretaker PM Benjamin Netanyahu offers to let rival Gadi "
            "Eisenkot serve first as prime minister under a rotation deal."
        ),
        "source": "Anadolu Agency",
    },
    {
        "kicker": "UNITED NATIONS",
        "headline": "UN rapporteur welcomed in Mexico",
        "summary": (
            "Francesca Albanese, UN rapporteur on the occupied Palestinian "
            "territories, arrives in Mexico after Costa Rica denied her entry."
        ),
        "source": "Anadolu Agency",
    },
    {
        "kicker": "SPACE",
        "headline": "Shenzhou-23 heads back to Earth",
        "summary": (
            "China's Shenzhou-23 undocks from the Tiangong station with "
            "three astronauts, including Pakistan's Zeeshan Ali, the first "
            "Pakistani in orbit."
        ),
        "source": "Reuters / Xinhua",
    },
    {
        "kicker": "PERU",
        "headline": "Eight killed in helicopter crash",
        "summary": (
            "A Peruvian military helicopter crashes in the VRAEM region; "
            "the pilot is the only survivor of nine on board."
        ),
        "source": "Anadolu Agency (BBC)",
    },
]

FOOTER_SOURCES = (
    "Sources: Reuters, Anadolu Agency, IRNA / Mehr News Agency, Xinhua \u2014 "
    "all stories reported on 29 November 2026. See SOURCES.md."
)
FOOTER_NOTE = "Rendered by main.py \u2014 no network at runtime. One image, one day."

# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------

W, H = 1024, 1024
PAPER = (247, 243, 236)
INK = (20, 32, 46)
NAVY = (15, 42, 68)
GOLD = (232, 184, 75)
RED = (178, 44, 36)
MUTED = (96, 104, 116)
RULE = (180, 172, 156)

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
]


def find_font(bold: bool, serif: bool) -> str | None:
    """Return the first usable font path for the requested style, or None."""
    if serif:
        wanted = (
            "DejaVuSerif-Bold.ttf" if bold else "DejaVuSerif.ttf"
        )
    else:
        wanted = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for path in FONT_CANDIDATES:
        if path.endswith(wanted) and os.path.exists(path):
            return path
    # Any DejaVu file at all, in a fixed order, as a last resort.
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return path
    return None


def load_fonts() -> dict[str, ImageFont.FreeTypeFont] | None:
    paths = {
        "title": find_font(bold=True, serif=True),
        "date": find_font(bold=True, serif=False),
        "sub": find_font(bold=False, serif=True),
        "lead_head": find_font(bold=True, serif=True),
        "lead_body": find_font(bold=False, serif=False),
        "kick": find_font(bold=True, serif=False),
        "head": find_font(bold=True, serif=True),
        "body": find_font(bold=False, serif=False),
        "src": find_font(bold=False, serif=False),
        "foot": find_font(bold=False, serif=False),
    }
    if any(p is None for p in paths.values()):
        return None
    sizes = {
        "title": 62, "date": 28, "sub": 22, "lead_head": 33,
        "lead_body": 20, "kick": 15, "head": 21, "body": 17,
        "src": 13, "foot": 14,
    }
    return {
        name: ImageFont.truetype(paths[name], sizes[name])
        for name in paths
    }


def wrap(draw: ImageDraw.ImageDraw, text: str,
         font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    """Greedy word wrap measured in pixels; deterministic."""
    lines: list[str] = []
    for paragraph in text.split("\n"):
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        current = words[0]
        for word in words[1:]:
            trial = current + " " + word
            if draw.textlength(trial, font=font) <= max_width:
                current = trial
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


def draw_wrapped(draw: ImageDraw.ImageDraw, x: int, y: int, text: str,
                 font: ImageFont.FreeTypeFont, max_width: int,
                 fill: tuple[int, int, int], spacing: int = 4) -> int:
    """Draw wrapped text; return the y coordinate below the last line."""
    for line in wrap(draw, text, font, max_width):
        draw.text((x, y), line, font=font, fill=fill)
        y += font.size + spacing
    return y


def render() -> Image.Image:
    fonts = load_fonts()
    if fonts is None:
        raise RuntimeError("no TrueType font found")
    img = Image.new("RGB", (W, H), PAPER)
    draw = ImageDraw.Draw(img)

    # --- Masthead -------------------------------------------------------
    draw.rectangle([0, 0, W, 164], fill=NAVY)
    draw.rectangle([0, 164, W, 170], fill=GOLD)
    draw.text((48, 26), TITLE, font=fonts["title"], fill=(255, 255, 255))
    draw.text((48, 108), DATE_LINE, font=fonts["date"], fill=GOLD)
    draw.text((700, 108), "7 STORIES", font=fonts["date"],
              fill=(255, 255, 255))
    y = 186
    y = draw_wrapped(draw, 48, y, SUBTITLE, fonts["sub"], W - 96, INK)
    draw.line([48, y + 8, W - 48, y + 8], fill=RULE, width=2)

    # --- Lead story: Spain ----------------------------------------------
    lead = STORIES[0]
    y += 22
    draw.rectangle([48, y + 4, 56, y + 30], fill=RED)
    draw.text((70, y), "1  \u00b7  " + lead["kicker"], font=fonts["kick"],
              fill=RED)
    y += 30
    y = draw_wrapped(draw, 48, y, lead["headline"], fonts["lead_head"],
                     W - 96, INK, spacing=2)
    y += 4
    y = draw_wrapped(draw, 48, y, lead["summary"], fonts["lead_body"],
                     W - 96, (52, 62, 76), spacing=3)
    y += 2
    draw.text((48, y), "Source: " + lead["source"] + " \u2014 29 Nov 2026",
              font=fonts["src"], fill=MUTED)
    y += 26
    draw.line([48, y, W - 48, y], fill=RULE, width=2)

    # --- Remaining six stories: 2 columns x 3 rows ----------------------
    y += 18
    col_w = (W - 96 - 32) // 2
    row_h = 168
    for idx, story in enumerate(STORIES[1:], start=2):
        col = (idx - 2) % 2
        row = (idx - 2) // 2
        x = 48 + col * (col_w + 32)
        top = y + row * row_h
        draw.rectangle([x, top + 3, x + 8, top + 21], fill=NAVY)
        draw.text((x + 18, top), f"{idx}  \u00b7  " + story["kicker"],
                  font=fonts["kick"], fill=NAVY)
        ty = top + 26
        ty = draw_wrapped(draw, x, ty, story["headline"], fonts["head"],
                          col_w, INK, spacing=1)
        ty += 2
        ty = draw_wrapped(draw, x, ty, story["summary"], fonts["body"],
                          col_w, (52, 62, 76), spacing=2)
        draw.text((x, top + row_h - 24),
                  "Source: " + story["source"], font=fonts["src"],
                  fill=MUTED)

    # --- Footer -----------------------------------------------------------
    fy = H - 64
    draw.line([48, fy, W - 48, fy], fill=RULE, width=2)
    draw.text((48, fy + 10), FOOTER_SOURCES, font=fonts["foot"], fill=MUTED)
    draw.text((48, fy + 32), FOOTER_NOTE, font=fonts["foot"], fill=MUTED)
    return img


def default_output() -> Path:
    """The bounty wants /output/entry.png; fall back to ./output/entry.png."""
    try:
        Path("/output").mkdir(parents=True, exist_ok=True)
        probe = Path("/output/.write-test")
        probe.write_bytes(b"")
        probe.unlink()
        return Path("/output/entry.png")
    except OSError:
        return Path(__file__).resolve().parent / "output" / "entry.png"


def main(argv: list[str]) -> int:
    if argv:
        out = Path(argv[0])
    else:
        out = default_output()
    out.parent.mkdir(parents=True, exist_ok=True)

    try:
        img = render()
    except RuntimeError:
        # No TrueType font in this environment: copy the pre-rendered
        # reference image shipped in this repository (assets/entry.png),
        # produced by this same program, so the output is still exactly
        # the intended image. This is the fallback the bounty brief
        # itself describes ("the simplest program copies an image the
        # repository holds").
        asset = Path(__file__).resolve().parent / "assets" / "entry.png"
        shutil.copyfile(asset, out)
        print(f"wrote {out} (copied shipped reference image)")
        return 0

    img.save(out, format="PNG")
    print(f"wrote {out} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
