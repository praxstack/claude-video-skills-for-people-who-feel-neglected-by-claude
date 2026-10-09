"""CodePanel: Manim's Code (Pygments + Paragraph) in the film's palette, with an active-line highlight and
chunked reveal.

    code = CodePanel(CPP, language="cpp", size=30).move_to(LEFT * 3)
    code.hide_lines()                       # start with every line hidden (reveal in chunks as they are explained)
    self.play(*code.reveal(0, 4))           # lines 0..4 (0-based, inclusive) type in
    self.play(*code.focus(5, 6))            # highlight bar moves to lines 5-6, the rest dims (still >= 4.5:1)
    self.play(*code.unfocus())
    glyphs = code.find(9, "dist[u]")        # the glyphs of a substring on line 9 (pulse them with the subject)

Ligatures: Code/Paragraph render through Text, which cannot switch off OpenType 'calt', so the code font must be
one without programming ligatures. DejaVu Sans Mono (shipped in fonts/) keeps != <= ++ -> as typed. Do not
switch to JetBrains Mono or Fira Code here (Manim raises an error for them, or they turn != into a single glyph).

Legibility (quality bar: code 30-36 px, every text >= 4.5:1): the panel is set at 30 px and never scaled below
it (max_width only shrinks it down to min_size; wrap long lines instead, about 50 columns fit beside a side
panel). Focus is the amber bar and highlight; the other lines dim to DIM_OPACITY, and every token colour below
stays above 4.5:1 on the panel even dimmed (the old 0.38 dim left comments at 1.8:1, practically invisible).
"""
from manim import (DOWN, LEFT, RIGHT, UP, Code, FadeIn, RoundedRectangle, VGroup, rate_functions)
from pygments.style import Style
from pygments.token import (Comment, Keyword, Name, Number, Operator, Punctuation, String, Text, Token)

from .fx import conceal, soft_shadow, unconceal
from .style import AMBER, CYAN, DIM, INK, MINT, MONO, PANEL, Z, fs

DIM_OPACITY = 0.78          # inactive lines in focus(); with the colours below the dimmest token stays >= 5:1
CODE_COMMENT = "#AEB7D5"    # 8.4:1 on PANEL, 5.6:1 dimmed
CODE_KEYWORD = "#BBA8FF"    # violet lifted for code: 8.2:1, 5.5:1 dimmed
CODE_PUNCT = "#BCC3DD"
CODE_OP = "#FFAE90"
CODE_LINENO = "#8D98BC"     # line numbers: 5.9:1 (they were #4E5A86, 2.5:1)


class FilmCodeStyle(Style):
    """Pygments style in the film palette (keywords violet, types cyan, numbers amber, comments grey-blue)."""
    background_color = PANEL
    line_number_color = CODE_LINENO
    styles = {
        Token: INK, Text: INK,
        Comment: f"italic {CODE_COMMENT}", Comment.Single: f"italic {CODE_COMMENT}",
        Comment.Multiline: f"italic {CODE_COMMENT}",
        Keyword: CODE_KEYWORD, Keyword.Type: CYAN, Keyword.Constant: AMBER,
        Name: INK, Name.Function: "#9CC8FF", Name.Builtin: CYAN, Name.Class: CYAN,
        Number: AMBER, Number.Integer: AMBER, Number.Float: AMBER,
        Operator: CODE_OP, Punctuation: CODE_PUNCT,
        String: MINT,
    }


