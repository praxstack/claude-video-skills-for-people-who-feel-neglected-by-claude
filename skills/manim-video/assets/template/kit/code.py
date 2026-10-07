"""CodePanel: Manim's Code (Pygments + Paragraph) in the film's palette, with an active-line highlight and
chunked reveal.

    code = CodePanel(CPP, language="cpp", size=28).move_to(LEFT * 3)
    code.hide_lines()                       # start with every line hidden (reveal in chunks as they are explained)
    self.play(*code.reveal(0, 4))           # lines 0..4 (0-based, inclusive) type in
    self.play(*code.focus(5, 6))            # highlight bar moves to lines 5-6, the rest dims
    self.play(*code.unfocus())
    glyphs = code.find(9, "dist[u]")        # the glyphs of a substring on line 9 (pulse them with the subject)

Ligatures: Code/Paragraph render through Text, which cannot switch off OpenType 'calt', so the code font must be
one without programming ligatures. DejaVu Sans Mono (shipped in fonts/) keeps != <= ++ -> as typed. Do not
switch to JetBrains Mono or Fira Code here (Manim raises an error for them, or they turn != into a single glyph).
"""
from manim import (DOWN, LEFT, RIGHT, UP, Code, FadeIn, RoundedRectangle, VGroup, rate_functions)
from pygments.style import Style
from pygments.token import (Comment, Keyword, Name, Number, Operator, Punctuation, String, Text, Token)

from .fx import conceal, soft_shadow, unconceal
from .style import AMBER, CYAN, DIM, INK, MINT, MONO, MUTED, PANEL, VIOLET, Z, fs


class FilmCodeStyle(Style):
    """Pygments style in the film palette (keywords violet, types cyan, numbers amber, comments muted)."""
    background_color = PANEL
    line_number_color = "#4E5A86"
    styles = {
        Token: INK, Text: INK,
        Comment: f"italic {MUTED}", Comment.Single: f"italic {MUTED}", Comment.Multiline: f"italic {MUTED}",
        Keyword: VIOLET, Keyword.Type: CYAN, Keyword.Constant: AMBER,
        Name: INK, Name.Function: "#9CC8FF", Name.Builtin: CYAN, Name.Class: CYAN,
        Number: AMBER, Number.Integer: AMBER, Number.Float: AMBER,
        Operator: "#FF9E7A", Punctuation: "#AEB6D3",
        String: MINT,
    }


class CodePanel(VGroup):
    def __init__(self, source, language="cpp", size=28, line_numbers=True, window=True, max_width=None):
        super().__init__()
        self.code = Code(code_string=source, language=language, formatter_style=FilmCodeStyle,
                         background="window" if window else "rectangle", add_line_numbers=line_numbers,
                         paragraph_config={"font": MONO, "font_size": fs(size), "line_spacing": 0.75},
                         background_config={"fill_color": PANEL, "stroke_color": DIM, "stroke_width": 1.5,
                                            "corner_radius": 0.22, "buff": 0.32, "fill_opacity": 0.96})
        if max_width and self.code.width > max_width:
            self.code.scale_to_fit_width(max_width)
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

    def focus(self, i, j=None, dim=0.38):
        """Move the highlight to lines i..j and dim the others."""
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
