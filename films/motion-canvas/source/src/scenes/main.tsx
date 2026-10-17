import {
  Circle,
  Code,
  CubicBezier,
  Gradient,
  Layout,
  Line,
  Node,
  Rect,
  Txt,
  lines,
  makeScene2D,
} from '@motion-canvas/2d';
import {
  DEFAULT,
  ThreadGenerator,
  Vector2,
  all,
  chain,
  createRef,
  delay,
  easeInOutCubic,
  easeOutBack,
  easeOutCubic,
  linear,
  makeRef,
  sequence,
  useThread,
  waitFor,
} from '@motion-canvas/core';
import {C, F, cpp} from '../theme';
import {T, TOTAL} from '../timing';

// ---------------------------------------------------------------------------
// The one persistent subject: Example 1's flight graph.
// ---------------------------------------------------------------------------
const R = 56;
const POS = [
  new Vector2(-300, 0),
  new Vector2(0, -180),
  new Vector2(0, 180),
  new Vector2(300, 0),
];
const EDGES: [number, number, number][] = [
  [0, 1, 100],
  [1, 2, 100],
  [2, 0, 100],
  [1, 3, 600],
  [2, 3, 200],
];
const DL_OFF = [
  new Vector2(-R - 78, 0),
  new Vector2(0, -R - 40),
  new Vector2(0, R + 40),
  new Vector2(R + 78, 0),
];
const INF = '∞';

function edgeEnds(u: number, v: number): [Vector2, Vector2] {
  const a = POS[u];
  const b = POS[v];
  const d = b.sub(a).normalized;
  return [a.add(d.scale(R + 6)), b.sub(d.scale(R + 10))];
}
function pillPos(u: number, v: number): Vector2 {
  const a = POS[u];
  const b = POS[v];
  const mid = a.add(b).scale(0.5);
  const d = b.sub(a).normalized;
  let n = new Vector2(-d.y, d.x);
  if (n.dot(mid) < 0 || (Math.abs(n.dot(mid)) < 1e-6 && n.x < 0)) n = n.scale(-1);
  return mid.add(n.scale(36));
}

const PLANE = [
  [22, 0], [8, -3.5], [-2, -18], [-8, -18], [-3, -3.5], [-14, -3.5], [-19, -10],
  [-23, -10], [-20, 0], [-23, 10], [-19, 10], [-14, 3.5], [-3, 3.5], [-8, 18],
  [-2, 18], [8, 3.5],
].map(([x, y]) => new Vector2(x, y));

// ---------------------------------------------------------------------------
// Timing helpers: every beat starts exactly when its narration line starts.
// ---------------------------------------------------------------------------
function* untilT(t: number) {
  const now = useThread().time();
  if (t > now) yield* waitFor(t - now);
  else if (now - t > 0.08) console.warn(`[sync] late by ${(now - t).toFixed(2)}s at t=${t}`);
}

interface Cell {
  box: Rect;
  txt: Txt;
}

