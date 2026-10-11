"""LeetCode 787, Cheapest Flights Within K Stops: a Manim Community explainer.

Render one scene:   manim -qh lc787.py Problem
Render everything:  python build.py           (renders all scenes, joins them, writes timeline.json)

Every scene starts in the exact state the previous one ends in (same graph, same
chapter tag), so the joined film plays as one continuous take.
Narration WAVs come from make_voice.py; each beat lasts as long as its line.
"""
from manim import *
import json, os
import numpy as np
from narration import LINES, spoken

HERE = os.path.dirname(os.path.abspath(__file__))
VOICE = os.path.join(HERE, "voice")
try:
    DURS = json.load(open(os.path.join(VOICE, "durations.json")))
except FileNotFoundError:
    DURS = {}

# ---------------------------------------------------------------- palette
BG = "#0B1020"
PANEL = "#141B33"
PANEL2 = "#1B2442"
INK = "#E9EDF6"
MUTED = "#8691B3"
DIM = "#3B4670"
EDGE = "#55628F"
AMBER = "#F6B941"
TEAL = "#3BD6C3"
CORAL = "#FF6B6B"
VIOLET = "#A08CFF"
FONT = "Inter"
DISPLAY = "Inter Display"
MONO = "DejaVu Sans Mono"
INF = 10**9

CHAPTERS = {1: "The problem", 2: "Brute force", 3: "Intuition", 4: "Every approach", 5: "C++ and dry run"}

POS = {0: np.array([-3.6, 0.35, 0.0]), 1: np.array([0.0, 2.15, 0.0]),
       2: np.array([0.0, -1.45, 0.0]), 3: np.array([3.6, 0.35, 0.0])}
EDGES = [(0, 1, 100), (1, 2, 100), (2, 0, 100), (1, 3, 600), (2, 3, 200)]
SIDE = {(0, 1): 1, (1, 2): 1, (2, 0): 1, (1, 3): 1, (2, 3): -1}


def T(s, size=28, color=INK, weight=NORMAL, font=FONT):
    return Text(s, font=font, font_size=size, color=color, weight=weight)


def M(s, size=24, color=INK, weight=NORMAL):
    return Text(s, font=MONO, font_size=size, color=color, weight=weight)


def val(v):
    return "∞" if v >= INF else str(v)


def sup(base, exp, size=40, color=INK, weight=BOLD, tail=""):
    """Text with a superscript, since LaTeX is not available: base^exp + tail."""
    b = T(base, size, color, weight)
    e = T(exp, int(size * 0.6), color, weight).next_to(b, RIGHT, buff=0.04).align_to(b, UP).shift(UP * size * 0.004)
    g = VGroup(b, e)
    if tail:
        g.add(T(tail, size, color, weight).next_to(e, RIGHT, buff=0.04).align_to(b, DOWN))
    return g


def wrap(text, width=66):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    lines.append(cur)
    return "\n".join(lines)


def make_plane(color=INK, scale=1.0):
    P = lambda pts: Polygon(*[np.array([x, y, 0.0]) for x, y in pts])
    body = P([(0.38, 0), (0.30, 0.06), (-0.26, 0.06), (-0.36, 0.025), (-0.36, -0.025), (-0.26, -0.06), (0.30, -0.06)])
    wing = P([(0.10, 0.05), (-0.10, 0.36), (-0.19, 0.36), (-0.07, 0.05)])
    tail = P([(-0.20, 0.05), (-0.30, 0.19), (-0.36, 0.19), (-0.32, 0.05)])
    g = VGroup(wing, wing.copy().flip(RIGHT, about_point=ORIGIN), tail,
               tail.copy().flip(RIGHT, about_point=ORIGIN), body)
    g.set_fill(color, 1).set_stroke(BG, 1.5).scale(scale)
    g.heading = 0.0
    return g


def dot_grid():
    dots = VGroup(*[Dot([x, y, 0], radius=0.012, color=DIM, fill_opacity=0.55)
                    for x in np.arange(-9, 9.01, 0.6) for y in np.arange(-5.4, 5.41, 0.6)])
    return dots


# ---------------------------------------------------------------- the persistent actor: the flight map
class FlightMap(VGroup):
    def __init__(self, with_edges=True):
        super().__init__()
        self.nodes, self.edges, self.prices = {}, {}, {}
        self.edge_layer, self.price_layer, self.node_layer = VGroup(), VGroup(), VGroup()
        for i, p in POS.items():
            ring = Circle(radius=0.44, stroke_color=INK, stroke_width=3, fill_color=PANEL, fill_opacity=1).move_to(p)
            num = T(str(i), 36, INK, BOLD).move_to(p)
            g = VGroup(ring, num)
            self.nodes[i] = g
            self.node_layer.add(g)
        for u, v, w in EDGES:
            a = Arrow(POS[u], POS[v], buff=0.52, stroke_width=4, color=EDGE, tip_length=0.22,
                      max_tip_length_to_length_ratio=0.2, max_stroke_width_to_length_ratio=10)
            d = normalize(POS[v] - POS[u])
            perp = np.array([-d[1], d[0], 0.0]) * SIDE[(u, v)]
            lab = T(str(w), 26, AMBER, MEDIUM).move_to((POS[u] + POS[v]) / 2 + perp * 0.36)
            self.edges[(u, v)] = a
            self.prices[(u, v)] = lab
            if with_edges:
                self.edge_layer.add(a)
                self.price_layer.add(lab)
        self.add(self.edge_layer, self.price_layer, self.node_layer)

    def c(self, i):
        return self.nodes[i].get_center()

    def ring(self, i):
        return self.nodes[i][0]

    def reveal(self, u, v):
        """Add an edge that was built at home coordinates, mapped to where the map is now.
        The price label is returned unattached; call settle_label() once it has landed."""
        a, lab = self.edges[(u, v)], self.prices[(u, v)]
        s = np.linalg.norm(self.c(3) - self.c(0)) / np.linalg.norm(POS[3] - POS[0])
        off = self.c(0) - s * POS[0]
        for m in (a, lab):
            m.scale(s, about_point=ORIGIN).shift(off)
        self.edge_layer.add(a)
        return a, lab

    def settle_label(self, scene, u, v):
        lab = self.prices[(u, v)]
        scene.remove(lab)
        self.price_layer.add(lab)

    def reset_colors(self):
        anims = [a.animate.set_color(EDGE).set_stroke(width=4) for a in self.edges.values()]
        anims += [self.ring(i).animate.set_stroke(INK, 3) for i in POS]
        return anims


class Row(VGroup):
    """One DP row: a label and four cells, one per city."""

    def __init__(self, vals, label="", cw=0.95, ch=0.66, size=28, label_w=1.7):
        super().__init__()
        self.cells = VGroup(*[RoundedRectangle(corner_radius=0.1, width=cw, height=ch, stroke_color=DIM,
                                               stroke_width=2, fill_color=PANEL, fill_opacity=1)
                              for _ in vals]).arrange(RIGHT, buff=0.1)
        self.size = size
        self.vals = VGroup(*[T(val(v), size, MUTED if v >= INF else INK, MEDIUM).move_to(c)
                             for v, c in zip(vals, self.cells)])
        self.label = T(label, 22, MUTED, MEDIUM)
        self.label.move_to(self.cells.get_left() + LEFT * (0.18 + self.label.width / 2))
        self.add(self.cells, self.vals, self.label)

    def upd(self, i, v, color=TEAL):
        """Animations that write v into cell i (unpack them into play())."""
        new = T(val(v), self.size, color, BOLD).move_to(self.cells[i])
        return [self.cells[i].animate.set_stroke(color, 3), Transform(self.vals[i], new)]


