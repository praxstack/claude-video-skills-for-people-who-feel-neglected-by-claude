"""The film: one FilmScene per chapter. THIS is the file a new film replaces; kit/ stays.

This demo implements examples/mini/script.json (LeetCode 787 in one minute, 14 lines) end to end, so every kit
piece is shown in use: title card, chapter cards, captions, the flight graph as the persistent subject, the input
decoder, the travelling plane, comic bursts, question cards with countdown rings, DP rows, the complexity ladder,
the code panel with an active line, and camera push-ins.

Rules that keep the film in sync and continuous:
  * Every moment is keyed to a line: self.beat("p3"), self.until(L["p4"].said("seven hundred")),
    self.play_until(L["a1"].voiceEnd, ...). run_time= is only for how long a motion takes, never for when.
  * Each scene starts in the HOME pose (graph centred, nothing lit) and ends there, so the cut between two
    separately rendered segments is invisible under the chapter card. pose() moves the graph to a layout.
  * Unpack animation lists into self.play(*a, *b); never wrap sub-mobject animations in AnimationGroup.

Render one segment as a draft:  ../.venv/bin/manim render -ql scenes.py Problem
Render the film:                 python3 <skill>/scripts/render_manim.py --project ..
"""
import numpy as np
from manim import *  # noqa: F401,F403

from kit import *  # noqa: F401,F403

# ---------------------------------------------------------------------------- the subject's data (from the brief)
N = 4
FLIGHTS = [[0, 1, 100], [1, 2, 100], [2, 0, 100], [1, 3, 600], [2, 3, 200]]
POS = {0: (-3.5, 0.0), 1: (0.0, 1.9), 2: (0.0, -1.9), 3: (3.5, 0.0)}      # layout from data (scene units)
SIDE = {(2, 3): -1}                                                       # weight label on the other side
HOME = dict(center=(0.0, 0.35), scale=0.92)                               # every scene starts and ends here

# The compiled solution from the brief, re-wrapped to fit the panel (one comment moved to its own line).
CPP = """int findCheapestPrice(int n, vector<vector<int>>& flights,
                      int src, int dst, int k) {
    const int INF = 1e9;
    vector<int> dist(n, INF);
    dist[src] = 0;
    // k stops = k+1 flights
    for (int round = 0; round <= k; ++round) {
        vector<int> next = dist;    // read old, write new
        for (auto& f : flights) {
            int u = f[0], v = f[1], w = f[2];
            if (dist[u] != INF && dist[u] + w < next[v])
                next[v] = dist[u] + w;
        }
        dist = next;
    }
    return dist[dst] == INF ? -1 : dist[dst];
}"""


def flight_map(hidden=False):
    g = WGraph(list(range(N)), [tuple(f) for f in FLIGHTS], pos=POS, label_side=SIDE)
    g.scale(HOME["scale"]).move_to([*HOME["center"], 0])
    return g.hide() if hidden else g


def pose(g, center, scale):
    """Animation moving the graph to a layout given as absolute centre and scale (relative to its built size).
    A group .animate: play it alongside other mobjects' animations, never alongside the graph's own member
    animations (light, mark, reset), which it would undo. For rest + move use g.settle(center, scale)."""
    return g.animate.scale(scale / g.scale_factor() * 1.0).move_to([*center, 0])


def back_home(scene, g, extra=(), by=None, run_time=0.5):
    """Clear marks and lit edges, fade `extra`, and return the graph to HOME so the next segment starts here.
    g.settle() rests and moves in one target: never put g.reset() and g.animate... in one play()."""
    by = by if by is not None else scene.t1
    anims = g.settle(center=HOME["center"], scale=HOME["scale"])
    anims += [FadeOut(m) for m in extra]
    for n in g.nodes.values():
        if hasattr(n, "tag"):
            anims.append(FadeOut(n.tag))
            del n.tag
    anims.append(scene.home())
    scene.until(by - run_time - 0.05)
    scene.play(*anims, run_time=run_time, rate_func=rate_functions.ease_in_out_cubic)


