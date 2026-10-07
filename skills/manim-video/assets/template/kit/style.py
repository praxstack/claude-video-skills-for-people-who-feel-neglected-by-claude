"""Style tokens: palette, fonts, sizes, layers, layout. Change the look of the whole film here.

Units: Manim's frame is 14.22 x 8 units; at 1080p one unit is 135 px. Sizes below are written in CSS pixels
at 1080p (what quality-bar.md talks about) and converted with px() / fs().
"""
import os
import shutil

from manim import config

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.dirname(HERE)

# ----------------------------------------------------------------------------- palette (dark editorial / 3b1b)
BG = "#0A0F1E"          # base background (the PNG backdrop adds gradient, vignette, grain)
BG_DEEP = "#060912"
PANEL = "#131B34"       # cards, cells, code background
PANEL_HI = "#1B2546"    # raised card / active cell
INK = "#EEF1F8"         # main text
MUTED = "#9DA7C8"       # secondary text, labels: 7.1:1 on PANEL, 8:1 on BG (quality bar: text >= 4.5:1)
DIM = "#3A4672"         # inactive strokes, grid, never text (2:1)
EDGE = "#56638F"        # graph edges at rest
AMBER = "#FFB547"       # warm accent: the thing being looked at, prices, the answer
CYAN = "#3DD9C9"        # cool accent: valid, start, reads
CORAL = "#FF6B6B"       # illegal, wrong, over the limit
VIOLET = "#A48CFF"      # alternative route, destinations
MINT = "#7BE3B5"        # accepted, the pick
SHADOW = "#000000"
COMIC = "#FFD84D"       # comic burst fill
COMIC_INK = "#1A1206"   # comic outlines

# ----------------------------------------------------------------------------- fonts
DISPLAY = "Inter Display"   # headlines (system font here; brew/apt install Inter on a laptop)
SANS = "Inter"              # body, captions, labels
MONO = "DejaVu Sans Mono"   # code and numbers: no programming ligatures, so != stays != (shipped in fonts/)

# ----------------------------------------------------------------------------- sizes (CSS px at 1080p)
PX_PER_UNIT = 135.0
FS_PER_PX = 1 / 1.877       # Manim font_size per CSS px of em (measured: Inter font_size 100 = 187.7 px em)

SIZE = dict(
    hero=150,        # chapter numbers
    title=96,        # film title
    headline=72,     # chapter names, question text upper bound
    question=50,
    body=44,
    label=36,        # node numbers, row labels
    caption=42,
    code=30,         # quality bar: code 30-36 px
    small=32,        # the kit's floor for tags, chips, headers (START, INPUT, TIME, weights)
)
# The quality bar says nothing under 26 px. The kit's floor is 32 px because legibility.py measures the cap height,
# and on a 480p draft still a 26-28 px label reads 1-3 px low; lowercase-only words ("new", "row") read at their
# x-height (75% of the size), so small labels are set in capitals. MIN_TEXT is what WGraph.fit_labels() keeps
# weights and node numbers at when the graph is posed small (pose(), settle()).
MIN_TEXT = 32


def px(n):
    """CSS pixels at 1080p -> scene units."""
    return n / PX_PER_UNIT


def fs(n):
    """CSS pixel em size -> Manim font_size."""
    return n * FS_PER_PX


# ----------------------------------------------------------------------------- layout (scene units)
FW, FH = config.frame_width, config.frame_height          # 14.22 x 8
SAFE_X = FW / 2 - px(96)                                  # text stays 96 px from the sides
SAFE_TOP = FH / 2 - px(96)
CAPTION_BAND = px(180)                                    # bottom band reserved for captions
STAGE_BOTTOM = -FH / 2 + CAPTION_BAND + px(16)            # the subject lives above this line
STAGE_TOP = SAFE_TOP - px(60)                             # below the chapter tag

# ----------------------------------------------------------------------------- z layers (higher draws on top)
Z = dict(grid=-20, glow=-5, edge=0, edge_label=2, node=4, token=8, panel=10, panel_text=11,
         card=40, card_text=41, callout=50, hud=60, caption=70, overlay=80)

# ----------------------------------------------------------------------------- motion
RUN = dict(enter=0.5, exit=0.3, move=0.9, pop=0.45)       # default run times in seconds (motion, not placement)
DRIFT = 0.012                                             # camera breath per hold (fraction of frame width)

HAS_LATEX = shutil.which("latex") is not None and shutil.which("dvisvgm") is not None


def register_fonts():
    """Make the fonts shipped in fonts/ visible to Pango (no system install needed)."""
    try:
        import manimpango
    except ImportError:
        return
    d = os.path.join(SOURCE, "fonts")
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.lower().endswith((".ttf", ".otf")):
                manimpango.register_font(os.path.join(d, f))


register_fonts()


def _check_fonts():
    try:
        import manimpango
        have = set(manimpango.list_fonts())
    except Exception:
        return
    missing = [f for f in (SANS, DISPLAY, MONO) if f not in have]
    if missing:
        import sys
        print(f"FONT-MISSING {', '.join(missing)}: text falls back to another face. Install Inter (Linux: apt-get "
              "install fonts-inter; macOS: brew install --cask font-inter) or drop the .otf/.ttf files into "
              "source/fonts/.", file=sys.stderr, flush=True)


_check_fonts()