# ---------------------------------------------------------------- base scene: captions, voice, pins, timeline
class Base(MovingCameraScene):
    chapter = 0       # chapter shown in the tag when the scene starts

    def setup(self):
        super().setup()
        self.camera.background_color = BG
        self.timeline, self.cap, self.cur = [], None, None
        self.add(dot_grid())
        self.tag = None
        if self.chapter:
            self.tag = self.make_tag(self.chapter)
            self.add(self.tag)

    # pinned mobjects keep their place on screen while the camera moves
    def pin(self, mob, center):
        FW = config.frame_width
        base_w = mob.width
        center = np.array(center, dtype=float)

        def upd(m):
            f = self.camera.frame
            s = f.width / FW
            m.set_width(base_w * s)
            m.move_to(f.get_center() + center * s)
        mob.add_updater(upd)
        upd(mob)
        return mob

    def make_tag(self, n):
        num = T(f"{n:02d}", 22, AMBER, BOLD)
        name = T(CHAPTERS[n].upper(), 18, MUTED, BOLD).next_to(num, RIGHT, buff=0.22)
        bars = VGroup(*[RoundedRectangle(corner_radius=0.02, width=0.34, height=0.06, stroke_width=0,
                                         fill_color=AMBER if i + 1 == n else (MUTED if i + 1 < n else DIM),
                                         fill_opacity=1) for i in range(5)]).arrange(RIGHT, buff=0.08)
        bars.next_to(name, RIGHT, buff=0.35)
        g = VGroup(num, name, bars)
        return self.pin(g, [-7.11 + 0.55 + g.width / 2, 3.58, 0])

    def make_caption(self, text):
        t = T(wrap(text, 78), 26, INK)
        if len(t.submobjects) and t.width > 12.6:
            t.scale_to_fit_width(12.6)
        back = RoundedRectangle(corner_radius=0.16, width=t.width + 0.6, height=t.height + 0.34, stroke_width=0,
                                fill_color=BG, fill_opacity=0.82).move_to(t)
        g = VGroup(back, t)
        return self.pin(g, [0, -3.42 + max(0, (t.height - 0.4)) / 2 * 0, 0])

    # one beat = one narration line; it lasts at least as long as its audio
    def beat(self, key):
        self.end_beat()
        text = LINES[key]
        dur = DURS.get(key, len(spoken(text).split()) / 2.7)
        wav = os.path.join(VOICE, f"{key}.wav")
        if os.path.exists(wav):
            self.add_sound(wav, time_offset=0.1)
        new = self.make_caption(text)
        new.shift(DOWN * 0.0)
        self.cur = (key, self.renderer.time, dur)
        if self.cap is not None:
            self.play(FadeOut(self.cap, shift=UP * 0.08), run_time=0.14)
        self.play(FadeIn(new, shift=UP * 0.08), run_time=0.2)
        self.cap = new

    def hold(self, extra=0.0):
        """Wait until the current line has finished playing."""
        if self.cur:
            key, start, dur = self.cur
            need = start + 0.1 + dur + 0.25 - self.renderer.time
            if need > 0.02:
                self.wait(need)
        if extra:
            self.wait(extra)

    def end_beat(self):
        if self.cur:
            self.hold()
            key, start, dur = self.cur
            self.timeline.append({"key": key, "start": round(start, 3), "dur": round(self.renderer.time - start, 3),
                                  "voice": round(dur, 3), "text": LINES[key], "spoken": spoken(LINES[key])})
            self.cur = None

    def close(self):
        self.end_beat()
        if self.cap is not None:
            self.play(FadeOut(self.cap), run_time=0.35)
            self.cap = None

    def tear_down(self):
        super().tear_down()
        with open(os.path.join(HERE, "build", f"timeline_{type(self).__name__}.json"), "w") as f:
            json.dump({"scene": type(self).__name__, "chapter": self.chapter_of(), "beats": self.timeline}, f, indent=1)

    def chapter_of(self):
        return {"Intro": 0, "Problem": 1, "Brute": 2, "Intuition": 3, "Approaches": 4, "DryRun": 5}[type(self).__name__]

    # big typographic chapter card that collapses into the corner tag
    def chapter_card(self, n, dim_targets=()):
        shade = Rectangle(width=40, height=30, stroke_width=0, fill_color=BG, fill_opacity=0.0)
        self.add(shade)
        big = T(f"{n:02d}", 150, AMBER, BOLD, DISPLAY)
        title = T(CHAPTERS[n], 72, INK, BOLD, DISPLAY)
        grp = VGroup(big, title).arrange(RIGHT, buff=0.5).move_to(UP * 0.3)
        big_t, title_t = big.copy(), title.copy()
        big.shift(LEFT * 3).set_opacity(0)
        title.shift(RIGHT * 3).set_opacity(0)
        self.play(shade.animate.set_fill(opacity=0.86),
                  big.animate.shift(RIGHT * 3).set_opacity(1),
                  title.animate.shift(LEFT * 3).set_opacity(1),
                  run_time=0.9, rate_func=rate_functions.ease_out_cubic)
        self.wait(0.7)
        new_tag = self.make_tag(n)
        new_tag.clear_updaters()
        anims = [ReplacementTransform(big, new_tag[0]), ReplacementTransform(title, new_tag[1]),
                 FadeIn(new_tag[2]), shade.animate.set_fill(opacity=0)]
        if self.tag is not None:
            anims.append(FadeOut(self.tag))
        self.play(*anims, run_time=0.9, rate_func=rate_functions.ease_in_out_cubic)
        self.remove(shade, new_tag[0], new_tag[1], new_tag[2])
        self.tag = self.make_tag(n)
        self.add(self.tag)

    # fly the plane along a route on the map, lighting edges
    def fly(self, fm, plane, route, color=AMBER, rt=1.0, extra=None):
        for idx, (u, v) in enumerate(zip(route, route[1:])):
            a, b = fm.c(u), fm.c(v)
            ang = angle_of_vector(b - a)
            delta = (ang - plane.heading + PI) % TAU - PI
            if abs(delta) > 0.01:
                self.play(Rotate(plane, delta, about_point=plane.get_center()), run_time=0.22)
                plane.heading += delta
            e = fm.edges[(u, v)]
            anims = [MoveAlongPath(plane, Line(a, b)), e.animate.set_color(color).set_stroke(width=6)]
            if extra:
                anims += extra(idx)
            self.play(*anims, run_time=rt, rate_func=rate_functions.ease_in_out_sine)

    def think(self, secs=2.4, at=None):
        """A countdown ring: pause and try to answer before the reveal."""
        at = at if at is not None else self.camera.frame.get_center() + DOWN * 1.15
        bgc = Circle(radius=0.28, stroke_color=DIM, stroke_width=5).move_to(at)
        tr = ValueTracker(0.001)
        arc = always_redraw(lambda: Arc(radius=0.28, start_angle=PI / 2, angle=-TAU * tr.get_value(),
                                        stroke_color=AMBER, stroke_width=5).move_arc_center_to(at))
        lab = T("think", 20, MUTED, MEDIUM).next_to(bgc, DOWN, buff=0.16)
        self.play(FadeIn(bgc), FadeIn(lab), run_time=0.25)
        self.add(arc)
        self.play(tr.animate.set_value(1), run_time=secs, rate_func=linear)
        self.remove(arc)
        self.play(FadeOut(bgc), FadeOut(lab), run_time=0.25)

    def question_card(self, num, text):
        shade = Rectangle(width=40, height=30, stroke_width=0, fill_color=BG, fill_opacity=0)
        q = T(f"Q{num}", 110, AMBER, BOLD, DISPLAY)
        body = T(wrap(text, 34), 46, INK, BOLD, DISPLAY)
        grp = VGroup(q, body).arrange(RIGHT, buff=0.6).move_to(self.camera.frame.get_center() + UP * 0.6)
        if grp.width > 12.5:
            grp.scale_to_fit_width(12.5)
        self.add(shade)
        self.play(shade.animate.set_fill(opacity=0.9), FadeIn(q, shift=RIGHT * 0.6),
                  FadeIn(body, shift=LEFT * 0.6), run_time=0.7, rate_func=rate_functions.ease_out_cubic)
        return VGroup(shade, q, body)


def ripple(node, color=TEAL):
    """An expanding ring that fades: a tasteful 'look here' on a city."""
    c = Circle(radius=node.width / 2 + 0.02, stroke_color=color, stroke_width=6).move_to(node)
    return FadeOut(c, scale=1.8)


def home_map(with_edges=True):
    return FlightMap(with_edges)


# ================================================================ 00 Intro
class Intro(Base):
    chapter = 0

    def construct(self):
        title = T("Cheapest Flights", 96, INK, BOLD, DISPLAY)
        title2 = T("Within K Stops", 96, AMBER, BOLD, DISPLAY)
        sub = T("LeetCode 787  ·  Graphs  ·  Bellman-Ford", 28, MUTED, MEDIUM)
        block = VGroup(title, title2, sub).arrange(DOWN, buff=0.22).move_to(UP * 0.2)
        sub.shift(DOWN * 0.15)
        self.add(block)
        plane = make_plane(INK, 1.1).move_to(LEFT * 8 + DOWN * 2.7)
        path = ArcBetweenPoints(LEFT * 8 + DOWN * 2.7, RIGHT * 8 + DOWN * 1.2, angle=-PI / 9)
        trail = DashedVMobject(path.copy().set_stroke(AMBER, 2.5), num_dashes=60)
        self.beat("i1")
        plane.heading = 0
        start_dir = path.point_from_proportion(0.01) - path.point_from_proportion(0)
        plane.rotate(angle_of_vector(start_dir))

        def orient(m, a):
            p = path.point_from_proportion(min(a, 0.999))
            q = path.point_from_proportion(min(a + 0.001, 1))
            m.move_to(p)
            ang = angle_of_vector(q - p)
            m.rotate(ang - m.heading)
            m.heading = ang
        plane.heading = angle_of_vector(start_dir)
        self.play(UpdateFromAlphaFunc(plane, orient), Create(trail), run_time=3.2, rate_func=rate_functions.ease_in_out_sine)
        self.remove(plane)
        self.play(self.camera.frame.animate.scale(0.97), run_time=1.2, rate_func=smooth)
        fm = home_map(with_edges=False)
        self.add(fm)
        self.beat("i2")
        # the title flies through the camera; the four cities are waiting underneath
        self.play(block.animate.scale(3.2).set_opacity(0), FadeOut(trail),
                  self.camera.frame.animate.scale(1 / 0.97),
                  LaggedStart(*[GrowFromCenter(n) for n in fm.node_layer], lag_ratio=0.15),
                  run_time=1.6, rate_func=rate_functions.ease_in_out_cubic)
        parts = VGroup(*[VGroup(T(f"{i:02d}", 26, AMBER, BOLD), T(CHAPTERS[i], 26, INK, MEDIUM)).arrange(RIGHT, buff=0.18)
                         for i in range(1, 6)]).arrange(RIGHT, buff=0.55).move_to(DOWN * 2.55)
        if parts.width > 13:
            parts.scale_to_fit_width(13)
        self.play(LaggedStart(*[FadeIn(p, shift=UP * 0.2) for p in parts], lag_ratio=0.35), run_time=2.4)
        self.hold()
        self.play(FadeOut(parts, shift=DOWN * 0.2), run_time=0.5)
        self.close()