# ============================================================================ 0. intro
class Intro(FilmScene):
    chapters = [0]

    def film(self):
        hero = title_block("Cheapest Flights", "Within K Stops", "LEETCODE 787  ·  GRAPHS")
        hero.move_to(UP * 0.35)
        hero.glow.move_to(hero.line2)
        arc = ArcBetweenPoints([-8.2, -2.75, 0], [8.2, -1.55, 0], angle=-PI / 9)   # passes under the title
        trail = DashedVMobject(arc.copy().set_stroke(AMBER, 3), num_dashes=70)
        plane = Token(scale=1.15)
        plane.move_to(arc.get_start())

        def ride(m, a):
            p = arc.point_from_proportion(min(a, 0.999))
            q = arc.point_from_proportion(min(a + 0.002, 1.0))
            m.move_to(p)
            m.face(angle_of_vector(q - p))

        i1 = L["i1"]
        self.play(FadeIn(hero[0], shift=RIGHT * 0.3), FadeIn(hero.line1, shift=UP * 0.25),
                  FadeIn(hero.line2, shift=UP * 0.25), FadeIn(hero.glow),
                  run_time=0.6, rate_func=rate_functions.ease_out_cubic)
        self.add(plane)
        self.play_until(i1.voiceEnd, UpdateFromAlphaFunc(plane, ride), Create(trail),
                        self.cam(UP * 0.2, zoom=1.06), rate_func=rate_functions.ease_in_out_sine)
        # the title flies past the camera; chapter 1 opens on an empty, lit stage
        self.play_until(self.t1, hero.animate.scale(2.4).set_opacity(0), FadeOut(hero.glow), FadeOut(trail),
                        FadeOut(plane), self.home(), rate_func=rate_functions.ease_in_cubic)


# ============================================================================ 1. the problem
class Problem(FilmScene):
    chapters = [1]

    def film(self):
        g = flight_map(hidden=True)                       # the subject is born here: nodes first, edges from the input
        g.scale(0.82 / HOME["scale"]).move_to([-2.55, 0.25, 0])
        self.add(g)
        dec = InputDecoder("flights", FLIGHTS, per_row=1, size=32,
                           more=[("src = 0", CYAN), ("dst = 3", AMBER), ("k = 1", CORAL)])
        dec.move_to([3.85, 0.15, 0])
        self.chapter_card(also=lambda: [*g.appear_nodes(), *dec.write()])   # p1 is playing when the card is gone

        per = max(0.3, self.left(L["p2"].voiceAt - 0.1) / len(FLIGHTS))   # all five land before p2 speaks
        for i, (u, v, w) in enumerate(FLIGHTS):            # each entry flies into its edge
            dec.send(self, i, g, (u, v), run_time=per)

        p2 = L["p2"]
        self.until(p2.said("start"))
        self.play(*g.mark(0, CYAN, "START"), *dec.show_more(0), run_time=0.5)
        self.until(p2.said("end"))
        self.play(*g.mark(3, AMBER, "END"), *dec.show_more(1), run_time=0.5)

        p3 = self.beat("p3")
        ring = DashedVMobject(Circle(radius=0.62, color=CORAL, stroke_width=4), num_dashes=26).move_to(g.c(1))
        stop = T("a stop", 28, CORAL, "BOLD").next_to(ring, UP, buff=0.08)
        self.play(*dec.show_more(2), Create(ring), FadeIn(stop), run_time=0.6)
        self.until(p3.said("on the way"))
        self.play(ring.animate.move_to(g.c(2)), stop.animate.next_to(g.c(2) + DOWN * 0.62, DOWN, buff=0.08),
                  run_time=0.6, rate_func=rate_functions.ease_in_out_cubic)
        self.play(FadeOut(ring), FadeOut(stop), run_time=0.3)

        p4 = self.beat("p4")
        tok = Token()
        cost = VGroup(T("COST", 26, MUTED, "BOLD"), Mono("0", 40, AMBER, weight="BOLD")).arrange(RIGHT, buff=0.25)
        cost.move_to(g.c(0) + DOWN * 1.75 + RIGHT * 0.4)
        self.play(FadeIn(cost, shift=UP * 0.1), dec.animate.shift(RIGHT * 6), run_time=0.4,
                  rate_func=rate_functions.ease_in_cubic)
        sums = {0: 100, 1: 700}

        def tick(i, u, v):                                  # the running total rolls as each leg is flown
            new = Mono(str(sums[i]), 40, AMBER, weight="BOLD")
            out = roll(cost[1], new)
            cost.submobjects[1] = new
            return out

        fly(self, g, tok, [0, 1, 3], until=p4.said("seven hundred", 0.15), on_edge=tick)
        ok = T("1 stop ✓", 28, MINT, "BOLD").next_to(g.nodes[1], UP, buff=0.18)
        self.play(ripple(g.nodes[1].disc, MINT), FadeIn(ok, shift=UP * 0.1), run_time=0.5)
        self.until(p4.said("the answer"))
        b = burst("700!", size=80).move_to(g.c(3) + UP * 1.5 + RIGHT * 0.5)
        self.play(self.push(g, zoom=1.16, offset=(1.0, 0.25)), run_time=0.6)
        pop(self, b)
        back_home(self, g, extra=[b, tok, cost, dec, ok])