class CodePanel(VGroup):
    def __init__(self, source, language="cpp", size=30, line_numbers=True, window=True, max_width=None,
                 min_size=30, line_spacing=0.6, buff=0.28):
        super().__init__()
        self.code = Code(code_string=source, language=language, formatter_style=FilmCodeStyle,
                         background="window" if window else "rectangle", add_line_numbers=line_numbers,
                         paragraph_config={"font": MONO, "font_size": fs(size), "line_spacing": line_spacing},
                         background_config={"fill_color": PANEL, "stroke_color": DIM, "stroke_width": 1.5,
                                            "corner_radius": 0.22, "buff": buff, "fill_opacity": 0.96})
        if max_width and self.code.width > max_width:
            k = max(max_width / self.code.width, min(1.0, min_size / size))
            if k < max_width / self.code.width - 1e-6:
                import sys
                print(f"CODE-TOO-WIDE: {self.code.width:.2f} units at {size} px > max_width {max_width}; kept at "
                      f"{min_size} px. Wrap the longest lines.", file=sys.stderr, flush=True)
            self.code.scale(k)
        self.lines = self.code.code_lines
        self.numbers = getattr(self.code, "line_numbers", None)
        self.bg = self.code.background
        self.source_lines = source.split("\n")
        self.shown = set(range(len(self.lines)))
        self.shadow = soft_shadow(self.bg)
        self.hl = RoundedRectangle(corner_radius=0.08, width=self.bg.width - 0.22, height=0.3, stroke_width=0,
                                   fill_color=AMBER, fill_opacity=0.13)
        self.bar = RoundedRectangle(corner_radius=0.03, width=0.07, height=0.3, stroke_width=0, fill_color=AMBER,
                                    fill_opacity=1)
        self.hl.set_opacity(0)
        self.bar.set_opacity(0)
        self.add(self.shadow, self.code, self.hl, self.bar)
        self.set_z_index(Z["panel"])
        self.hl.set_z_index(Z["panel"] + 1)
        self.bar.set_z_index(Z["panel"] + 2)
        self.lines.set_z_index(Z["panel_text"])
        if self.numbers is not None:
            self.numbers.set_z_index(Z["panel_text"])

    # ------------------------------------------------------------------ reveal
    def hide_lines(self):
        self.shown = set()
        conceal(self.lines)
        if self.numbers is not None:
            conceal(self.numbers)
        return self

    def reveal(self, i, j=None, lag=0.12):
        """Lines i..j (0-based, inclusive) fade in from the left, staggered."""
        j = i if j is None else j
        anims = []
        for k in range(i, j + 1):
            ln = unconceal(self.lines[k])
            self.shown.add(k)
            anims.append(FadeIn(ln, shift=RIGHT * 0.15, rate_func=rate_functions.ease_out_cubic))
            if self.numbers is not None:
                anims.append(FadeIn(unconceal(self.numbers[k])))
        return anims

    # ------------------------------------------------------------------ focus
    def _span(self, i, j):
        g = VGroup(*[self.lines[k] for k in range(i, j + 1) if len(self.lines[k])])
        if not len(g):
            g = self.lines[i]
        return g

    def focus(self, i, j=None, dim=DIM_OPACITY):
        """Move the highlight to lines i..j and dim the others (to `dim` opacity; keep it >= 0.75 so dimmed code
        stays readable)."""
        j = i if j is None else j
        g = self._span(i, j)
        h = g.height + 0.16
        cy = g.get_center()[1]
        x = self.bg.get_center()[0]
        anims = [self.hl.animate.set_opacity(0.13).stretch_to_fit_height(h).move_to([x, cy, 0]),
                 self.bar.animate.set_opacity(1).stretch_to_fit_height(h).move_to([self.bg.get_left()[0] + 0.12, cy, 0])]
        for k, ln in enumerate(self.lines):
            if len(ln) and k in self.shown:
                anims.append(ln.animate.set_opacity(1 if i <= k <= j else dim))
        return anims

    def unfocus(self):
        anims = [self.hl.animate.set_opacity(0), self.bar.animate.set_opacity(0)]
        for k, ln in enumerate(self.lines):
            if len(ln) and k in self.shown:
                anims.append(ln.animate.set_opacity(1))
        return anims

    def find(self, line, text):
        """The glyphs of `text` in line `line` (spaces are not glyphs, so the search ignores them)."""
        src = self.source_lines[line].replace(" ", "")
        k = src.find(text.replace(" ", ""))
        if k < 0:
            raise KeyError(f"{text!r} not on line {line}: {self.source_lines[line]!r}")
        return VGroup(*self.lines[line][k:k + len(text.replace(' ', ''))])