# ================================================================ 01 Problem
class Problem(Base):
    chapter = 0

    def construct(self):
        fm = home_map(with_edges=False)
        self.add(fm)
        self.chapter_card(1)
        # move the map left to make room for the input panel
        self.play(fm.animate.scale(0.82).shift(LEFT * 2.35 + DOWN * 0.1), run_time=1.0, rate_func=rate_functions.ease_in_out_cubic)

        px = 3.2
        def line(txt, y, size=28, color=INK):
            return M(txt, size, color).move_to([px, y, 0]).align_to([1.7, 0, 0], LEFT)

        panel = RoundedRectangle(corner_radius=0.2, width=5.6, height=6.2, stroke_color=DIM, stroke_width=1.5,
                                 fill_color=PANEL, fill_opacity=0.9).move_to([4.15, 0.25, 0])
        head = T("INPUT", 18, MUTED, BOLD).move_to(panel.get_corner(UL) + RIGHT * 0.65 + DOWN * 0.32)
        self.play(FadeIn(panel, shift=LEFT * 0.3), FadeIn(head), run_time=0.6)

        # n
        self.beat("p1")
        n_line = line("n = 4", 2.55)
        n_line[0].set_color(TEAL)
        self.play(Write(n_line), run_time=0.6)
        self.play(LaggedStart(*[ripple(fm.nodes[i], TEAL) for i in range(4)], lag_ratio=0.25), run_time=1.6)

        # flights
        self.beat("p2")
        f_head = line("flights =", 1.95)
        legend = VGroup(M("[", 24, MUTED), M("from", 24, TEAL), M(",", 24, MUTED), M("to", 24, VIOLET),
                        M(",", 24, MUTED), M("price", 24, AMBER), M("]", 24, MUTED)).arrange(RIGHT, buff=0.08)
        for c in (legend[2], legend[4]):
            c.align_to(legend[1], DOWN)
        legend.next_to(f_head, RIGHT, buff=0.25)
        self.play(Write(f_head), FadeIn(legend, shift=UP * 0.15), run_time=0.8)
        rows = []
        for j, (u, v, w) in enumerate(EDGES):
            r = VGroup(M("[", 26, MUTED), M(str(u), 26, TEAL), M(",", 26, MUTED), M(str(v), 26, VIOLET),
                       M(",", 26, MUTED), M(str(w), 26, AMBER), M("]", 26, MUTED)).arrange(RIGHT, buff=0.1)
            for c in (r[2], r[4]):
                c.align_to(r[1], DOWN).shift(DOWN * 0.05)
            r.move_to([0, 1.4 - j * 0.5, 0]).align_to([2.0, 0, 0], LEFT)
            rows.append(r)
        self.hold()

        # first flight decoded: the triple turns into an arrow
        self.beat("p3")
        r0 = rows[0]
        self.play(FadeIn(r0, shift=RIGHT * 0.2), run_time=0.5)
        self.play(Indicate(r0[1], color=TEAL), ripple(fm.nodes[0], TEAL), run_time=0.7)
        self.play(Indicate(r0[3], color=VIOLET), ripple(fm.nodes[1], VIOLET), run_time=0.7)
        a, lab = fm.reveal(0, 1)
        self.play(GrowArrow(a), TransformFromCopy(r0[5], lab), run_time=1.1)
        fm.settle_label(self, 0, 1)

        # the rest
        self.beat("p4")
        anims = []
        for j, (u, v, w) in enumerate(EDGES[1:], start=1):
            a, lab = fm.reveal(u, v)
            anims.append(AnimationGroup(FadeIn(rows[j], shift=RIGHT * 0.2), GrowArrow(a), TransformFromCopy(rows[j][5], lab)))
        self.play(LaggedStart(*anims, lag_ratio=0.45), run_time=3.0)
        for (u, v, w) in EDGES[1:]:
            fm.settle_label(self, u, v)
        back = fm.edges[(2, 0)]
        self.play(back.animate.set_color(VIOLET).set_stroke(width=7), Indicate(rows[2], color=VIOLET), run_time=0.7)
        self.play(back.animate.set_color(EDGE).set_stroke(width=4), run_time=0.5)

        # src, dst
        self.beat("p5")
        s_line = line("src = 0", -1.05)
        d_line = line("dst = 3", -1.05).shift(RIGHT * 2.2)
        s_line[:3].set_color(TEAL)
        d_line[:3].set_color(AMBER)
        start_tag = T("START", 18, TEAL, BOLD).next_to(fm.nodes[0], DOWN, buff=0.18)
        end_tag = T("END", 18, AMBER, BOLD).next_to(fm.nodes[3], DOWN, buff=0.18)
        self.play(Write(s_line), fm.ring(0).animate.set_stroke(TEAL, 5), FadeIn(start_tag, shift=UP * 0.1), run_time=0.8)
        self.play(Write(d_line), fm.ring(3).animate.set_stroke(AMBER, 5), FadeIn(end_tag, shift=UP * 0.1), run_time=0.8)

        # k
        self.beat("p6")
        k_line = line("k = 1", -1.52)
        k_line[0].set_color(CORAL)
        self.play(Write(k_line), run_time=0.6)
        stop_ring = DashedVMobject(Circle(radius=0.62, color=CORAL, stroke_width=3), num_dashes=24).move_to(fm.c(1))
        stop_lab = T("a stop", 20, CORAL, BOLD).next_to(stop_ring, UP, buff=0.08)
        self.play(Create(stop_ring), FadeIn(stop_lab), run_time=0.9)
        self.hold()
        self.play(FadeOut(stop_ring), FadeOut(stop_lab), run_time=0.4)

        # the output
        self.beat("p7")
        out = VGroup(T("RETURN", 18, MUTED, BOLD), T("cheapest price with ≤ k stops", 24, INK, MEDIUM),
                     T("or −1 if none", 24, CORAL, MEDIUM)).arrange(DOWN, buff=0.1, aligned_edge=LEFT)
        out.move_to([0, -2.35, 0]).align_to([1.7, 0, 0], LEFT).align_to([0, -1.88, 0], UP)
        self.play(FadeIn(out, shift=UP * 0.15), run_time=0.7)
        self.hold()

        # clear the panel, ledger of routes takes its place
        inputs = VGroup(head, n_line, f_head, legend, *rows, s_line, d_line, k_line, out)
        self.play(FadeOut(inputs, shift=RIGHT * 0.3), run_time=0.6)
        ledger_head = T("ROUTES", 18, MUTED, BOLD).move_to(head)
        self.play(FadeIn(ledger_head), run_time=0.3)

        plane = make_plane(INK, 0.9).move_to(fm.c(0))
        self.play(FadeIn(plane, scale=0.5), run_time=0.4)

        # route A
        self.beat("p8")
        ra = M("0→1→3", 30, INK).move_to([2.6, 2.3, 0]).align_to([1.7, 0, 0], LEFT)
        sum_a = VGroup(T("100", 30, AMBER, MEDIUM), T("+", 30, MUTED), T("600", 30, AMBER, MEDIUM), T("=", 30, MUTED),
                       T("700", 34, INK, BOLD)).arrange(RIGHT, buff=0.16).next_to(ra, DOWN, aligned_edge=LEFT, buff=0.3)
        self.play(FadeIn(ra, shift=UP * 0.1), run_time=0.4)
        self.fly(fm, plane, [0, 1, 3], AMBER, 1.0,
                 extra=lambda i: [TransformFromCopy(fm.prices[[(0, 1), (1, 3)][i]], sum_a[2 * i])] + ([FadeIn(sum_a[1])] if i == 1 else []))
        self.play(FadeIn(sum_a[3:]), run_time=0.5)
        stop1 = T("1 stop", 24, TEAL, BOLD)
        ok = T("✓", 30, TEAL, BOLD)
        tagA = VGroup(stop1, ok).arrange(RIGHT, buff=0.15).next_to(sum_a, DOWN, aligned_edge=LEFT, buff=0.2)
        self.play(ripple(fm.nodes[1], TEAL), FadeIn(tagA, shift=UP * 0.1), run_time=0.8)

        # route B
        self.beat("p9")
        self.play(*[e.animate.set_color(EDGE).set_stroke(width=4) for e in fm.edges.values()],
                  plane.animate.move_to(fm.c(0)), run_time=0.6)
        rb = M("0→1→2→3", 30, INK).move_to([2.6, 0.55, 0]).align_to([1.7, 0, 0], LEFT)
        sum_b = VGroup(T("100", 30, AMBER, MEDIUM), T("+", 30, MUTED), T("100", 30, AMBER, MEDIUM), T("+", 30, MUTED),
                       T("200", 30, AMBER, MEDIUM), T("=", 30, MUTED), T("400", 34, INK, BOLD)).arrange(RIGHT, buff=0.14)
        sum_b.next_to(rb, DOWN, aligned_edge=LEFT, buff=0.3)
        self.play(FadeIn(rb, shift=UP * 0.1), run_time=0.4)
        segs = [(0, 1), (1, 2), (2, 3)]
        self.fly(fm, plane, [0, 1, 2, 3], VIOLET, 0.85,
                 extra=lambda i: [TransformFromCopy(fm.prices[segs[i]], sum_b[2 * i])] + ([FadeIn(sum_b[2 * i - 1])] if i else []))
        self.play(FadeIn(sum_b[5:]), Flash(sum_b[6], color=VIOLET, flash_radius=0.45), run_time=0.7)
        s1 = DashedVMobject(Circle(radius=0.6, color=CORAL, stroke_width=3), num_dashes=22).move_to(fm.c(1))
        s2 = DashedVMobject(Circle(radius=0.6, color=CORAL, stroke_width=3), num_dashes=22).move_to(fm.c(2))
        stop2 = T("2 stops > k", 24, CORAL, BOLD)
        no = T("✗", 30, CORAL, BOLD)
        tagB = VGroup(stop2, no).arrange(RIGHT, buff=0.15).next_to(sum_b, DOWN, aligned_edge=LEFT, buff=0.2)
        self.play(Create(s1), Create(s2), FadeIn(tagB, shift=UP * 0.1), run_time=0.9)
        strike = Line(rb.get_left() + LEFT * 0.1, sum_b.get_right() + RIGHT * 0.1, color=CORAL, stroke_width=4)
        strike.move_to(VGroup(rb, sum_b).get_center())
        self.play(Create(strike), VGroup(rb, sum_b).animate.set_opacity(0.45), run_time=0.6)

        # answer
        self.beat("p10")
        self.play(FadeOut(s1), FadeOut(s2), plane.animate.move_to(fm.c(0)),
                  *[e.animate.set_color(EDGE).set_stroke(width=4) for e in fm.edges.values()], run_time=0.6)
        for e in [(0, 1), (1, 3)]:
            fm.edges[e].set_color(AMBER).set_stroke(width=6)
        self.play(*[ShowPassingFlash(fm.edges[e].copy().set_stroke(AMBER, 10), time_width=0.6) for e in [(0, 1), (1, 3)]],
                  run_time=0.9)
        ans = VGroup(T("answer", 24, MUTED, MEDIUM), T("700", 64, AMBER, BOLD, DISPLAY)).arrange(DOWN, buff=0.1)
        ans.move_to([4.15, -1.65, 0])
        box = SurroundingRectangle(ans, color=AMBER, buff=0.22, corner_radius=0.14, stroke_width=2.5)
        self.play(TransformFromCopy(sum_a[4], ans[1]), FadeIn(ans[0]), Create(box), run_time=1.0)
        self.play(self.camera.frame.animate.scale(0.96).shift(RIGHT * 0.2), run_time=1.6, rate_func=smooth)

        # vary k
        self.beat("p11")
        self.play(FadeOut(VGroup(ra, sum_a, tagA, rb, sum_b, tagB, strike, ans, box, ledger_head)),
                  self.camera.frame.animate.scale(1 / 0.96).shift(LEFT * 0.2), run_time=0.6)
        k_head = T("SAME MAP, DIFFERENT k", 18, MUTED, BOLD).move_to(head)
        rows_k = VGroup()
        for kk, res, col, why in [(0, "−1", CORAL, "no direct 0→3"), (1, "700", AMBER, "0→1→3"), (2, "400", VIOLET, "0→1→2→3")]:
            rr = VGroup(M(f"k = {kk}", 30, INK), T(res, 40, col, BOLD, DISPLAY), T(why, 22, MUTED, MEDIUM)).arrange(RIGHT, buff=0.4)
            rows_k.add(rr)
        rows_k.arrange(DOWN, buff=0.45, aligned_edge=LEFT).move_to([4.15, 0.6, 0])
        for rr in rows_k:
            rr[0].move_to([0, rr.get_y(), 0]).align_to([1.7, 0, 0], LEFT)
            rr[1].move_to([4.0, rr.get_y(), 0])
            rr[2].next_to(rr[1], RIGHT, buff=0.35)
        self.play(FadeIn(k_head), run_time=0.3)
        # k = 0: is there a direct flight?
        self.play(FadeIn(rows_k[0][0]), run_time=0.3)
        ghost = DashedLine(fm.c(0), fm.c(3), dash_length=0.12, color=CORAL, buff=0.5)
        cross = T("✗", 40, CORAL, BOLD).move_to(ghost.get_center() + DOWN * 0.05)
        self.play(Create(ghost), run_time=0.7)
        self.play(FadeIn(cross, scale=1.5), FadeIn(rows_k[0][1:]), run_time=0.6)
        self.play(FadeOut(ghost), FadeOut(cross), FadeIn(rows_k[1]), run_time=0.6)
        self.play(FadeIn(rows_k[2]), *[fm.edges[e].animate.set_color(VIOLET).set_stroke(width=6) for e in [(1, 2), (2, 3)]],
                  fm.edges[(1, 3)].animate.set_color(EDGE).set_stroke(width=4), run_time=0.8)
        self.hold()

        # examples 2 and 3: a small triangle map
        self.beat("p12")
        self.play(FadeOut(VGroup(rows_k, k_head)), FadeOut(plane), *fm.reset_colors(),
                  FadeOut(start_tag), FadeOut(end_tag), run_time=0.6)
        tp = {0: np.array([2.3, -1.0, 0]), 1: np.array([4.15, 1.9, 0]), 2: np.array([6.0, -1.0, 0])}
        tnodes = {i: VGroup(Circle(radius=0.36, stroke_color=INK, stroke_width=3, fill_color=PANEL2, fill_opacity=1).move_to(p),
                            T(str(i), 30, INK, BOLD).move_to(p)) for i, p in tp.items()}
        tedges, tlabels = {}, {}
        for (u, v, w, side) in [(0, 1, 100, 1), (1, 2, 100, 1), (0, 2, 500, -1)]:
            a = Arrow(tp[u], tp[v], buff=0.42, stroke_width=4, color=EDGE, tip_length=0.2, max_tip_length_to_length_ratio=0.2)
            d = normalize(tp[v] - tp[u])
            perp = np.array([-d[1], d[0], 0]) * side
            tedges[(u, v)] = a
            tlabels[(u, v)] = T(str(w), 24, AMBER, MEDIUM).move_to((tp[u] + tp[v]) / 2 + perp * 0.32)
        ex_head = T("EXAMPLES 2 AND 3", 18, MUTED, BOLD).move_to(head)
        tri = VGroup(*tedges.values(), *tlabels.values(), *tnodes.values())
        self.play(FadeIn(ex_head), LaggedStart(*[GrowFromCenter(n) for n in tnodes.values()], lag_ratio=0.2),
                  LaggedStart(*[GrowArrow(a) for a in tedges.values()], lag_ratio=0.2),
                  FadeIn(VGroup(*tlabels.values())), run_time=1.2)
        tnodes[0][0].set_stroke(TEAL, 4)
        tnodes[2][0].set_stroke(AMBER, 4)
        self.play(*[tedges[e].animate.set_color(TEAL).set_stroke(width=6) for e in [(0, 1), (1, 2)]], run_time=0.8)
        r2 = VGroup(M("k = 1", 26, INK), T("200", 34, TEAL, BOLD, DISPLAY)).arrange(RIGHT, buff=0.3).move_to([4.15, -2.1, 0])
        self.play(FadeIn(r2, shift=UP * 0.1), run_time=0.5)
        self.hold()
        self.beat("p13")
        self.play(*[tedges[e].animate.set_color(EDGE).set_stroke(width=4) for e in [(0, 1), (1, 2)]],
                  tedges[(0, 2)].animate.set_color(AMBER).set_stroke(width=6), run_time=0.8)
        r3 = VGroup(M("k = 0", 26, INK), T("500", 34, AMBER, BOLD, DISPLAY)).arrange(RIGHT, buff=0.3).move_to([4.15, -2.1, 0])
        self.play(ReplacementTransform(r2, r3), run_time=0.6)
        self.hold()

        # back home: the full map, centred, ready for chapter 2
        self.play(FadeOut(VGroup(tri, r3, ex_head)), FadeOut(panel), run_time=0.6)
        home = home_map()
        self.play(Transform(fm, home), run_time=1.0, rate_func=rate_functions.ease_in_out_cubic)
        self.close()