# ============================================================================ 2. brute force
class Brute(FilmScene):
    chapters = [2]

    def film(self):
        g = flight_map()
        self.add(g)
        self.chapter_card(also=lambda: [pose(g, (-3.9, 0.3), 0.6)])
        b1 = L["b1"]
        # the recursion tree, grown level by level while the same edges fire on the map
        X, lv = 2.4, [2.3, 1.0, -0.3, -1.6]
        spec = {"r": (0, 0, X, None), "a": (1, 1, X, "r"), "b": (2, 2, X - 1.7, "a"), "c": (3, 2, X + 1.7, "a"),
                "d": (0, 3, X - 2.6, "b"), "e": (3, 3, X - 0.8, "b")}
        nodes, links = {}, {}
        for k, (city, L_, x, par) in spec.items():
            p = np.array([x, lv[L_], 0])
            nodes[k] = VGroup(Circle(radius=0.3, stroke_color=INK, stroke_width=3, fill_color=PANEL_HI,
                                     fill_opacity=1).move_to(p), H(str(city), 28).move_to(p))
            if par:
                pp = np.array([spec[par][2], lv[spec[par][1]], 0])
                links[k] = Line(pp, p, buff=0.32, stroke_color=EDGE, stroke_width=3)
        steps = [(["r"], []), (["a"], [(0, 1)]), (["b", "c"], [(1, 2), (1, 3)]), (["d", "e"], [(2, 0), (2, 3)])]
        per = max(0.25, self.left(b1.said("exponential") - 0.1) / len(steps))   # the tree is grown when the word lands
        for keys, edges in steps:
            self.play(*[GrowFromCenter(nodes[k]) for k in keys], *[Create(links[k]) for k in keys if k in links],
                      *[g.fire(u, v, AMBER) for u, v in edges], run_time=per)
        o = Rich("O(n^(k+1))", 64, CORAL, "BOLD").move_to([X + 2.3, -1.5, 0])
        lab = T("time", 30, MUTED, "BOLD").next_to(o, UP, buff=0.12)
        self.until(b1.said("exponential"))
        bad, marks = reject(g, 2, 3)                       # 0 -> 1 -> 2 -> 3 has two stops: k = 1 rules it out
        cross = VGroup(Line(LEFT, RIGHT), Line(UP, DOWN)).rotate(PI / 4).scale(0.2).set_stroke(CORAL, 6)
        cross.move_to(nodes["e"]).set_z_index(Z["token"])
        self.play(FadeIn(o, scale=1.4, rate_func=rate_functions.ease_out_back), FadeIn(lab), *bad,
                  nodes["e"][0].animate.set_stroke(CORAL), Create(cross), run_time=0.45)
        tree = VGroup(*nodes.values(), *links.values(), o, lab, cross)
        back_home(self, g, extra=[tree, marks], run_time=0.4)