export default makeScene2D(function* (view) {
  view.fill(C.bg);

  // ---- refs ---------------------------------------------------------------
  const G = createRef<Node>();
  const edgeLayer = createRef<Node>();
  const overlay = createRef<Node>();
  const nodes: Circle[] = [];
  const edges: Line[] = [];
  const pills: Rect[] = [];
  const dl: Txt[] = [];
  const tags: Rect[] = [];
  const capTxt = createRef<Txt>();
  const capBox = createRef<Rect>();
  const chapTxt = createRef<Txt>();
  const progress = createRef<Line>();
  const stage = createRef<Node>();

  // ---- backdrop -----------------------------------------------------------
  const dots: Circle[] = [];
  for (let x = -960; x <= 960; x += 48)
    for (let y = -540; y <= 540; y += 48) dots.push(new Circle({position: [x, y], size: 3, fill: '#1A2030'}));
  const grid = new Node({children: dots});

  view.add(
    <>
      <Rect
        width={1920}
        height={1080}
        fill={
          new Gradient({
            type: 'radial',
            from: [0, -60],
            to: [0, -60],
            fromRadius: 0,
            toRadius: 1150,
            stops: [
              {offset: 0, color: '#151A25'},
              {offset: 1, color: '#07080B'},
            ],
          })
        }
      />
      {grid}
      <Node ref={stage} />
      <Node ref={G} position={[-430, -40]}>
        <Node ref={edgeLayer}>
          {EDGES.map(([u, v], i) => {
            const [a, b] = edgeEnds(u, v);
            return (
              <Line
                ref={makeRef(edges, i)}
                points={[a, b]}
                stroke={C.dim}
                lineWidth={4}
                endArrow
                arrowSize={14}
                lineCap="round"
                end={0}
                opacity={0}
              />
            );
          })}
        </Node>
        {EDGES.map(([u, v, w], i) => (
          <Rect
            ref={makeRef(pills, i)}
            position={pillPos(u, v)}
            layout
            padding={[6, 14]}
            radius={12}
            fill={C.panel}
            stroke={C.edge}
            lineWidth={2}
            scale={0}
          >
            <Txt text={`${w}`} fontFamily={F.mono} fontSize={26} fill={C.ink} />
          </Rect>
        ))}
        <Node ref={overlay} />
        {POS.map((p, i) => (
          <Circle
            ref={makeRef(nodes, i)}
            position={p}
            size={2 * R}
            fill={C.panel}
            stroke={C.dim}
            lineWidth={3}
            scale={0}
            shadowColor={'#00000000'}
            shadowBlur={30}
          >
            <Txt text={`${i}`} fontFamily={F.display} fontWeight={700} fontSize={46} fill={C.ink} />
          </Circle>
        ))}
        {POS.map((p, i) => (
          <Txt
            ref={makeRef(dl, i)}
            position={p.add(DL_OFF[i])}
            text={INF}
            fontFamily={F.mono}
            fontWeight={700}
            fontSize={32}
            fill={C.muted}
            opacity={0}
          />
        ))}
        {[
          ['src', C.teal, 0],
          ['stop', C.blue, 1],
          ['dst', C.amber, 3],
        ].map(([label, color, at], i) => (
          <Rect
            ref={makeRef(tags, i)}
            position={POS[at as number].add([0, -R - 34])}
            layout
            padding={[4, 14]}
            radius={10}
            fill={(color as string) + '22'}
            stroke={color as string}
            lineWidth={2}
            scale={0}
          >
            <Txt text={label as string} fontFamily={F.body} fontWeight={600} fontSize={22} fill={color as string} />
          </Rect>
        ))}
      </Node>
      {/* chrome */}
      <Line
        ref={progress}
        points={[
          [-960, -537],
          [960, -537],
        ]}
        stroke={C.amber}
        lineWidth={6}
        end={0}
      />
      <Node position={[-884, -480]}>
        <Circle size={12} fill={C.amber} shadowBlur={14} shadowColor={C.amber} />
        <Txt
          ref={chapTxt}
          offset={[-1, 0]}
          x={20}
          text={'LEETCODE 787'}
          fontFamily={F.body}
          fontWeight={600}
          fontSize={22}
          letterSpacing={5}
          fill={C.muted}
        />
      </Node>
      <Txt
        position={[884, -480]}
        offset={[1, 0]}
        text={'CHEAPEST FLIGHTS WITHIN K STOPS'}
        fontFamily={F.body}
        fontWeight={600}
        fontSize={18}
        letterSpacing={4}
        fill={C.dim}
      />
      <Rect
        ref={capBox}
        position={[0, 456]}
        layout
        padding={[16, 30]}
        radius={18}
        fill={'#06080Cd0'}
        stroke={'#ffffff10'}
        lineWidth={1}
        opacity={0}
      >
        <Txt
          ref={capTxt}
          width={1480}
          textWrap
          textAlign="center"
          lineHeight={46}
          text={''}
          fontFamily={F.body}
          fontSize={33}
          fill={C.ink}
        />
      </Rect>
    </>,
  );

  // ---- generic helpers ------------------------------------------------------
  function* caption(text: string) {
    if (capBox().opacity() < 0.5) {
      capTxt().text(text);
      yield* capBox().opacity(1, 0.3);
      return;
    }
    yield* capTxt().opacity(0, 0.14);
    capTxt().text(text);
    yield* capTxt().opacity(1, 0.22);
  }
  function* chapter(label: string) {
    yield* chapTxt().opacity(0, 0.2);
    chapTxt().text(label);
    yield* chapTxt().opacity(1, 0.3);
  }
  function* beat(id: string, ...anims: ThreadGenerator[]) {
    const s = T[id];
    yield* untilT(s.start - 0.08);
    yield* all(caption(s.text), ...anims);
  }

  function makeRoute(path: number[], color: string, width = 8) {
    const line = new Line({
      points: path.map(i => POS[i]),
      stroke: color,
      lineWidth: width,
      lineCap: 'round',
      lineJoin: 'round',
      end: 0,
      shadowBlur: 22,
      shadowColor: color,
    });
    const plane = new Line({
      points: PLANE,
      closed: true,
      fill: '#FFFFFF',
      shadowBlur: 18,
      shadowColor: color,
      opacity: 0,
      scale: 1.1,
      position: () => line.getPointAtPercentage(line.end()).position,
      rotation: () => line.getPointAtPercentage(Math.max(0.001, Math.min(0.999, line.end()))).tangent.degrees,
    });
    overlay().add(line);
    overlay().add(plane);
    return {
      line,
      plane,
      *draw(d = 1.6) {
        yield* plane.opacity(1, 0.15);
        yield* line.end(1, d, easeInOutCubic);
        yield* plane.opacity(0, 0.3);
      },
      *opacity(o: number, d = 0.4) {
        yield* line.opacity(o, d);
      },
      *recolor(c: string, d = 0.4) {
        yield* all(line.stroke(c, d), line.shadowColor(c, d));
      },
      *fade(d = 0.4) {
        yield* all(line.opacity(0, d), plane.opacity(0, d));
        line.remove();
        plane.remove();
      },
    };
  }
  type Route = ReturnType<typeof makeRoute>;

  function* flashEdge(i: number, color: string, hold = 0.35, keep = false) {
    const e = edges[i];
    yield* all(e.stroke(color, 0.12), e.lineWidth(7, 0.12), pills[i].stroke(color, 0.12));
    if (keep) return;
    yield* waitFor(hold);
    yield* all(e.stroke(C.dim, 0.3), e.lineWidth(4, 0.3), pills[i].stroke(C.edge, 0.3));
  }
  function* resetEdges(d = 0.4) {
    yield* all(
      ...edges.map(e => all(e.stroke(C.dim, d), e.lineWidth(4, d))),
      ...pills.map(p => p.stroke(C.edge, d)),
    );
  }
  function* ripple(i: number, color: string) {
    const ring = new Circle({
      position: POS[i],
      size: 2 * R,
      stroke: color,
      lineWidth: 5,
      opacity: 0.9,
    });
    overlay().add(ring);
    yield* all(ring.size(2 * R * 2.1, 0.8, easeOutCubic), ring.opacity(0, 0.8));
    ring.remove();
  }
  function* setDl(i: number, v: string, color = C.ink) {
    yield* all(
      dl[i].opacity(1, 0.2),
      dl[i].text(v, 0.3),
      dl[i].fill(v === INF ? C.muted : color, 0.3),
      chain(dl[i].scale(1.3, 0.15), dl[i].scale(1, 0.3)),
    );
  }
  function* ring(i: number, color: string, glow = true) {
    yield* all(nodes[i].stroke(color, 0.35), nodes[i].lineWidth(5, 0.35), nodes[i].shadowColor(glow ? color + '88' : '#00000000', 0.35));
  }
  function* pop(n: Node, d = 0.45) {
    yield* n.scale(1, d, easeOutBack);
  }
  function* fadeOut(n: Node, d = 0.4) {
    yield* n.opacity(0, d);
    n.remove();
  }

  // card + chip under the graph (chapter 1)
  function makeChip(color: string, text: string, fs = 24) {
    const t = new Txt({text, fontFamily: F.body, fontWeight: 600, fontSize: fs, fill: color});
    const r = new Rect({
      layout: true,
      padding: [6, 16],
      radius: 12,
      fill: color + '22',
      stroke: color,
      lineWidth: 2,
      children: [t],
    });
    return {r, t};
  }

  function makeRow(parent: Node, xs: number[], y: number, vals: string[], w = 118, h = 66, fs = 30): Cell[] {
    return xs.map((x, i) => {
      const txt = new Txt({
        text: vals[i],
        fontFamily: F.mono,
        fontWeight: 700,
        fontSize: fs,
        fill: vals[i] === INF ? C.muted : C.ink,
      });
      const box = new Rect({
        position: [x, y],
        width: w,
        height: h,
        radius: 12,
        fill: C.panel2,
        stroke: C.edge,
        lineWidth: 2,
        opacity: 0,
        scale: 0.8,
        children: [txt],
      });
      parent.add(box);
      return {box, txt};
    });
  }
  function* showRow(cells: Cell[], stagger = 0.07) {
    yield* sequence(stagger, ...cells.map(c => all(c.box.opacity(1, 0.3), c.box.scale(1, 0.4, easeOutBack))));
  }
  function* setCell(c: Cell, v: string, color = C.teal) {
    yield* all(
      c.txt.text(v, 0.25),
      c.txt.fill(v === INF ? C.muted : C.ink, 0.25),
      chain(
        all(c.box.stroke(color, 0.15), c.box.scale(1.12, 0.15), c.box.fill(color + '30', 0.15)),
        all(c.box.scale(1, 0.3), c.box.stroke(C.edge, 0.7), c.box.fill(C.panel2, 0.7)),
      ),
    );
  }
  function* blink(c: Cell, color: string, hold = 0.25) {
    yield* chain(
      all(c.box.stroke(color, 0.12), c.box.fill(color + '30', 0.12)),
      waitFor(hold),
      all(c.box.stroke(C.edge, 0.3), c.box.fill(C.panel2, 0.3)),
    );
  }

  // Progress bar runs in the background for the whole film.
  yield progress().end(1, TOTAL, linear);
  yield grid.position([24, 12], TOTAL, linear);

  // =========================================================================
  // INTRO
  // =========================================================================
  const title = createRef<Node>();
  const tl1 = createRef<Txt>();
  const tl2 = createRef<Txt>();
  const tl3 = createRef<Txt>();
  const arc = createRef<CubicBezier>();
  stage().add(
    <Node ref={title}>
      <Txt
        ref={tl3}
        y={-190}
        opacity={0}
        text={'LEETCODE 787  ·  GRAPHS  ·  MEDIUM'}
        fontFamily={F.body}
        fontWeight={600}
        fontSize={24}
        letterSpacing={6}
        fill={C.muted}
      />
      <Txt ref={tl1} y={-60} opacity={0} fontFamily={F.display} fontWeight={700} fontSize={132} fill={C.ink} text={'Cheapest Flights'} />
      <Txt ref={tl2} y={80} opacity={0} fontFamily={F.display} fontWeight={700} fontSize={132} fill={C.ink}>
        Within <Txt fill={C.amber}>K</Txt> Stops
      </Txt>
      <CubicBezier
        ref={arc}
        p0={[-820, 300]}
        p1={[-320, 150]}
        p2={[320, 150]}
        p3={[820, 300]}
        stroke={C.dim}
        lineWidth={3}
        lineDash={[14, 16]}
        end={0}
      />
      <Line
        points={PLANE}
        closed
        fill={C.amber}
        scale={1.4}
        shadowBlur={20}
        shadowColor={C.amber}
        position={() => arc().getPointAtPercentage(arc().end()).position}
        rotation={() => arc().getPointAtPercentage(Math.max(0.001, Math.min(0.999, arc().end()))).tangent.degrees}
        opacity={() => (arc().end() > 0.001 && arc().end() < 0.999 ? 1 : 0)}
      />
    </Node>,
  );
  tl1().y(-20);
  tl2().y(120);
  yield* beat(
    'title',
    tl3().opacity(1, 0.6),
    all(tl1().opacity(1, 0.7), tl1().y(-60, 0.8, easeOutCubic)),
    delay(0.2, all(tl2().opacity(1, 0.7), tl2().y(80, 0.8, easeOutCubic))),
    delay(0.5, arc().end(1, 3.4, easeInOutCubic)),
  );

  // =========================================================================
  // CHAPTER 1: PROBLEM
  // =========================================================================
  const panel = createRef<Rect>();
  const code = createRef<Code>();
  const rows = ['  [0, 1, 100],', '  [1, 2, 100],', '  [2, 0, 100],', '  [1, 3, 600],', '  [2, 3, 200],'];
  const flightsCode = (n: number) => `n = 4\nflights = [\n${rows.slice(0, n).join('\n')}${n ? '\n' : ''}]`;
  const baseCode = flightsCode(5);
  const withSrc = baseCode + '\nsrc = 0    dst = 3';
  const withK = (k: number) => withSrc + `\nk = ${k}`;
  stage().add(
    <Rect
      ref={panel}
      position={[530, -50]}
      width={640}
      height={600}
      radius={24}
      fill={C.panel}
      stroke={C.edge}
      lineWidth={2}
      opacity={0}
      x={600}
      shadowBlur={60}
      shadowColor={'#00000080'}
    >
      <Txt
        position={[-320 + 36, -300 + 40]}
        offset={[-1, 0]}
        text={'INPUT  ·  EXAMPLE 1'}
        fontFamily={F.body}
        fontWeight={600}
        fontSize={20}
        letterSpacing={4}
        fill={C.muted}
      />
      <Code
        ref={code}
        offset={[-1, -1]}
        position={[-320 + 40, -300 + 84]}
        highlighter={cpp}
        letterSpacing={0.01} // any letter spacing turns off JetBrains Mono ligatures (!= stays !=)
        fontFamily={F.mono}
        fontSize={31}
        code={''}
      />
    </Rect>,
  );

  yield* beat(
    'cities',
    chapter('01  ·  THE PROBLEM'),
    all(title().opacity(0, 0.6), title().y(-80, 0.7, easeInOutCubic)),
    delay(0.3, sequence(0.18, ...nodes.map(n => pop(n, 0.55)))),
    delay(0.6, all(panel().opacity(1, 0.6), panel().x(530, 0.8, easeOutCubic))),
    delay(1.2, code().code('n = 4', 0.5)),
  );
  title().remove();

  yield* beat(
    'flights',
    code().code(flightsCode(0), 0.4),
    delay(
      0.45,
      sequence(
        1.0,
        ...EDGES.map((_, i) =>
          all(
            code().code(flightsCode(i + 1), 0.4),
            code().selection(lines(2 + i), 0.25),
            edges[i].opacity(1, 0.1),
            edges[i].end(1, 0.7, easeInOutCubic),
            delay(0.35, pop(pills[i], 0.4)),
          ),
        ),
      ),
    ),
  );
  yield* beat(
    'srcdst',
    code().code(withSrc, 0.5),
    code().selection(lines(8), 0.3),
    delay(0.5, all(ring(0, C.teal), pop(tags[0]), ripple(0, C.teal))),
    delay(2.2, all(ring(3, C.amber), pop(tags[2]), ripple(3, C.amber))),
  );

  const card = createRef<Rect>();
  const cardTxt = createRef<Txt>();
  stage().add(
    <Rect
      ref={card}
      position={[-430, 300]}
      layout
      padding={[16, 30]}
      radius={18}
      fill={C.panel2}
      stroke={C.edge}
      lineWidth={2}
      opacity={0}
      scale={0.9}
    >
      <Txt ref={cardTxt} text={''} fontFamily={F.mono} fontSize={32} fill={C.ink} />
    </Rect>,
  );
  const chip = makeChip(C.teal, '');
  chip.r.opacity(0);
  chip.r.position(() => [card().x() + card().width() / 2 + 22 + chip.r.width() / 2, card().y()]);
  stage().add(chip.r);
  function* setChip(color: string, text: string) {
    yield* chip.r.opacity(0, 0.12);
    chip.t.text(text);
    chip.t.fill(color);
    chip.r.stroke(color);
    chip.r.fill(color + '22');
    chip.r.scale(0.7);
    yield* all(chip.r.opacity(1, 0.2), chip.r.scale(1, 0.35, easeOutBack));
  }
  function* setCard(text: string) {
    if (card().opacity() < 0.5) {
      cardTxt().text(text);
      yield* all(card().opacity(1, 0.3), card().scale(1, 0.4, easeOutBack));
    } else {
      yield* cardTxt().opacity(0, 0.12);
      cardTxt().text(text);
      yield* cardTxt().opacity(1, 0.2);
    }
  }

  const rA = makeRoute([0, 1, 3], C.blue, 7);
  yield* beat(
    'stop',
    code().code(withK(1), 0.5),
    code().selection(lines(9), 0.3),
    delay(0.4, rA.draw(2.2)),
    delay(1.4, all(pop(tags[1]), ring(1, C.blue, false))),
    delay(3.4, setCard('k stops  ⇒  at most k + 1 flights')),
  );
  yield* beat(
    'output',
    code().code(withK(1) + '\n// cheapest price, or -1', 0.5),
    code().selection(lines(10), 0.3),
    rA.fade(0.5),
    ring(1, C.dim, false),
    setCard('return  min price   or   −1'),
  );

  const r700 = makeRoute([0, 1, 3], C.teal);
  yield* beat(
    'route700',
    code().selection(DEFAULT, 0.3),
    setCard('100 + 600 = 700'),
    r700.draw(1.8),
    delay(2.0, setChip(C.teal, '1 stop  ✓')),
  );
  const r400 = makeRoute([0, 1, 2, 3], C.coral);
  yield* beat(
    'route400',
    r700.opacity(0.18),
    setCard('100 + 100 + 200 = 400'),
    r400.draw(2.4),
    delay(2.6, setChip(C.coral, '2 stops  ✗')),
    delay(
      4.8,
      all(r400.opacity(0.18), r700.opacity(1), setCard('answer  =  700'), setChip(C.teal, 'k = 1'), ripple(3, C.teal)),
    ),
  );
  yield* beat(
    'kvary',
    code().code(withK(2) + '\n// cheapest price, or -1', 0.4),
    code().selection(lines(9), 0.3),
    all(r400.recolor(C.teal), r400.opacity(1), r700.opacity(0.18)),
    setCard('k = 2   →   400'),
    delay(0.3, setChip(C.teal, 'legal now')),
    delay(
      4.3,
      all(
        code().code(withK(0) + '\n// cheapest price, or -1', 0.4),
        r400.opacity(0.1),
        r700.opacity(0.1),
        setCard('k = 0   →   −1'),
        setChip(C.coral, 'no direct 0 → 3'),
      ),
    ),
  );

  // =========================================================================
  // CHAPTER 2: BRUTE FORCE
  // =========================================================================
  const tree = createRef<Node>();
  stage().add(<Node ref={tree} position={[420, 0]} />);
  const TN: {city: number; cost: string; p: Vector2; parent: number; ok?: boolean; over?: boolean}[] = [
    {city: 0, cost: '', p: new Vector2(0, -320), parent: -1},
    {city: 1, cost: '100', p: new Vector2(0, -175), parent: 0},
    {city: 2, cost: '200', p: new Vector2(-190, -30), parent: 1},
    {city: 3, cost: '700', p: new Vector2(190, -30), parent: 1, ok: true},
    {city: 0, cost: '300', p: new Vector2(-300, 140), parent: 2, over: true},
    {city: 3, cost: '400', p: new Vector2(-80, 140), parent: 2, over: true},
  ];
  const tCircles: Circle[] = [];
  const tLines: Line[] = [];
  const tCost: Txt[] = [];
  TN.forEach((n, i) => {
    if (n.parent >= 0) {
      const a = TN[n.parent].p;
      const d = n.p.sub(a).normalized;
      const l = new Line({points: [a.add(d.scale(36)), n.p.sub(d.scale(38))], stroke: C.dim, lineWidth: 3, end: 0, opacity: 0, endArrow: true, arrowSize: 10});
      tLines[i] = l;
      tree().add(l);
    }
    const c = new Circle({position: n.p, size: 68, fill: C.panel2, stroke: C.dim, lineWidth: 3, scale: 0});
    c.add(new Txt({text: `${n.city}`, fontFamily: F.display, fontWeight: 700, fontSize: 30, fill: C.ink}));
    tCircles[i] = c;
    tree().add(c);
    const t = new Txt({position: n.p.add([0, 54]), text: n.cost, fontFamily: F.mono, fontSize: 24, fill: C.muted, opacity: 0});
    tCost[i] = t;
    tree().add(t);
  });
  const limit = new Line({points: [[-420, 70], [420, 70]], stroke: C.amber, lineWidth: 2, lineDash: [10, 10], end: 0});
  const limitTxt = new Txt({position: [420, 44], offset: [1, 0], text: 'k + 1 = 2 flights', fontFamily: F.body, fontWeight: 600, fontSize: 22, fill: C.amber, opacity: 0});
  tree().add(limit);
  tree().add(limitTxt);
  function* tnode(i: number, edge: number) {
    const n = TN[i];
    yield* all(
      tLines[i] ? all(tLines[i].opacity(1, 0.1), tLines[i].end(1, 0.4)) : waitFor(0),
      delay(0.25, all(pop(tCircles[i], 0.45), tCost[i].opacity(1, 0.3))),
      edge >= 0 ? flashEdge(edge, n.over ? C.coral : C.amber, 0.4) : ripple(0, C.amber),
    );
  }
  const crosses: Line[] = [];
  yield* beat(
    'brute1',
    chapter('02  ·  BRUTE FORCE'),
    all(
      panel().opacity(0, 0.5),
      panel().x(640, 0.5),
      card().opacity(0, 0.4),
      chip.r.opacity(0, 0.4),
      r400.fade(0.4),
      r700.fade(0.4),
      ...tags.map(t => t.scale(0, 0.3)),
      ring(1, C.dim, false),
      G().position([-560, -40], 0.9, easeInOutCubic),
      G().scale(0.78, 0.9, easeInOutCubic),
    ),
    delay(0.9, tnode(0, -1)),
    delay(1.8, tnode(1, 0)),
    delay(2.9, all(tnode(2, 1), delay(0.3, tnode(3, 3)))),
    delay(4.1, all(tCircles[3].stroke(C.teal, 0.3), tCost[3].fill(C.teal, 0.3), tCost[3].text('700 ✓', 0.3))),
    delay(4.9, all(limit.end(1, 0.8), limitTxt.opacity(1, 0.5))),
    delay(5.9, all(tnode(4, 2), delay(0.3, tnode(5, 4)))),
    delay(7.0, all(...[4, 5].map(i => {
      const p = TN[i].p;
      const x = new Line({points: [p.add([-26, -26]), p.add([26, 26])], stroke: C.coral, lineWidth: 5, lineCap: 'round', end: 0, opacity: 0});
      const y = new Line({points: [p.add([26, -26]), p.add([-26, 26])], stroke: C.coral, lineWidth: 5, lineCap: 'round', end: 0, opacity: 0});
      crosses.push(x, y);
      tree().add(x);
      tree().add(y);
      return (function* () {
        x.opacity(1);
        y.opacity(1);
        yield* all(x.end(1, 0.25), delay(0.12, y.end(1, 0.25)), tCircles[i].opacity(0.45, 0.3), tCost[i].opacity(0.45, 0.3));
      })();
    }))),
  );

  // the explosion fan
  const fan = createRef<Node>();
  stage().add(<Node ref={fan} position={[420, 0]} />);
  const B = 3;
  const DEPTH = 4;
  const fanLevels: Line[][] = [];
  const top = -330;
  const bottom = 170;
  const fw = 820;
  const fx = (l: number, j: number) => -fw / 2 + ((j + 0.5) * fw) / Math.pow(B, l);
  const fy = (l: number) => top + (l * (bottom - top)) / DEPTH;
  const levelColors = [C.muted, C.amber, '#FF9A5A', C.coral];
  for (let l = 1; l <= DEPTH; l++) {
    const arr: Line[] = [];
    for (let j = 0; j < Math.pow(B, l); j++) {
      const pj = Math.floor(j / B);
      const ln = new Line({
        points: [
          [fx(l - 1, pj), fy(l - 1)],
          [fx(l, j), fy(l)],
        ],
        stroke: levelColors[l - 1],
        lineWidth: Math.max(1.2, 4 - l * 0.7),
        end: 0,
        opacity: 0.9,
      });
      fan().add(ln);
      arr.push(ln);
    }
    fanLevels.push(arr);
  }
  const fanRoot = new Circle({position: [0, top], size: 26, fill: C.amber, scale: 0, shadowBlur: 20, shadowColor: C.amber});
  fan().add(fanRoot);
  const leaves: Circle[] = [];
  for (let j = 0; j < Math.pow(B, DEPTH); j++) {
    const c = new Circle({position: [fx(DEPTH, j), bottom], size: 7, fill: C.coral, scale: 0});
    fan().add(c);
    leaves.push(c);
  }
  const fanCount = new Txt({position: [0, -400], text: 'routes: 1', fontFamily: F.mono, fontWeight: 700, fontSize: 34, fill: C.ink, opacity: 0});
  fan().add(fanCount);
  const cTime = makeChip(C.coral, 'time  O(n^(k+1))', 28);
  const cSpace = makeChip(C.teal, 'space  O(k)', 28);
  cTime.r.position([280, 290]);
  cSpace.r.position([640, 290]);
  cTime.r.scale(0);
  cSpace.r.scale(0);
  stage().add(cTime.r);
  stage().add(cSpace.r);

  yield* beat(
    'brute2',
    all(tree().opacity(0, 0.5), fan().opacity(1, 0)),
    delay(0.3, all(pop(fanRoot), fanCount.opacity(1, 0.4))),
    delay(
      0.7,
      sequence(
        0.85,
        ...fanLevels.map((lv, l) =>
          all(
            sequence(0.6 / lv.length, ...lv.map(x => x.end(1, 0.45))),
            fanCount.text(`routes: ${Math.pow(B, l + 1)}`, 0.3),
            l === DEPTH - 1 ? delay(0.4, sequence(0.004, ...leaves.map(c => c.scale(1, 0.2)))) : waitFor(0),
          ),
        ),
      ),
    ),
    delay(4.6, all(fanCount.text('routes ≈ n^(k+1)', 0.4), fanCount.fill(C.coral, 0.4))),
    delay(5.2, sequence(0.4, pop(cTime.r), pop(cSpace.r))),
  );
  tree().remove();

  // =========================================================================
  // CHAPTER 3: INTUITION
  // =========================================================================
  const qCard = createRef<Rect>();
  const qLabel = createRef<Txt>();
  const qText = createRef<Txt>();
  stage().add(
    <Rect
      ref={qCard}
      offset={[0, -1]}
      position={[440, -430]}
      layout
      direction="column"
      gap={14}
      padding={[30, 36]}
      width={860}
      radius={22}
      fill={C.panel}
      stroke={C.edge}
      lineWidth={2}
      opacity={0}
      shadowBlur={50}
      shadowColor={'#00000080'}
    >
      <Txt ref={qLabel} text={'QUESTION 1'} fontFamily={F.body} fontWeight={600} fontSize={22} letterSpacing={5} fill={C.amber} />
      <Txt ref={qText} text={''} textWrap width={788} lineHeight={56} fontFamily={F.display} fontWeight={500} fontSize={44} fill={C.ink} />
    </Rect>,
  );
  function* question(n: number, text: string) {
    if (qCard().opacity() < 0.5) {
      qLabel().text(`QUESTION ${n}`);
      qText().text(text);
      qCard().y(-400);
      yield* all(qCard().opacity(1, 0.4), qCard().y(-430, 0.6, easeOutCubic));
    } else {
      yield* all(qLabel().opacity(0, 0.15), qText().opacity(0, 0.15));
      qLabel().text(`QUESTION ${n}`);
      qText().text(text);
      yield* all(qLabel().opacity(1, 0.25), qText().opacity(1, 0.3), chain(qCard().stroke(C.amber, 0.2), qCard().stroke(C.edge, 0.8)));
    }
  }
  const ans = createRef<Node>();
  stage().add(<Node ref={ans} position={[440, 0]} />);

  yield* beat(
    'q1',
    chapter('03  ·  BUILDING INTUITION'),
    all(fan().opacity(0, 0.5), cTime.r.scale(0, 0.3), cSpace.r.scale(0, 0.3)),
    all(G().position([-500, -30], 0.9, easeInOutCubic), G().scale(0.9, 0.9, easeInOutCubic)),
    delay(0.3, question(1, 'No stop limit at all. What would you reach for?')),
  );
  fan().remove();

  const dijk = new Txt({position: [0, -40], text: 'Dijkstra', fontFamily: F.display, fontWeight: 700, fontSize: 92, fill: C.teal, opacity: 0, scale: 0.9});
  ans().add(dijk);
  const rD = makeRoute([0, 1, 2, 3], C.amber);
  yield* beat(
    'a1',
    all(dijk.opacity(1, 0.4), dijk.scale(1, 0.5, easeOutBack)),
    delay(0.1, all(setDl(0, '0', C.teal), ripple(0, C.teal))),
    delay(0.2, rD.draw(2.6)),
    delay(0.9, all(setDl(1, '100'), ripple(1, C.amber))),
    delay(1.6, all(setDl(2, '200'), ripple(2, C.amber))),
    delay(2.5, all(setDl(3, '400', C.amber), ripple(3, C.amber))),
  );

  const flightsBad = new Txt({position: [0, 120], text: '', fontFamily: F.mono, fontWeight: 700, fontSize: 40, fill: C.coral, opacity: 0});
  ans().add(flightsBad);
  yield* beat(
    'q2',
    question(2, 'That path used 3 flights. What fact did Dijkstra forget?'),
    all(dijk.y(-110, 0.5), dijk.scale(0.6, 0.5), dijk.opacity(0.5, 0.5)),
    delay(0.6, rD.recolor(C.coral, 0.5)),
    delay(0.6, flashEdge(0, C.coral, 0.2, true)),
    delay(1.1, flashEdge(1, C.coral, 0.2, true)),
    delay(1.6, flashEdge(4, C.coral, 0.2, true)),
    delay(1.0, all(flightsBad.opacity(1, 0.3), flightsBad.text('3 flights  >  k + 1 = 2', 0.8))),
    delay(2.2, setDl(3, '400 ✗', C.coral)),
  );

  const state = new Txt({position: [0, 20], text: 'dist[city]', fontFamily: F.mono, fontWeight: 700, fontSize: 64, fill: C.ink, opacity: 0});
  const stateSub = new Txt({position: [0, 110], text: 'the state is (city, flights used)', fontFamily: F.body, fontSize: 30, fill: C.muted, opacity: 0});
  ans().add(state);
  ans().add(stateSub);
  yield* beat(
    'a2',
    all(dijk.opacity(0, 0.3), flightsBad.opacity(0, 0.3)),
    delay(0.2, state.opacity(1, 0.4)),
    delay(1.4, all(state.text('dist[city][flights]', 0.9), state.fill(C.amber, 0.6))),
    delay(2.6, stateSub.opacity(1, 0.5)),
  );

  // the table: row i = cheapest with at most i flights
  const table = createRef<Node>();
  ans().add(<Node ref={table} />);
  const colX = [-110, 30, 170, 310].map(x => x + 50);
  const rowY = [-100, -10, 80];
  const heads = colX.map(
    (x, j) => new Txt({position: [x, -170], text: `${j}`, fontFamily: F.display, fontWeight: 700, fontSize: 30, fill: C.muted, opacity: 0}),
  );
  const headLbl = new Txt({position: [-210, -170], offset: [1, 0], text: 'city', fontFamily: F.body, fontSize: 24, fill: C.muted, opacity: 0});
  heads.forEach(h => table().add(h));
  table().add(headLbl);
  const tableRows = [
    [`0`, INF, INF, INF],
    [`0`, `100`, INF, INF],
    [`0`, `100`, `200`, `700`],
  ];
  const tRowsCells = tableRows.map((vals, r) => makeRow(table(), colX, rowY[r], r === 0 ? vals : [...tableRows[r - 1]], 124, 70, 30));
  const rowLbl = rowY.map(
    (y, r) => new Txt({position: [-210, y], offset: [1, 0], text: `≤ ${r} flights`, fontFamily: F.mono, fontSize: 24, fill: C.muted, opacity: 0}),
  );
  rowLbl.forEach(t => table().add(t));
  const plus1 = [0, 1].map(r => {
    const t = new Txt({position: [-330, (rowY[r] + rowY[r + 1]) / 2], text: '+1 flight ↓', fontFamily: F.body, fontWeight: 600, fontSize: 20, fill: C.amber, opacity: 0});
    table().add(t);
    return t;
  });
  yield* beat(
    'q3',
    question(3, 'Cheapest cost to every city using at most 1 flight? At most 2?'),
    all(state.opacity(0, 0.3), stateSub.opacity(0, 0.3), rD.fade(0.4), resetEdges(0.4)),
    delay(0.4, all(setDl(0, '0', C.teal), setDl(1, INF), setDl(2, INF), setDl(3, INF))),
    delay(2.6, all(...heads.map(h => h.opacity(1, 0.4)), headLbl.opacity(1, 0.4))),
    delay(3.4, all(showRow(tRowsCells[0]), rowLbl[0].opacity(1, 0.4))),
  );
  yield* beat(
    'a3',
    delay(0.4, all(plus1[0].opacity(1, 0.3), showRow(tRowsCells[1]), rowLbl[1].opacity(1, 0.4))),
    delay(1.2, all(flashEdge(0, C.amber, 0.6), setCell(tRowsCells[1][1], '100', C.amber), setDl(1, '100'))),
    delay(4.0, all(plus1[1].opacity(1, 0.3), showRow(tRowsCells[2]), rowLbl[2].opacity(1, 0.4))),
    delay(4.9, all(flashEdge(1, C.amber, 0.6), setCell(tRowsCells[2][2], '200', C.amber), setDl(2, '200'))),
    delay(5.6, all(flashEdge(3, C.amber, 0.6), setCell(tRowsCells[2][3], '700', C.amber), setDl(3, '700'))),
  );

  // the in-place trap
  const trap = createRef<Node>();
  ans().add(<Node ref={trap} />);
  const scanY = [-150, -95, -40, 15, 70];
  const scanRows = EDGES.map(
    ([u, v, w], i) =>
      new Txt({position: [-330, scanY[i]], offset: [-1, 0], text: `${u}→${v}  ${w}`, fontFamily: F.mono, fontSize: 28, fill: C.muted, opacity: 0}),
  );
  const cursor = new Rect({position: [-262, scanY[0]], width: 190, height: 46, radius: 10, fill: C.coral + '26', stroke: C.coral, lineWidth: 2, opacity: 0});
  trap().add(cursor);
  scanRows.forEach(t => trap().add(t));
  const arrX = [-20, 110, 240, 370];
  const one = makeRow(trap(), arrX, -40, ['0', INF, INF, INF], 116, 70, 30);
  const oneLbl = new Txt({position: [175, -120], text: 'dist  (one array)', fontFamily: F.body, fontWeight: 600, fontSize: 24, fill: C.muted, opacity: 0});
  trap().add(oneLbl);
  const warn = new Txt({position: [175, 90], text: '3 flights in one round  ✗', fontFamily: F.body, fontWeight: 700, fontSize: 32, fill: C.coral, opacity: 0});
  trap().add(warn);
  yield* beat(
    'q4',
    question(4, 'What goes wrong if we update the same array while scanning flights?'),
    table().opacity(0, 0.4),
    delay(0.3, all(setDl(1, INF), setDl(2, INF), setDl(3, INF))),
    delay(1.0, sequence(0.1, ...scanRows.map(t => t.opacity(1, 0.3)))),
    delay(1.5, all(showRow(one), oneLbl.opacity(1, 0.4))),
  );
  function* scan(i: number) {
    yield* all(cursor.opacity(1, 0.15), cursor.y(scanY[i], 0.3, easeInOutCubic), scanRows[i].fill(C.ink, 0.2));
  }
  yield* beat(
    'a4',
    delay(0.0, chain(scan(0), all(flashEdge(0, C.coral, 0, true), setCell(one[1], '100', C.coral), setDl(1, '100', C.coral)))),
    delay(2.0, chain(scan(1), all(flashEdge(1, C.coral, 0, true), blink(one[1], C.coral), setCell(one[2], '200', C.coral), setDl(2, '200', C.coral)))),
    delay(4.0, chain(scan(2), waitFor(0.2))),
    delay(4.6, chain(scan(3), all(setCell(one[3], '700', C.coral), setDl(3, '700', C.coral)))),
    delay(5.4, chain(scan(4), all(flashEdge(4, C.coral, 0, true), blink(one[2], C.coral), setCell(one[3], '400', C.coral), setDl(3, '400', C.coral)))),
    delay(7.4, all(warn.opacity(1, 0.4), chain(warn.scale(1.1, 0.2), warn.scale(1, 0.3)))),
  );
  const two = makeRow(trap(), arrX, 70, ['0', INF, INF, INF], 116, 70, 30);
  const twoLbl = new Txt({position: [-110, 70], offset: [1, 0], text: 'next · write', fontFamily: F.body, fontWeight: 600, fontSize: 24, fill: C.teal, opacity: 0});
  const oneLbl2 = new Txt({position: [-110, -40], offset: [1, 0], text: 'dist · read', fontFamily: F.body, fontWeight: 600, fontSize: 24, fill: C.blue, opacity: 0});
  trap().add(twoLbl);
  trap().add(oneLbl2);
  yield* beat(
    'a4b',
    all(warn.opacity(0, 0.25), cursor.opacity(0, 0.25), ...scanRows.map(t => t.opacity(0, 0.25)), oneLbl.opacity(0, 0.25), resetEdges(0.4)),
    all(...one.slice(1).map(c => all(c.txt.text(INF, 0.3), c.txt.fill(C.muted, 0.3)))),
    all(setDl(1, INF), setDl(2, INF), setDl(3, INF)),
    delay(0.4, all(oneLbl2.opacity(1, 0.3), showRow(two), twoLbl.opacity(1, 0.3))),
    delay(1.6, all(flashEdge(0, C.teal, 0.5), blink(one[0], C.blue), setCell(two[1], '100', C.teal))),
  );

  // =========================================================================
  // CHAPTER 4: APPROACHES
  // =========================================================================
  const cards = createRef<Node>();
  stage().add(<Node ref={cards} />);
  const APS = [
    {name: 'Brute-force DFS', hint: 'try every route, up to k + 1 flights', time: 'O(n^(k+1))', space: 'O(k)', tc: C.coral},
    {name: 'DFS + memo', hint: 'state (city, flights left) repeats: cache it', time: 'O(k·E)', space: 'O(n·k)', tc: C.amber},
    {name: 'BFS by levels', hint: 'one level = one more flight', time: 'O(k·E)', space: 'O(n + E)', tc: C.amber},
    {name: 'Dijkstra + stops in state', hint: 'heap holds (cost, city, flights)', time: 'O(E·k·log(E·k))', space: 'O(n·k)', tc: C.amber},
    {name: 'Bellman-Ford, k + 1 rounds', hint: 'row i → row i + 1, read old, write new', time: 'O(k·E)', space: 'O(n)', tc: C.teal},
  ];
  const cardNodes: Rect[] = [];
  APS.forEach((a, i) => {
    const r = (
      <Rect
        position={[-110 + 80, -330 + i * 124]}
        width={1420}
        height={104}
        radius={20}
        fill={C.panel}
        stroke={C.edge}
        lineWidth={2}
        layout
        direction="row"
        alignItems="center"
        gap={28}
        padding={[0, 30]}
        opacity={0}
      >
        <Circle size={50} fill={C.panel2} stroke={C.edge} lineWidth={2} layout justifyContent="center" alignItems="center">
          <Txt text={`${i + 1}`} fontFamily={F.display} fontWeight={700} fontSize={26} fill={C.ink} />
        </Circle>
        <Layout direction="column" gap={4}>
          <Txt text={a.name} fontFamily={F.display} fontWeight={700} fontSize={34} fill={C.ink} />
          <Txt text={a.hint} fontFamily={F.body} fontSize={23} fill={C.muted} />
        </Layout>
        <Layout grow={1} />
        <Rect width={330} height={56} radius={14} fill={'#ffffff07'} stroke={C.edge} lineWidth={2} layout justifyContent="center" alignItems="center">
          <Txt fontFamily={F.mono} fontSize={25} fill={a.tc}>
            <Txt fill={C.muted} text={'time  '} />
            {a.time}
          </Txt>
        </Rect>
        <Rect width={220} height={56} radius={14} fill={'#ffffff07'} stroke={C.edge} lineWidth={2} layout justifyContent="center" alignItems="center">
          <Txt fontFamily={F.mono} fontSize={25} fill={i === 4 ? C.teal : C.ink}>
            <Txt fill={C.muted} text={'space  '} />
            {a.space}
          </Txt>
        </Rect>
      </Rect>
    ) as Rect;
    cards().add(r);
    cardNodes.push(r);
  });
  const pick = makeChip(C.amber, '★  INTERVIEW PICK', 20);
  pick.r.position([-110 + 710 - 120, -330 + 4 * 124 - 54]);
  pick.r.fill('#2A2110');
  pick.r.scale(0);
  cards().add(pick.r);
  const plainD = new Txt({
    position: [-110, 290],
    text: 'Plain Dijkstra ✗   reaches city 3 for 400 using 3 flights: it ignores the stop limit',
    fontFamily: F.body,
    fontWeight: 600,
    fontSize: 26,
    fill: C.coral,
    opacity: 0,
  });
  cards().add(plainD);
  function* showCard(i: number) {
    yield* all(
      cardNodes[i].opacity(1, 0.4),
      cardNodes[i].x(-110, 0.6, easeOutCubic),
      chain(cardNodes[i].stroke(i === 4 ? C.teal : C.amber, 0.3), waitFor(1.4), cardNodes[i].stroke(i === 4 ? C.teal : C.edge, 0.6)),
    );
  }
  yield* beat(
    'ap1',
    chapter('04  ·  EVERY APPROACH'),
    all(qCard().opacity(0, 0.4), trap().opacity(0, 0.4), ...dl.map(t => t.opacity(0, 0.3))),
    all(G().position([800, -375], 1.0, easeInOutCubic), G().scale(0.3, 1.0, easeInOutCubic)),
    delay(0.6, showCard(0)),
  );
  ans().remove();
  qCard().remove();
  yield* beat('ap2', showCard(1));
  yield* beat('ap3', showCard(2));
  yield* beat('ap4', showCard(3), delay(1.2, plainD.opacity(1, 0.5)));
  yield* beat(
    'ap5',
    showCard(4),
    delay(0.6, all(cardNodes[4].lineWidth(3, 0.3), cardNodes[4].shadowColor(C.teal + '55', 0.4), cardNodes[4].shadowBlur(40, 0.4))),
    delay(5.4, pop(pick.r)),
    delay(5.4, all(...cardNodes.slice(0, 4).map(c => c.opacity(0.45, 0.6)), plainD.opacity(0.45, 0.6))),
  );

  // =========================================================================
  // CHAPTER 5: C++ CODE + DRY RUN
  // =========================================================================
  const CPP = `int findCheapestPrice(int n, vector<vector<int>>& flights,
                      int src, int dst, int k) {
    const int INF = 1e9;
    vector<int> dist(n, INF);
    dist[src] = 0;
    for (int round = 0; round <= k; ++round) { // k+1 flights
        vector<int> next = dist;               // read old
        for (auto& f : flights) {
            int u = f[0], v = f[1], w = f[2];
            if (dist[u] != INF && dist[u] + w < next[v])
                next[v] = dist[u] + w;         // write new
        }
        dist = next;
    }
    return dist[dst] == INF ? -1 : dist[dst];
}`;
  const cpanel = createRef<Rect>();
  const cc = createRef<Code>();
  stage().add(
    <Rect
      ref={cpanel}
      position={[-430, -55]}
      width={990}
      height={690}
      radius={24}
      fill={C.panel}
      stroke={C.edge}
      lineWidth={2}
      opacity={0}
      x={-520}
      shadowBlur={60}
      shadowColor={'#00000080'}
    >
      <Circle position={[-495 + 34, -345 + 32]} size={14} fill={'#FF5F57'} />
      <Circle position={[-495 + 58, -345 + 32]} size={14} fill={'#FEBC2E'} />
      <Circle position={[-495 + 82, -345 + 32]} size={14} fill={'#28C840'} />
      <Txt position={[0, -345 + 32]} text={'solution.cpp'} fontFamily={F.mono} fontSize={20} fill={C.muted} />
      <Code
        ref={cc}
        offset={[-1, -1]}
        position={[-495 + 36, -345 + 70]}
        highlighter={cpp}
        letterSpacing={0.01} // any letter spacing turns off JetBrains Mono ligatures (!= stays !=)
        fontFamily={F.mono}
        fontSize={23.5}
        code={''}
      />
    </Rect>,
  );
  const right = createRef<Node>();
  stage().add(<Node ref={right} />);
  const AX = [345, 479, 613, 747];
  const idx = AX.map(
    (x, j) => new Txt({position: [x, 52], text: `${j}`, fontFamily: F.display, fontWeight: 700, fontSize: 24, fill: C.muted, opacity: 0}),
  );
  idx.forEach(t => right().add(t));
  const dist = makeRow(right(), AX, 110, ['0', INF, INF, INF], 120, 70, 30);
  const next = makeRow(right(), AX, 205, ['0', INF, INF, INF], 120, 70, 30);
  const distL = new Txt({position: [262, 110], offset: [1, 0], text: 'dist', fontFamily: F.mono, fontWeight: 700, fontSize: 28, fill: C.blue, opacity: 0});
  const nextL = new Txt({position: [262, 205], offset: [1, 0], text: 'next', fontFamily: F.mono, fontWeight: 700, fontSize: 28, fill: C.teal, opacity: 0});
  right().add(distL);
  right().add(nextL);
  const roundChip = makeChip(C.amber, 'k + 1 rounds', 24);
  roundChip.r.position([545, -15]);
  roundChip.r.scale(0);
  right().add(roundChip.r);
  const readout = new Txt({position: [545, 300], text: '', fontFamily: F.mono, fontSize: 26, fill: C.ink, opacity: 0});
  right().add(readout);
  function* setRound(text: string) {
    yield* all(roundChip.t.text(text, 0.3), chain(roundChip.r.scale(1.12, 0.15), roundChip.r.scale(1, 0.25)));
  }
  function* say(text: string, color = C.ink) {
    yield* all(readout.opacity(1, 0.15), readout.text(text, 0.3), readout.fill(color, 0.2));
  }

  yield* beat(
    'code1',
    chapter('05  ·  C++ AND A DRY RUN'),
    all(cards().opacity(0, 0.5), ...cardNodes.map(c => c.x(-200, 0.5))),
    all(G().position([545, -235], 1.0, easeInOutCubic), G().scale(0.6, 1.0, easeInOutCubic)),
    delay(0.2, all(cpanel().opacity(1, 0.5), cpanel().x(-430, 0.7, easeOutCubic))),
    delay(0.5, cc().code(CPP, 1.2)),
    delay(1.9, cc().selection(lines(2, 4), 0.4)),
    delay(2.4, all(showRow(dist), distL.opacity(1, 0.3), ...idx.map(t => t.opacity(1, 0.3)))),
    delay(2.6, all(...dl.map((_, i) => setDl(i, i === 0 ? '0' : INF, C.teal)))),
  );
  cards().remove();
  yield* beat('code2', cc().selection(lines(5), 0.4), delay(0.6, pop(roundChip.r)));
  yield* beat(
    'code3',
    cc().selection([lines(6), lines(12)], 0.4),
    delay(0.6, all(nextL.opacity(1, 0.3), ...next.map((c, i) => {
      c.box.y(110);
      return delay(i * 0.08, all(c.box.opacity(1, 0.3), c.box.scale(1, 0.3), c.box.y(205, 0.6, easeOutCubic)));
    }))),
  );
  yield* beat(
    'code4',
    cc().selection(lines(7, 10), 0.4),
    delay(0.5, sequence(0.55, ...EDGES.map((_, i) => flashEdge(i, C.teal, 0.25)))),
  );
  yield* beat(
    'code5',
    cc().selection(lines(14), 0.4),
    delay(0.5, chain(all(dist[3].box.stroke(C.amber, 0.3), dist[3].box.lineWidth(4, 0.3)), waitFor(1.6), all(dist[3].box.stroke(C.edge, 0.4), dist[3].box.lineWidth(2, 0.4)))),
  );

  // dry run -------------------------------------------------------------
  function* relax(i: number, d: string[], nx: string[], hold = 0.5) {
    const [u, v, w] = EDGES[i];
    const du = d[u];
    const fires = du !== INF && Number(du) + w < (nx[v] === INF ? Infinity : Number(nx[v]));
    yield* cc().selection(lines(8, fires ? 10 : 9), 0.15);
    if (du === INF) {
      yield* all(
        flashEdge(i, C.coral, hold),
        blink(dist[u], C.coral, hold),
        say(`[${u},${v},${w}]  skip: dist[${u}] = ∞`, C.coral),
      );
    } else if (!fires) {
      yield* all(
        flashEdge(i, C.muted, hold),
        blink(dist[u], C.blue, hold),
        say(`[${u},${v},${w}]  ${du} + ${w} = ${Number(du) + w}, not < ${nx[v]}`, C.muted),
      );
    } else {
      const val = `${Number(du) + w}`;
      nx[v] = val;
      yield* all(
        flashEdge(i, C.teal, hold),
        blink(dist[u], C.blue, hold),
        delay(0.2, setCell(next[v], val, C.teal)),
        say(`[${u},${v},${w}]  ${du} + ${w} = ${val}  →  next[${v}]`, C.teal),
      );
    }
  }
  function* commit(vals: string[]) {
    yield* cc().selection(lines(12), 0.25);
    yield* all(
      ...vals.map((v, i) => (dist[i].txt.text() !== v ? all(setCell(dist[i], v, C.blue), setDl(i, v, i === 0 ? C.teal : C.ink)) : waitFor(0))),
      say(`dist = [${vals.join(', ')}]`, C.blue),
    );
  }

  const D0 = ['0', INF, INF, INF];
  const D1 = ['0', '100', INF, INF];
  const D2 = ['0', '100', '200', '700'];
  yield* beat(
    'dry0',
    cc().selection(lines(2, 4), 0.4),
    setRound('start'),
    delay(0.6, say('dist = [0, ∞, ∞, ∞]', C.blue)),
    delay(1.2, all(...[0, 1, 2, 3].map(i => blink(dist[i], C.blue)))),
  );
  yield* beat(
    'dry1',
    setRound('round 0'),
    chain(
      cc().selection(lines(6), 0.25),
      waitFor(0.2),
      (function* () {
        const nx = [...D0];
        yield* relax(0, D0, nx, 0.35);
        for (const i of [1, 2, 3, 4]) yield* relax(i, D0, nx, 0.05);
      })(),
      commit(D1),
    ),
  );
  yield* beat(
    'dry2',
    setRound('round 1'),
    chain(
      all(cc().selection(lines(6), 0.25), ...next.map((c, i) => c.txt.text(D1[i], 0.3))),
      waitFor(0.15),
      (function* () {
        const nx = [...D1];
        yield* relax(0, D1, nx, 0.25);
        yield* relax(1, D1, nx, 0.55);
        yield* relax(2, D1, nx, 0.15);
        yield* relax(3, D1, nx, 0.55);
        yield* all(relax(4, D1, nx, 1.2), delay(0.3, chain(dist[2].box.scale(1.15, 0.2), dist[2].box.scale(1, 0.3))));
        yield* waitFor(0.6);
      })(),
      commit(D2),
    ),
  );
  yield* beat(
    'dry3',
    cc().selection(lines(14), 0.4),
    all(dist[3].box.stroke(C.amber, 0.3), dist[3].box.lineWidth(4, 0.3), dist[3].box.fill(C.amber + '26', 0.3)),
    all(setDl(3, '700', C.amber), ripple(3, C.amber), ring(3, C.amber)),
    delay(0.4, all(say('return 700   ✓  expected 700', C.teal), chain(readout.scale(1.12, 0.2), readout.scale(1, 0.3)))),
  );

  // =========================================================================
  // RECAP
  // =========================================================================
  const recap = createRef<Node>();
  stage().add(<Node ref={recap} position={[0, 150]} />);
  const words = ['stops', 'flights', 'rounds'].map(
    (w, i) =>
      new Txt({
        position: [(i - 1) * 380, 30],
        text: w,
        fontFamily: F.display,
        fontWeight: 700,
        fontSize: 76,
        fill: [C.ink, C.amber, C.teal][i],
        opacity: 0,
      }),
  );
  const arrows = [0, 1].map(
    i => new Txt({position: [(i - 0.5) * 380, 0], text: '→', fontFamily: F.body, fontSize: 60, fill: C.muted, opacity: 0}),
  );
  const cx = new Txt({position: [0, 120], text: 'O(k·E) time   ·   O(n) space', fontFamily: F.mono, fontSize: 38, fill: C.muted, opacity: 0});
  [...words, ...arrows, cx].forEach(n => recap().add(n));
  yield* beat(
    'recap',
    chapter('RECAP'),
    all(cpanel().opacity(0, 0.5), right().opacity(0, 0.5), ...dl.map(t => t.opacity(0, 0.4))),
    all(G().position([0, -175], 1.0, easeInOutCubic), G().scale(0.72, 1.0, easeInOutCubic)),
    delay(0.9, all(words[0].opacity(1, 0.4), words[0].y(0, 0.5, easeOutCubic))),
    delay(1.8, all(arrows[0].opacity(1, 0.3), words[1].opacity(1, 0.4), words[1].y(0, 0.5, easeOutCubic))),
    delay(2.7, all(arrows[1].opacity(1, 0.3), words[2].opacity(1, 0.4), words[2].y(0, 0.5, easeOutCubic))),
    delay(3.4, (function* () {
      const r = makeRoute([0, 1, 3], C.teal);
      yield* r.draw(1.8);
    })()),
    delay(5.2, cx.opacity(1, 0.6)),
  );
  yield* untilT(TOTAL - 0.8);
  yield* capBox().opacity(0, 0.6);
  yield* untilT(TOTAL);
});