# ================================================================ 02 Brute force
class Brute(Base):
    chapter = 1

    def construct(self):
        fm = home_map()
        self.add(fm)
        self.chapter_card(2)
        self.play(fm.animate.scale(0.62).move_to([-4.3, 0.6, 0]), run_time=1.0, rate_func=rate_functions.ease_in_out_cubic)

        # the recursion tree
        self.beat("b1")
        X0 = 2.0
        lv = [2.6, 1.15, -0.3, -1.75]
        spec = {  # id: (city, cost, level, x, parent)
            "r": (0, 0, 0, X0, None),
            "a": (1, 100, 1, X0, "r"),
            "b": (2, 200, 2, X0 - 1.9, "a"),
            "c": (3, 700, 2, X0 + 1.9, "a"),
            "d": (0, 300, 3, X0 - 3.0, "b"),
            "e": (3, 400, 3, X0 - 0.8, "b"),
        }
        tn, tl, tc = {}, {}, {}
        for key, (city, cost, L, x, par) in spec.items():
            p = np.array([x, lv[L], 0])
            node = VGroup(Circle(radius=0.32, stroke_color=INK, stroke_width=2.5, fill_color=PANEL, fill_opacity=1).move_to(p),
                          T(str(city), 26, INK, BOLD).move_to(p))
            tn[key] = node
            tc[key] = T(str(cost), 20, AMBER, MEDIUM).next_to(node, RIGHT, buff=0.12)
            if par:
                tl[key] = Line(np.array([spec[par][3], lv[spec[par][2]], 0]), p, buff=0.34, stroke_color=EDGE, stroke_width=3)
        depth_labels = VGroup(*[T(f"{i} flight{'s' if i != 1 else ''}", 18, MUTED, MEDIUM).move_to([6.3, lv[i], 0]) for i in range(4)])
        self.play(GrowFromCenter(tn["r"]), FadeIn(tc["r"]), FadeIn(depth_labels[0]), ripple(fm.nodes[0], TEAL), run_time=0.7)
        for lvl_keys, edges_lit in [(["a"], [(0, 1)]), (["b", "c"], [(1, 2), (1, 3)]), (["d", "e"], [(2, 0), (2, 3)])]:
            L = spec[lvl_keys[0]][2]
            self.play(*[Create(tl[k]) for k in lvl_keys], *[GrowFromCenter(tn[k]) for k in lvl_keys],
                      *[FadeIn(tc[k]) for k in lvl_keys], FadeIn(depth_labels[L]),
                      *[ShowPassingFlash(fm.edges[e].copy().set_stroke(AMBER, 8), time_width=0.7) for e in edges_lit],
                      run_time=0.8)

        # the depth cut
        self.beat("b2")
        cut = DashedLine([-0.9, (lv[2] + lv[3]) / 2, 0], [6.9, (lv[2] + lv[3]) / 2, 0], color=CORAL, stroke_width=3, dash_length=0.15)
        cut_lab = T("k + 1 = 2 flights", 22, CORAL, BOLD).next_to(cut, UP, buff=0.08).align_to(cut, RIGHT)
        self.play(Create(cut), FadeIn(cut_lab), run_time=0.9)
        self.play(*[m.animate.set_opacity(0.18) for k in ["d", "e"] for m in [tn[k], tc[k], tl[k]]],
                  depth_labels[3].animate.set_opacity(0.25), run_time=0.8)
        self.hold()

        # the candidate
        self.beat("b3")
        self.play(tn["c"][0].animate.set_stroke(AMBER, 5), Flash(tn["c"], color=AMBER, flash_radius=0.5), run_time=0.8)
        best = VGroup(T("min", 26, MUTED, MEDIUM), T("700", 44, AMBER, BOLD, DISPLAY)).arrange(RIGHT, buff=0.2)
        best.next_to(tn["c"], DOWN, buff=0.55)
        self.play(TransformFromCopy(tc["c"], best[1]), FadeIn(best[0]), run_time=0.9)
        self.hold()

        # the blow-up
        self.beat("b4")
        tree = VGroup(*tn.values(), *tl.values(), *tc.values(), depth_labels, cut, cut_lab, best)
        self.play(FadeOut(tree, shift=UP * 0.3), fm.animate.set_opacity(0.25), run_time=0.6)
        B, D = 3, 4
        levels, lines_by_level = [[np.array([2.4, 2.7, 0])]], []
        spread = [0, 3.0, 1.0, 0.33, 0.11]
        for d in range(1, D + 1):
            nxt, ls = [], VGroup()
            for p in levels[-1]:
                for b in range(B):
                    q = p + np.array([(b - 1) * spread[d], -1.15, 0])
                    nxt.append(q)
                    ls.add(Line(p, q, stroke_color=EDGE if d < 3 else DIM, stroke_width=max(1, 3.2 - d * 0.6)))
            levels.append(nxt)
            lines_by_level.append(ls)
        dots_by_level = [VGroup(*[Dot(p, radius=max(0.03, 0.13 - d * 0.03), color=AMBER if d == D else INK) for p in lv_pts])
                         for d, lv_pts in enumerate(levels)]
        counter = VGroup(T("paths", 26, MUTED, MEDIUM), T("1", 44, INK, BOLD, DISPLAY)).arrange(RIGHT, buff=0.25).move_to([-5.0, -1.9, 0])
        self.play(FadeIn(dots_by_level[0]), FadeIn(counter), run_time=0.4)
        for d in range(1, D + 1):
            newc = T(str(B ** d), 44, AMBER if d == D else INK, BOLD, DISPLAY).move_to(counter[1]).align_to(counter[1], LEFT)
            self.play(Create(lines_by_level[d - 1], lag_ratio=0.02), FadeIn(dots_by_level[d], lag_ratio=0.02),
                      Transform(counter[1], newc), run_time=0.75)
        formula = sup("n", "k+1", 64, AMBER, BOLD).move_to([-4.9, -0.9, 0])
        self.play(FadeIn(formula, shift=UP * 0.2), run_time=0.6)
        self.hold()

        # complexity
        self.beat("b5")
        t_line = VGroup(T("time", 28, MUTED, MEDIUM), sup("O(n", "k+1", 52, INK, BOLD, ")")).arrange(RIGHT, buff=0.35)
        s_line = VGroup(T("space", 28, MUTED, MEDIUM), T("O(k)", 52, INK, BOLD)).arrange(RIGHT, buff=0.35)
        cx = VGroup(t_line, s_line).arrange(DOWN, buff=0.35, aligned_edge=LEFT).move_to([-4.6, -1.35, 0])
        self.play(ReplacementTransform(formula, t_line[1]), FadeIn(t_line[0]), FadeOut(counter), run_time=0.9)
        self.play(FadeIn(s_line, shift=UP * 0.15), run_time=0.6)
        self.hold()

        self.beat("b6")
        big = VGroup(T("n = 100, k = 10", 30, MUTED, MEDIUM), sup("10", "22", 96, CORAL, BOLD), T("paths", 30, MUTED, MEDIUM))
        big.arrange(DOWN, buff=0.25).move_to([1.6, 0.4, 0])
        tree_all = VGroup(*dots_by_level, *lines_by_level)
        self.play(tree_all.animate.set_opacity(0.15), FadeIn(big[0]), run_time=0.6)
        self.play(FadeIn(big[1], scale=0.6), FadeIn(big[2]), self.camera.frame.animate.scale(0.94).move_to([0.5, 0.2, 0]), run_time=1.2)
        self.hold()

        self.play(FadeOut(VGroup(tree_all, big, cx)), self.camera.frame.animate.scale(1 / 0.94).move_to(ORIGIN),
                  run_time=0.7)
        self.play(Transform(fm, home_map()), run_time=1.0, rate_func=rate_functions.ease_in_out_cubic)
        self.close()