# ============================================================================ 3. intuition
class Intuition(FilmScene):
    chapters = [3]

    def film(self):
        g = flight_map()
        self.add(g)
        self.chapter_card(also=lambda: [pose(g, (0, -0.75), 0.74)])
        self.question("q1", 1)

        a1 = self.beat("a1")
        tok = Token(scale=0.85)
        badges = []

        def badge(i, u, v):
            d = g.edges[(u, v)].get_center()
            b = VGroup(Circle(radius=0.24, stroke_color=CYAN, stroke_width=3, fill_color=BG_DEEP, fill_opacity=1),
                       H(str(i + 1), 26, CYAN)).move_to(d + UP * 0.42)
            badges.append(b)
            return [FadeIn(b, scale=0.5)]

        fly(self, g, tok, [0, 1, 3], until=a1.at(0.55), color=CYAN, on_edge=badge)
        eq = Rich("≤ k stops  ⇔  ≤ k+1 flights", 44, INK, "BOLD").move_to([0, 2.45, 0])
        eq[0:7].set_color(CORAL)
        self.play(FadeIn(eq, shift=UP * 0.15), ripple(g.nodes[1].disc, CORAL), run_time=0.5)
        self.until(a1.end - 0.45)
        self.play(FadeOut(VGroup(eq, tok, *badges)), *g.reset(), run_time=0.4)

        # rows under the next question: the viewer can reason on them during the think pause
        old = ArrayRow([0, INF, INF, INF], label="old", header=["0", "1", "2", "3"], cell=0.82, size=32)
        new = ArrayRow([0, INF, INF, INF], label="new", cell=0.82, size=32)
        self.play(pose(g, (-3.6, -0.6), 0.6), run_time=0.4)
        VGroup(old, new).arrange(DOWN, buff=0.75).move_to([2.9, -0.65, 0])
        new.align_to(old, RIGHT)
        arrows = VGroup(*[Arrow(old.cells[i].get_bottom(), new.cells[i].get_top(), buff=0.06, stroke_width=3,
                                color=DIM, tip_length=0.14) for i in range(4)])
        self.play(*old.appear(), *new.appear(), run_time=0.5)
        self.question("q2", 2)

        a2 = self.beat("a2")
        self.play(LaggedStart(*[GrowArrow(a) for a in arrows], lag_ratio=0.12), run_time=0.5)
        self.play(g.fire(0, 1, AMBER), *old.focus(0, CYAN), run_time=0.5)
        self.play(*new.set(1, 100, AMBER), *g.light(0, 1, AMBER), run_time=0.5)
        note = T("one round = one more flight", 32, AMBER, "BOLD").next_to(new, DOWN, buff=0.3)
        self.play(FadeIn(note, shift=UP * 0.1), run_time=0.35)
        back_home(self, g, extra=[old, new, arrows, note], run_time=0.4)


# ============================================================================ 4. every approach
class Approaches(FilmScene):
    chapters = [4]

    def film(self):
        g = flight_map()
        self.add(g)
        lad = Ladder([("Brute-force DFS", "O(n^(k+1))", "O(k)", 1.0),
                      ("DFS + memo", "O(k·E)", "O(n·k)", 0.42),
                      ("Bellman-Ford", "O(k·E)", "O(n)", 0.3)]).hide()
        lad.move_to([-0.4, -0.55, 0])
        head = T("EVERY APPROACH  ·  CHEAPER AS YOU CLIMB", 28, MUTED, "BOLD").next_to(lad, UP, buff=0.55)
        head.align_to(lad, LEFT)
        self.chapter_card(also=lambda: [pose(g, (5.1, 2.2), 0.3), FadeIn(head), *lad.show_heads()])
        self.play(*lad.reveal(0), run_time=0.5)
        x1 = L["x1"]
        self.until(x1.said("memo"))
        self.play(*lad.reveal(1), run_time=0.6)
        self.play(ripple(g.nodes[2].disc, AMBER), run_time=0.5)
        x2 = self.beat("x2", 0.1)
        self.play(*lad.reveal(2), run_time=0.6)
        self.until(x2.said("rounds"))
        self.play(*[g.fire(u, v, CYAN, width=8) for u, v, _ in FLIGHTS], run_time=0.6)
        self.play(*[g.fire(u, v, CYAN, width=8) for u, v, _ in FLIGHTS], run_time=0.6)
        self.until(x2.said("order n space"))
        self.play(*lad.pick(2), self.push(lad.rungs[2], zoom=1.12, offset=(0.6, 0)), run_time=0.6)
        back_home(self, g, extra=[lad, head], run_time=0.45)            # also brings the camera home


# ============================================================================ 5. code and dry run
class CodeDryRun(FilmScene):
    chapters = [5]

    def film(self):
        g = flight_map()
        self.add(g)
        code = CodePanel(CPP, size=29, max_width=8.1)
        code.move_to([-2.35, -0.05, 0])                 # clear of the chapter tag above, the captions below
        code.hide_lines()
        dist = ArrayRow([0, INF, INF, INF], label="dist", header=["0", "1", "2", "3"], cell=0.76, height=0.64,
                        size=30)
        dist.move_to([4.2, -0.95, 0])
        nxt = dist.clone_below("next", buff=0.3)
        # "Dry run." is short: everything that sets the stage happens under the card's collapse
        self.chapter_card(also=lambda: [pose(g, (4.15, 1.75), 0.5), FadeIn(VGroup(code.shadow, code.code.background)),
                                        *code.reveal(0, 16, lag=0.02), *dist.appear()])
        c1 = L["c1"]
        state = [0, INF, INF, INF]
        for rnd, phrase in ((0, "round zero"), (1, "round one")):
            self.until(c1.said(phrase))
            new = list(state)
            enter = [*nxt.appear(), *g.mark(0, CYAN)] if rnd == 0 else [*nxt.calm()]
            self.play(*code.focus(5, 7), *enter, run_time=0.3)
            fired = []
            for u, v, w in FLIGHTS:                         # one round: every flight, reading the old row
                if state[u] < INF and state[u] + w < new[v]:
                    new[v] = state[u] + w
                    fired.append((u, v))
                    self.play(*code.focus(10, 11), g.fire(u, v, AMBER), *dist.focus(u, CYAN), run_time=0.3)
                    self.play(*nxt.set(v, new[v], AMBER), *g.light(u, v, AMBER), run_time=0.3)
                else:                                       # unreachable source: the edge is skipped
                    self.play(*code.focus(10), g.fire(u, v, DIM, width=8), run_time=0.14)
            changed = [i for i in range(4) if new[i] != state[i]]
            self.play(*code.focus(13), *[a for i in changed for a in dist.set(i, new[i], MINT)],
                      *[a for u, v in fired for a in g.unlight(u, v)], run_time=0.4)
            state = new
        self.play(*code.focus(15), *g.light(0, 1, AMBER), *g.light(1, 3, AMBER), *g.mark(3, AMBER),
                  run_time=0.4)
        o1 = self.beat("o1")
        self.play(FadeOut(VGroup(code, nxt, dist)), pose(g, (0, 0.75), 0.82), run_time=0.6,
                  rate_func=rate_functions.ease_in_out_cubic)
        take1 = Rich("k stops → k+1 rounds", 46, CYAN, "BOLD")
        take2 = Rich("copy before you update", 46, AMBER, "BOLD")
        row = VGroup(take1, T("·", 46, MUTED), take2).arrange(RIGHT, buff=0.4).move_to([0, -1.75, 0])
        self.until(o1.said("rounds") - 0.3)
        self.play(FadeIn(take1, shift=UP * 0.15), FadeIn(row[1]), run_time=0.45)
        self.until(o1.said("copy"))
        self.play(FadeIn(take2, shift=UP * 0.15), run_time=0.45)
        cx = Rich("O(k·E) time  ·  O(n) space", 34, MUTED, "BOLD").next_to(row, DOWN, buff=0.3)
        self.play(FadeIn(cx), run_time=0.4)
        self.play_until(self.t1, self.push(g, zoom=1.06, offset=(0, -0.7)), rate_func=rate_functions.smooth)