# ================================================================ 03 Intuition
class Intuition(Base):
    chapter = 2

    def construct(self):
        fm = home_map()
        self.add(fm)
        self.chapter_card(3)

        # Q1
        self.beat("q1")
        card = self.question_card(1, "The limit counts stops. Is there something simpler to count?")
        self.hold()
        self.think(2.6)
        self.play(FadeOut(card), run_time=0.5)

        self.beat("a1")
        plane = make_plane(INK, 0.9).move_to(fm.c(0))
        self.play(FadeIn(plane, scale=0.5), run_time=0.3)
        badges = VGroup()

        def flight_badge(i):
            e = [(0, 1), (1, 3)][i]
            b = VGroup(Circle(radius=0.22, color=TEAL, fill_color=BG, fill_opacity=1, stroke_width=2.5),
                       T(str(i + 1), 20, TEAL, BOLD))
            mid = fm.edges[e].get_center()
            d = normalize(fm.c(e[1]) - fm.c(e[0]))
            b.move_to(mid - np.array([-d[1], d[0], 0]) * 0.45)
            badges.add(b)
            return [GrowFromCenter(b)]
        self.fly(fm, plane, [0, 1, 3], TEAL, 0.9, extra=flight_badge)
        stop = DashedVMobject(Circle(radius=0.62, color=CORAL, stroke_width=3), num_dashes=24).move_to(fm.c(1))
        self.play(Create(stop), run_time=0.6)
        eq1 = VGroup(T("1 stop", 34, CORAL, BOLD), T("=", 34, MUTED), T("2 flights", 34, TEAL, BOLD)).arrange(RIGHT, buff=0.3)
        eq1.move_to(DOWN * 2.45)
        self.play(FadeIn(eq1, shift=UP * 0.15), run_time=0.6)
        eq2 = VGroup(T("≤ k stops", 40, CORAL, BOLD), T("⇔", 40, MUTED), T("≤ k + 1 flights", 40, TEAL, BOLD)).arrange(RIGHT, buff=0.35)
        eq2.move_to(DOWN * 2.45)
        self.play(ReplacementTransform(eq1, eq2), run_time=1.0)
        self.hold()
        self.play(FadeOut(VGroup(eq2, stop, badges, plane)), *fm.reset_colors(), run_time=0.6)

        # Q2
        self.beat("q2")
        card = self.question_card(2, "You know the cheapest cost to every city with ≤ 1 flight. How do you get it for ≤ 2?")
        self.hold()
        self.think(3.0)
        self.play(FadeOut(card), run_time=0.5)

        # rows layout: map left, rows right
        self.beat("a2")
        self.play(fm.animate.scale(0.66).move_to([-3.95, 0.25, 0]), run_time=0.9, rate_func=rate_functions.ease_in_out_cubic)
        rule = VGroup(M("cost[u] + price < cost[v]", 30, INK), T("→", 30, MUTED), T("improve v", 30, TEAL, BOLD)).arrange(RIGHT, buff=0.25)
        rule.scale_to_fit_width(6.2).move_to([3.3, 2.75, 0])
        rule[0][0:7].set_color(TEAL)
        rule[0][8:13].set_color(AMBER)
        self.play(FadeIn(rule, shift=DOWN * 0.15), run_time=0.7)
        # demonstrate on one edge: 1 -> 3
        self.play(ShowPassingFlash(fm.edges[(1, 3)].copy().set_stroke(AMBER, 10), time_width=0.7),
                  ripple(fm.nodes[3], TEAL), run_time=1.0)
        self.hold()

        self.beat("a3")
        hdr = VGroup(*[T(f"city {i}", 18, MUTED, MEDIUM) for i in range(4)])
        r0 = Row([0, INF, INF, INF], "≤ 0 flights").move_to([3.05, 1.55, 0])
        for h, c in zip(hdr, r0.cells):
            h.next_to(c, UP, buff=0.14)
        self.play(FadeIn(hdr), FadeIn(r0, shift=UP * 0.15), run_time=0.7)
        rows = [r0]
        state = [0, INF, INF, INF]
        for rnd in (1, 2):
            prev = rows[-1]
            r = prev.copy()
            r.label.become(T(f"≤ {rnd} flight{'s' if rnd > 1 else ''}", 22, MUTED, MEDIUM).move_to(prev.label).align_to(prev.label, RIGHT))
            for cc in r.cells:
                cc.set_stroke(DIM, 2)
            for vv, sv in zip(r.vals, state):
                vv.set_color(INK if sv < INF else MUTED)
            self.play(r.animate.shift(DOWN * 1.2), run_time=0.6)
            rows.append(r)
            new = list(state)
            for (u, v, w) in EDGES:
                if state[u] < INF and state[u] + w < new[v]:
                    new[v] = state[u] + w
                    arc = CurvedArrow(prev.cells[u].get_bottom() + DOWN * 0.02, r.cells[v].get_top() + UP * 0.02,
                                      angle=-PI / 4 if v > u else PI / 4, color=AMBER, stroke_width=3, tip_length=0.15)
                    plus = T(f"+{w}", 20, AMBER, BOLD).next_to(arc, UP if v > u else DOWN, buff=0.02).shift(RIGHT * 0.2)
                    self.play(ShowPassingFlash(fm.edges[(u, v)].copy().set_stroke(AMBER, 10), time_width=0.8),
                              Create(arc), FadeIn(plus), run_time=0.6)
                    self.play(*r.upd(v, new[v], TEAL), FadeOut(arc), FadeOut(plus), run_time=0.5)
                else:
                    self.play(ShowPassingFlash(fm.edges[(u, v)].copy().set_stroke(DIM, 8), time_width=0.8), run_time=0.22)
            state = new
        self.hold()

        self.beat("a4")
        brace = Brace(VGroup(*[rr.label for rr in rows]), LEFT, color=MUTED)
        btxt = T("row i", 22, MUTED, MEDIUM).next_to(brace, LEFT, buff=0.1)
        self.play(GrowFromCenter(brace), FadeIn(btxt), run_time=0.6)
        target = rows[2].cells[3]
        self.play(target.animate.set_stroke(AMBER, 4), rows[2].vals[3].animate.set_color(AMBER),
                  Flash(target, color=AMBER, flash_radius=0.6), ripple(fm.nodes[3], AMBER),
                  self.camera.frame.animate.scale(0.97).move_to([0.1, 0.0, 0]), run_time=1.1)
        k_note = T("k = 1  →  row 2", 24, AMBER, BOLD).next_to(rows[2], DOWN, buff=0.3).align_to(rows[2].cells, RIGHT)
        self.play(FadeIn(k_note, shift=UP * 0.1), run_time=0.5)
        self.hold()

        # Q3
        self.beat("q3")
        self.play(self.camera.frame.animate.scale(1 / 0.97).move_to(ORIGIN), run_time=0.6)
        card = self.question_card(3, "Why keep two rows? Why not update one row in place?")
        self.hold()
        self.think(2.6)
        self.play(FadeOut(card), FadeOut(VGroup(brace, btxt, k_note, rows[1], rows[2], rule)), run_time=0.6)

        self.beat("a5")
        one = Row([0, INF, INF, INF], "one row").move_to(r0)
        self.play(FadeOut(r0), FadeIn(one), run_time=0.4)
        pass_lab = T("pass 1, updating in place", 24, CORAL, BOLD).move_to([3.05, 2.75, 0])
        self.play(FadeIn(pass_lab), run_time=0.4)
        plane = make_plane(INK, 0.6).move_to(fm.c(0))
        self.add(plane)
        cur = [0, INF, INF, INF]
        chain = [(0, 1, 100), (1, 2, 100), (2, 3, 200)]
        chain_lbls = VGroup()
        for j, (u, v, w) in enumerate(chain):
            cur[v] = cur[u] + w
            step = VGroup(M(f"{u}→{v}", 26, INK), T(f"reads {val(cur[u])}", 22, MUTED, MEDIUM),
                          T(f"sets {cur[v]}", 22, CORAL, BOLD)).arrange(RIGHT, buff=0.3)
            step.move_to([3.05, 0.35 - j * 0.62, 0])
            chain_lbls.add(step)
            self.fly(fm, plane, [u, v], CORAL, 0.75, extra=lambda i, s=step: [FadeIn(s, shift=RIGHT * 0.15)])
            self.play(*one.upd(v, cur[v], CORAL), run_time=0.45)
        self.play(self.camera.frame.animate.scale(0.96).move_to([0.2, 0.25, 0]), run_time=0.9)
        self.hold()

        self.beat("a6")
        boom = T("3 flights in 1 pass", 30, CORAL, BOLD).next_to(chain_lbls, DOWN, buff=0.35)
        self.play(FadeIn(boom, scale=1.2), Flash(one.cells[3], color=CORAL, flash_radius=0.6), run_time=0.8)
        self.play(self.camera.frame.animate.scale(1 / 0.96).move_to(ORIGIN),
                  FadeOut(VGroup(chain_lbls, boom, pass_lab, plane)), *fm.reset_colors(), run_time=0.7)
        old = Row([0, INF, INF, INF], "old").move_to([3.05, 1.2, 0])
        newr = Row([0, INF, INF, INF], "new").move_to([3.05, -0.5, 0])
        self.play(ReplacementTransform(one, old), FadeIn(newr, shift=DOWN * 0.2), run_time=0.7)
        rd = T("read", 22, TEAL, BOLD).next_to(old, UP, buff=0.12).align_to(old.cells, RIGHT)
        wr = T("write", 22, AMBER, BOLD).next_to(newr, DOWN, buff=0.12).align_to(newr.cells, RIGHT)
        arrows = VGroup(*[Arrow(old.cells[i].get_bottom(), newr.cells[i].get_top(), buff=0.08, color=DIM,
                                stroke_width=3, tip_length=0.15) for i in range(4)])
        self.play(FadeIn(rd), FadeIn(wr), LaggedStart(*[GrowArrow(a) for a in arrows], lag_ratio=0.15), run_time=0.9)
        self.play(ShowPassingFlash(fm.edges[(0, 1)].copy().set_stroke(TEAL, 10), time_width=0.8),
                  *newr.upd(1, 100, TEAL), run_time=0.8)
        self.hold()

        self.play(FadeOut(VGroup(old, newr, rd, wr, arrows, hdr)), run_time=0.5)
        self.play(Transform(fm, home_map()), run_time=1.0, rate_func=rate_functions.ease_in_out_cubic)
        self.close()


# ================================================================ 04 Approaches
class Approaches(Base):
    chapter = 3

    def construct(self):
        fm = home_map()
        self.add(fm)
        self.chapter_card(4)
        self.play(fm.animate.scale(0.25).move_to([5.95, 3.0, 0]), run_time=0.9, rate_func=rate_functions.ease_in_out_cubic)

        self.beat("c1")
        cols_x = [-6.6, -2.8, 0.75, 2.4]
        hdr = VGroup(*[T(h, 20, MUTED, BOLD).move_to([x, 2.15, 0], aligned_edge=LEFT)
                       for h, x in zip(["APPROACH", "TIME", "SPACE", "THE IDEA THAT GOT US HERE"], cols_x)])
        hline = Line([-6.75, 1.88, 0], [6.8, 1.88, 0], stroke_color=DIM, stroke_width=1.5)
        self.play(FadeIn(hdr, shift=DOWN * 0.1), Create(hline), run_time=0.7)
        self.hold()

        def time_mob(t):
            if t == "brute":
                return sup("O(n", "k+1", 34, INK, MEDIUM, ")")
            return T(t, 34, INK, MEDIUM)

        data = [
            ("c2", "Brute-force DFS", "brute", "O(k)", "try every path"),
            ("c3", "DFS + memo", "O(k·E)", "O(n·k)", "same (city, flights) repeats"),
            ("c4", "BFS by levels", "O(k·E)", "O(n+E)", "one level = one flight"),
            ("c5", "Dijkstra + stops", "O(E·k·log(E·k))", "O(n·k)", "greedy by cost, stops in state"),
            ("c6", "Bellman-Ford", "O(k·E)", "O(n)", "k+1 rounds, read old, write new"),
        ]
        rows = []
        for j, (key, name, t, s, idea) in enumerate(data):
            self.beat(key)
            y = 1.42 - j * 0.86
            r = VGroup(T(name, 31, INK, BOLD).move_to([cols_x[0], y, 0], aligned_edge=LEFT),
                       time_mob(t).move_to([cols_x[1], y, 0], aligned_edge=LEFT),
                       T(s, 32, INK, MEDIUM).move_to([cols_x[2], y, 0], aligned_edge=LEFT),
                       T(idea, 28, TEAL, MEDIUM).move_to([cols_x[3], y, 0], aligned_edge=LEFT))
            if r[1].width > 3.2:
                r[1].scale_to_fit_width(3.2).move_to([cols_x[1], y, 0], aligned_edge=LEFT)
            if r[3].width > 4.3:
                r[3].scale_to_fit_width(4.3).move_to([cols_x[3], y, 0], aligned_edge=LEFT)
            if j > 0:
                link = Arrow([cols_x[3] - 0.25, y + 0.7, 0], [cols_x[3] - 0.25, y + 0.16, 0], buff=0, color=DIM,
                             stroke_width=2.5, tip_length=0.12)
                self.play(GrowArrow(link), run_time=0.25)
            self.play(LaggedStart(*[FadeIn(m, shift=RIGHT * 0.25) for m in r], lag_ratio=0.18), run_time=1.0)
            if key == "c3":
                # the repeated subproblem, pointed at on the map
                self.play(ripple(fm.nodes[2], AMBER), run_time=0.8)
            rows.append(r)
            if key == "c6":
                hi = SurroundingRectangle(r, color=TEAL, buff=0.16, corner_radius=0.12, stroke_width=2.5)
                badge = T("INTERVIEW PICK", 16, BG, BOLD)
                pill = RoundedRectangle(corner_radius=0.14, width=badge.width + 0.3, height=0.32, fill_color=TEAL,
                                        fill_opacity=1, stroke_width=0).next_to(hi, DOWN, buff=0.1).align_to(hi, RIGHT)
                badge.move_to(pill)
                self.play(Create(hi), FadeIn(pill), FadeIn(badge), run_time=0.7)
                rows.append(VGroup(hi, pill, badge))
            self.hold()

        # plain Dijkstra trap
        self.beat("c7")
        table = VGroup(hdr, hline, *rows, *[m for m in self.mobjects if isinstance(m, Arrow) and m is not fm])
        self.play(FadeOut(table, shift=UP * 0.4), run_time=0.6)
        self.play(fm.animate.scale(1 / 0.25 * 0.8).move_to([-2.4, 0.2, 0]), run_time=0.9, rate_func=rate_functions.ease_in_out_cubic)
        pq_head = T("PRIORITY QUEUE  (cost, city)", 18, MUTED, BOLD).move_to([4.6, 2.8, 0])
        self.play(FadeIn(pq_head), run_time=0.3)
        tags = {}

        def cost_tag(city, cost, color=AMBER):
            t = T(str(cost), 24, color, BOLD)
            off = {0: DOWN, 1: UP, 2: DOWN, 3: DOWN}[city]
            return t.next_to(fm.nodes[city], off, buff=0.15)

        pops = [(0, 0, [(1, 100)]), (100, 1, [(2, 200), (3, 700)]), (200, 2, [(3, 400)])]
        slots = []
        for cst, city, pushes in pops:
            chip = VGroup(RoundedRectangle(corner_radius=0.1, width=1.7, height=0.5, fill_color=PANEL2, fill_opacity=1,
                                           stroke_color=DIM, stroke_width=1.5), M(f"({cst}, {city})", 22, INK))
            chip[1].move_to(chip[0])
            chip.move_to([4.6, 2.2, 0])
            settle = fm.ring(city).animate.set_stroke(TEAL, 5)
            new_tag = cost_tag(city, cst, TEAL)
            anims = [FadeIn(chip, shift=LEFT * 0.2), settle]
            if city in tags:
                anims.append(Transform(tags[city], new_tag))
            else:
                tags[city] = new_tag
                anims.append(FadeIn(new_tag))
            self.play(*anims, run_time=0.45)
            self.play(FadeOut(chip, shift=UP * 0.3), run_time=0.3)
            for (v, c2) in pushes:
                e = fm.edges[(city, v)]
                t2 = cost_tag(v, c2)
                anims = [ShowPassingFlash(e.copy().set_stroke(AMBER, 10), time_width=0.8)]
                if v in tags:
                    anims.append(Transform(tags[v], t2))
                else:
                    tags[v] = t2
                    anims.append(FadeIn(t2))
                self.play(*anims, run_time=0.45)
        self.hold()

        self.beat("c8")
        chip = VGroup(RoundedRectangle(corner_radius=0.1, width=1.7, height=0.5, fill_color=PANEL2, fill_opacity=1,
                                       stroke_color=DIM, stroke_width=1.5), M("(400, 3)", 22, INK))
        chip[1].move_to(chip[0])
        chip.move_to([4.6, 2.2, 0])
        self.play(FadeIn(chip, shift=LEFT * 0.2), run_time=0.35)
        self.play(fm.ring(3).animate.set_stroke(TEAL, 5), tags[3].animate.set_color(TEAL), FadeOut(chip, shift=UP * 0.3),
                  run_time=0.5)
        for e in [(0, 1), (1, 2), (2, 3)]:
            fm.edges[e].set_color(CORAL).set_stroke(width=6)
        self.play(*[ShowPassingFlash(fm.edges[e].copy().set_stroke(CORAL, 10), time_width=0.7) for e in [(0, 1), (1, 2), (2, 3)]],
                  run_time=0.8)
        verdict = VGroup(T("returns 400", 34, CORAL, BOLD), T("via 1 and 2: 2 stops > k = 1", 26, INK, MEDIUM),
                         T("correct answer: 700", 26, AMBER, BOLD)).arrange(DOWN, buff=0.22, aligned_edge=LEFT).move_to([4.6, 0.6, 0])
        self.play(LaggedStart(*[FadeIn(v, shift=RIGHT * 0.2) for v in verdict], lag_ratio=0.35),
                  self.camera.frame.animate.scale(0.95).move_to([0.6, 0.3, 0]), run_time=1.6)
        self.hold()

        self.play(FadeOut(VGroup(verdict, pq_head, *tags.values())), self.camera.frame.animate.scale(1 / 0.95).move_to(ORIGIN),
                  run_time=0.6)
        self.play(Transform(fm, home_map()), run_time=1.0, rate_func=rate_functions.ease_in_out_cubic)
        self.close()


# ================================================================ 05 Code and dry run
CPP = """int findCheapestPrice(int n, vector<vector<int>>& flights,
                      int src, int dst, int k) {
    const int INF = 1e9;
    vector<int> dist(n, INF);
    dist[src] = 0;
    for (int round = 0; round <= k; ++round) { // k+1 flights
        vector<int> next = dist;     // read old, write new
        for (auto& f : flights) {
            int u = f[0], v = f[1], w = f[2];
            if (dist[u] != INF && dist[u] + w < next[v])
                next[v] = dist[u] + w;
        }
        dist = next;
    }
    return dist[dst] == INF ? -1 : dist[dst];
}"""


class DryRun(Base):
    chapter = 4

    def construct(self):
        fm = home_map()
        self.add(fm)
        self.chapter_card(5)
        code = Code(code_string=CPP, language="cpp", formatter_style="one-dark", background="rectangle",
                                  add_line_numbers=True,
                                  paragraph_config={"font": MONO, "font_size": 20, "line_spacing": 0.9},
                                  background_config={"fill_color": PANEL, "stroke_color": DIM, "stroke_width": 1.5,
                                                     "corner_radius": 0.2, "buff": 0.25})
        code.scale_to_fit_width(8.4).move_to([-2.75, 0.3, 0])
        lines = code.code_lines
        self.play(fm.animate.scale(0.5).move_to([4.45, 1.6, 0]), FadeIn(code, shift=RIGHT * 0.4),
                  run_time=1.1, rate_func=rate_functions.ease_in_out_cubic)
        bg = code[0]
        hl = RoundedRectangle(corner_radius=0.06, width=bg.width - 0.2, height=0.3, stroke_color=AMBER, stroke_width=2,
                              fill_color=AMBER, fill_opacity=0.12)

        def at(*idx):
            g = VGroup(*[lines[i] for i in idx])
            return hl.animate.stretch_to_fit_height(g.height + 0.14).move_to([bg.get_center()[0], g.get_center()[1], 0])

        top = VGroup(lines[2], lines[3])
        hl.stretch_to_fit_height(top.height + 0.14).move_to([bg.get_center()[0], top.get_center()[1], 0])

        hdr = VGroup(*[T(f"{i}", 18, MUTED, MEDIUM) for i in range(4)])
        dist = Row([INF] * 4, "dist", cw=0.8, ch=0.6, size=26).move_to([4.45, -0.95, 0])
        nxt = Row([INF] * 4, "next", cw=0.8, ch=0.6, size=26).move_to([4.45, -1.8, 0])
        for h, c in zip(hdr, dist.cells):
            h.next_to(c, UP, buff=0.1)

        self.beat("d1")
        self.play(FadeIn(hl), FadeIn(dist), FadeIn(hdr), run_time=0.7)
        self.play(at(4), run_time=0.4)
        self.play(*dist.upd(0, 0, TEAL), fm.ring(0).animate.set_stroke(TEAL, 4), run_time=0.6)
        self.hold()

        self.beat("d2")
        rnd = VGroup(T("round", 22, MUTED, MEDIUM), T("0", 30, AMBER, BOLD)).arrange(RIGHT, buff=0.15).move_to([0, -2.45, 0]).align_to([2.4, 0, 0], LEFT)
        kk = T("k = 1: rounds 0, 1", 22, MUTED, MEDIUM).next_to(rnd, RIGHT, buff=0.4)
        self.play(at(5), FadeIn(rnd), FadeIn(kk), run_time=0.6)
        self.play(at(6), run_time=0.4)
        self.play(TransformFromCopy(dist, nxt), run_time=0.8)
        self.hold()

        def relax(state, nstate, rt=0.55, skip_rt=0.4):
            for (u, v, w) in EDGES:
                e = fm.edges[(u, v)]
                if state[u] >= INF:
                    lab = T("skip", 18, MUTED, BOLD).move_to(e.get_center())
                    self.play(at(9), ShowPassingFlash(e.copy().set_stroke(DIM, 9), time_width=0.8), FadeIn(lab), run_time=skip_rt)
                    self.remove(lab)
                elif state[u] + w < nstate[v]:
                    nstate[v] = state[u] + w
                    self.play(at(9), ShowPassingFlash(e.copy().set_stroke(AMBER, 10), time_width=0.8),
                              Indicate(dist.cells[u], color=TEAL), run_time=rt)
                    self.play(at(10), *nxt.upd(v, nstate[v], AMBER), run_time=rt)
                else:
                    self.play(at(9), ShowPassingFlash(e.copy().set_stroke(MUTED, 9), time_width=0.8),
                              Indicate(dist.cells[u], color=MUTED), run_time=skip_rt)

        # round 0
        self.beat("d3")
        state = [0, INF, INF, INF]
        nstate = list(state)
        self.play(at(7), run_time=0.3)
        relax(state, nstate)
        self.hold()

        self.beat("d4")
        self.play(at(12), run_time=0.3)
        newdist = Row(nstate, "dist", cw=0.8, ch=0.6, size=26).move_to(dist)
        self.play(Transform(dist, newdist), run_time=0.8)
        state = list(nstate)
        self.hold()

        # round 1
        self.beat("d5")
        self.play(at(5), Transform(rnd[1], T("1", 30, AMBER, BOLD).move_to(rnd[1])), run_time=0.5)
        nxt2 = Row(state, "next", cw=0.8, ch=0.6, size=26).move_to(nxt)
        self.play(at(6), Transform(nxt, nxt2), run_time=0.5)
        nstate = list(state)
        self.play(self.camera.frame.animate.scale(0.985), run_time=0.5)
        relax(state, nstate, rt=0.5)
        # make the skip of 2 -> 3 explicit
        note = T("2→3: old dist[2] = ∞", 20, CORAL, BOLD).move_to(kk).align_to(kk, LEFT)
        self.play(FadeOut(kk), FadeIn(note, shift=UP * 0.1), Indicate(dist.cells[2], color=CORAL), run_time=0.8)
        self.hold()

        self.beat("d6")
        self.play(at(12), FadeOut(note), run_time=0.4)
        kk.set_opacity(0)
        newdist = Row(nstate, "dist", cw=0.8, ch=0.6, size=26).move_to(dist)
        self.play(Transform(dist, newdist), run_time=0.8)
        self.play(at(14), dist.cells[3].animate.set_stroke(AMBER, 4), run_time=0.5)
        ans = T("700", 96, AMBER, BOLD, DISPLAY).move_to([4.45, -0.25, 0])
        self.play(FadeOut(VGroup(nxt, rnd, kk)), dist.animate.shift(DOWN * 1.0), hdr.animate.shift(DOWN * 1.0),
                  run_time=0.5)
        self.play(TransformFromCopy(dist.vals[3], ans), Flash(ans, color=AMBER, flash_radius=1.0),
                  *[fm.edges[e].animate.set_color(AMBER).set_stroke(width=6) for e in [(0, 1), (1, 3)]], run_time=1.0)
        self.hold()

        # closing card
        self.beat("d7")
        self.play(FadeOut(VGroup(code, hl, dist, hdr, ans)), self.camera.frame.animate.scale(1 / 0.985).move_to(ORIGIN),
                  fm.animate.scale(1 / 0.5 * 0.7).move_to([0, 1.25, 0]), run_time=1.0, rate_func=rate_functions.ease_in_out_cubic)
        cx = VGroup(VGroup(T("time", 26, MUTED, MEDIUM), T("O(k·E)", 44, INK, BOLD)).arrange(RIGHT, buff=0.3),
                    VGroup(T("space", 26, MUTED, MEDIUM), T("O(n)", 44, INK, BOLD)).arrange(RIGHT, buff=0.3)).arrange(RIGHT, buff=1.2)
        cx.move_to(DOWN * 1.35)
        mot = VGroup(T("k stops = k + 1 flights", 34, TEAL, BOLD), T("·", 34, MUTED), T("read old, write new", 34, AMBER, BOLD)).arrange(RIGHT, buff=0.35)
        mot.move_to(DOWN * 2.3)
        self.play(LaggedStart(FadeIn(cx, shift=UP * 0.15), FadeIn(mot, shift=UP * 0.15), lag_ratio=0.4), run_time=1.4)
        self.play(self.camera.frame.animate.scale(0.97), run_time=2.0, rate_func=smooth)
        self.hold(0.6)
        self.close()
        self.play(FadeOut(VGroup(cx, mot, fm, self.tag)), run_time=1.0)
        self.wait(0.4)

