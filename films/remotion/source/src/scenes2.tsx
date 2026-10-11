import React from 'react';
import {useCurrentFrame} from 'remotion';
import {C, F, FPS, tw, sp, track, vtrack, EIO, CALM, clamp01, bump, VKey} from './lib';
import {abs, Panel, Label, Chip, Cell, QuestionHead, Cx} from './ui';
import {gs, E, N, route, routeAt, flash} from './graph';
import type {SP, GFn} from './scenes1';

const useT = () => useCurrentFrame() / FPS;
const INF = '∞';

// ───────────────────────── DFS tree
type TN = {id: string; city: string; cost: string; x: number; y: number; at: (b: number[]) => number; cut?: boolean; best?: boolean};
const TREE: TN[] = [
  {id: 'R', city: '0', cost: '0', x: 1220, y: 215, at: (b) => b[0] + 0.2},
  {id: 'A', city: '1', cost: '100', x: 1220, y: 405, at: (b) => b[0] + 1.0},
  {id: 'B', city: '2', cost: '200', x: 990, y: 595, at: (b) => b[1] + 0.4},
  {id: 'Cc', city: '3', cost: '700', x: 1450, y: 595, at: (b) => b[1] + 0.9, best: true},
  {id: 'D', city: '0', cost: '300', x: 860, y: 805, at: (b) => b[2] + 1.6, cut: true},
  {id: 'Ee', city: '3', cost: '400', x: 1120, y: 805, at: (b) => b[2] + 1.9, cut: true},
];
const TEDGES: [string, string, string][] = [['R', 'A', '100'], ['A', 'B', '100'], ['A', 'Cc', '600'], ['B', 'D', '100'], ['B', 'Ee', '200']];

export const Dfs: React.FC<SP> = ({b}) => {
  const t = useT();
  const byId = Object.fromEntries(TREE.map((n) => [n.id, n]));
  const lim = tw(t, b[2] + 0.4, 0.9, EIO);
  const cutX = tw(t, b[2] + 2.6, 0.4);
  const best = sp(t, b[3] + 0.2);
  const depth: [string, number, number, string][] = [['0 flights', 215, b[1], C.muted], ['1 flight', 405, b[1] + 0.15, C.muted], ['2 flights', 595, b[1] + 0.3, C.muted], ['3 flights', 805, b[2] + 1.4, C.coral]];
  return (
    <>
      <div style={{...abs(195, 165), opacity: tw(t, 0.3, 0.5)}}><Label>the map</Label></div>
      <svg width={1920} height={1080} style={abs(0, 0)}>
        {TEDGES.map(([a, c, w]) => {
          const p = byId[a], q = byId[c];
          const d = tw(t, q.at(b) - 0.35, 0.45, EIO);
          if (d <= 0) return null;
          const x1 = p.x, y1 = p.y + 44, x2 = p.x + (q.x - p.x) * d, y2 = y1 + (q.y - 44 - y1) * d;
          const col = q.cut ? C.coral : q.best && best > 0.5 ? C.mint : 'rgba(148,163,184,0.55)';
          return (
            <g key={a + c} opacity={q.cut ? 0.75 : 1}>
              <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={col} strokeWidth={3} strokeDasharray={q.cut ? '8 8' : undefined} />
              {d > 0.6 && (
                <g transform={`translate(${p.x + (q.x - p.x) * 0.42 + (q.x === p.x ? 34 : (q.x > p.x ? 30 : -30))} ${p.y + 44 + (q.y - p.y - 88) * 0.42})`} opacity={clamp01((d - 0.6) / 0.4)}>
                  <rect x={-30} y={-15} width={60} height={30} rx={15} fill="#0A0F1A" stroke={C.line2} />
                  <text y={6} textAnchor="middle" fontFamily={F.mono} fontWeight={700} fontSize={16} fill="#AEB7C7">{w}</text>
                </g>
              )}
            </g>
          );
        })}
        {lim > 0 && <>
          <line x1={640} y1={728} x2={640 + 1140 * lim} y2={728} stroke={C.coral} strokeWidth={2.5} strokeDasharray="10 10" />
        </>}
      </svg>
      {lim > 0 && <div style={{...abs(1440, 690), opacity: tw(t, b[2] + 1.0, 0.4)}}><Label color={C.coral}>limit · k + 1 = 2 flights</Label></div>}
      {depth.map(([s, y, at, c]) => (
        <div key={s} style={{...abs(600, y - 12), opacity: tw(t, at, 0.5)}}><Label color={c}>{s}</Label></div>
      ))}
      {TREE.map((n) => {
        const k = sp(t, n.at(b));
        if (k <= 0) return null;
        const ring = n.best && best > 0 ? C.mint : undefined;
        return (
          <div key={n.id} style={{...abs(n.x - 64, n.y - 43), width: 128, height: 86, borderRadius: 18, transform: `scale(${k})`, opacity: n.cut ? 0.6 : 1,
            border: `2px ${n.cut ? 'dashed' : 'solid'} ${n.cut ? C.coral : ring ?? C.line2}`, background: ring ? ring + '1A' : 'rgba(20,27,43,0.95)',
            boxShadow: ring ? `0 0 ${30 * best}px ${C.mint}66` : '0 18px 40px -16px rgba(0,0,0,0.7)', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center'}}>
            <div style={{fontFamily: F.mono, fontWeight: 700, fontSize: 32, color: C.text, lineHeight: 1}}>{n.city}</div>
            <div style={{fontFamily: F.mono, fontSize: 15, color: n.cut ? C.coral : C.muted, marginTop: 6}}>cost {n.cost}</div>
            {n.cut && cutX > 0 && <div style={{...abs(0, 0), width: 128, height: 86, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 70, color: C.coral, opacity: cutX, transform: `scale(${0.5 + 0.5 * cutX})`}}>✕</div>}
          </div>
        );
      })}
      <div style={{...abs(1545, 572), opacity: clamp01(best), transform: `translateX(${(1 - best) * -16}px)`}}>
        <Chip c={C.mint} fs={22}><span style={{fontFamily: F.mono}}>best = 700</span></Chip>
      </div>
    </>
  );
};
export const gDfs: GFn = (t, b) => {
  const st = gs();
  N(st, '0').ring = C.amber;
  routeAt(st, t, ['e01'], b[0] + 0.7, 0.6, C.amber, 1, false);
  routeAt(st, t, ['e12'], b[1] + 0.1, 0.6, C.amber, 1, false);
  routeAt(st, t, ['e13'], b[1] + 0.6, 0.6, sp(t, b[3] + 0.2) > 0.5 ? C.mint : C.amber, 1, false);
  const co = track(t, [[0, 1], [b[2] + 2.6, 0.35]]);
  routeAt(st, t, ['e20'], b[2] + 1.3, 0.5, C.coral, co, false);
  routeAt(st, t, ['e23'], b[2] + 1.6, 0.5, C.coral, co, false);
  return st;
};

// ───────────────────────── DFS cost: exponential fan
export const DfsCost: React.FC<SP> = ({b}) => {
  const t = useT();
  const rows = [0, 1, 2, 3];
  const ys = [230, 380, 530, 680];
  const sp_ = [0, 300, 80, 21];
  const rad = [14, 11, 8, 5];
  const xOf = (r: number, i: number) => 960 + (i - (4 ** r - 1) / 2) * sp_[r];
  const rowAt = (r: number) => b[0] + 0.3 + r * 0.75;
  const rep = tw(t, b[2] + 0.2, 0.6);
  const dim3 = rep;
  const ch = sp(t, b[1] + 0.2, CALM);
  const labels = ['1', 'n', 'n²', 'n³'];
  return (
    <>
      <svg width={1920} height={1080} style={abs(0, 0)}>
        {rows.slice(1).map((r) => Array.from({length: 4 ** r}, (_, i) => {
          const pi = Math.floor(i / 4);
          const d = tw(t, rowAt(r) + (i / 4 ** r) * 0.4, 0.4, EIO);
          if (d <= 0) return null;
          const x1 = xOf(r - 1, pi), y1 = ys[r - 1], x2 = xOf(r, i), y2 = ys[r];
          return <line key={r + '-' + i} x1={x1} y1={y1} x2={x1 + (x2 - x1) * d} y2={y1 + (y2 - y1) * d} stroke="rgba(148,163,184,0.3)" strokeWidth={r === 3 ? 1 : 1.6} opacity={r === 3 ? 1 - dim3 * 0.6 : 1} />;
        }))}
        {rows.map((r) => Array.from({length: 4 ** r}, (_, i) => {
          const k = sp(t, rowAt(r) + 0.25 + (i / 4 ** r) * 0.4);
          if (k <= 0) return null;
          const same = r === 2 && i % 4 === 2;
          const col = same && rep > 0 ? C.amber : r === 0 ? C.amber : C.cyan;
          return (
            <g key={r + 'n' + i} opacity={r === 3 ? 1 - dim3 * 0.6 : 1}>
              {same && rep > 0 && <circle cx={xOf(r, i)} cy={ys[r]} r={rad[r] + 10} fill={C.amber} opacity={0.25 * rep} />}
              <circle cx={xOf(r, i)} cy={ys[r]} r={rad[r] * k} fill={col} opacity={0.9} />
            </g>
          );
        }))}
      </svg>
      {rows.map((r) => (
        <div key={r} style={{...abs(120, ys[r] - 16), opacity: tw(t, rowAt(r), 0.4), display: 'flex', gap: 14, alignItems: 'baseline'}}>
          <Label>{r === 0 ? 'start' : `${r} flight${r > 1 ? 's' : ''}`}</Label>
          <span style={{fontFamily: F.mono, fontWeight: 700, fontSize: 24, color: C.cyan}}>{labels[r]}</span>
        </div>
      ))}
      <div style={{...abs(0, 722), width: 1920, textAlign: 'center', opacity: rep, transform: `translateY(${(1 - rep) * 10}px)`}}>
        <span style={{fontFamily: F.sans, fontSize: 26, fontWeight: 600, color: C.amber}}>(city 2, 1 flight left) appears 4 times. Same work, 4 times.</span>
      </div>
      <div style={{...abs(0, 800), width: 1920, display: 'flex', justifyContent: 'center', gap: 24, opacity: ch, transform: `translateY(${(1 - ch) * 20}px)`}}>
        <Chip c={C.coral} fs={26}><span>Time</span><Cx s="O(n^(k+1))" /></Chip>
        <Chip c={C.cyan} fs={26}><span>Space</span><Cx s="O(k)" /></Chip>
      </div>
    </>
  );
};

// ───────────────────────── Q1: stops vs flights
export const Q1: React.FC<SP> = ({b, e}) => {
  const t = useT();
  const xs = [420, 773, 1126, 1480], y = 610;
  const names = ['src', 'stop', 'stop', 'dst'];
  const show = sp(t, b[1] + 0.1, CALM);
  const fp = tw(t, b[1] + 0.6, 2.4, EIO) * 3;
  const arc = (i: number, u: number) => {
    const x1 = xs[i] + 40, x2 = xs[i + 1] - 40, cx = (x1 + x2) / 2, cy = y - 110;
    return {x: (1 - u) ** 2 * x1 + 2 * (1 - u) * u * cx + u * u * x2, y: (1 - u) ** 2 * y + 2 * (1 - u) * u * cy + u * u * y};
  };
  const seg = Math.min(2, Math.floor(fp)), u = clamp01(fp - seg);
  const pl = arc(seg, u), pl2 = arc(seg, Math.min(1, u + 0.02));
  const ang = (Math.atan2(pl2.y - pl.y, pl2.x - pl.x) * 180) / Math.PI;
  const fl = tw(t, b[1] + 2.0, 0.5), st = tw(t, b[1] + 2.4, 0.5);
  const form = sp(t, b[1] + 3.0, CALM);
  const ans = sp(t, b[1], POPC);
  const k3 = sp(t, b[2] + 0.1);
  return (
    <>
      <QuestionHead t={t} n="Question 1" q="What does “at most k stops” actually limit?" at={b[0]} thinkFrom={e[0]} thinkTo={b[1]} settle={b[1]} />
      <div style={{...abs(0, 300), width: 1920, textAlign: 'center', opacity: clamp01(ans), transform: `scale(${0.8 + 0.2 * ans})`}}>
        <span style={{fontFamily: F.sans, fontWeight: 800, fontSize: 70, color: C.amber, letterSpacing: '-0.02em'}}>The number of flights.</span>
      </div>
      <svg width={1920} height={1080} style={{...abs(0, 0), opacity: show}}>
        {[0, 1, 2].map((i) => {
          const d = clamp01(fp - i);
          const pts = Array.from({length: 31}, (_, j) => arc(i, j / 30));
          const dd = pts.map((p, j) => `${j ? 'L' : 'M'} ${p.x} ${p.y}`).join(' ');
          return (
            <g key={i}>
              <path d={dd} fill="none" stroke="rgba(148,163,184,0.35)" strokeWidth={2.5} strokeDasharray="6 8" />
              <path d={dd} fill="none" stroke={C.cyan} strokeWidth={4} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - d} />
            </g>
          );
        })}
        {fp > 0 && fp < 3 && <g transform={`translate(${pl.x} ${pl.y}) rotate(${ang}) scale(1.4)`}><path d="M 16 0 L 5 -3 L -1 -14 L -6 -14 L -2 -3 L -10 -2.5 L -13 -8 L -16 -8 L -14 0 L -16 8 L -13 8 L -10 2.5 L -2 3 L -6 14 L -1 14 L 5 3 Z" fill="#fff" /></g>}
        {/* flights bracket */}
        <g opacity={fl}>
          <path d={`M 460 455 L 460 440 L 1440 440 L 1440 455`} fill="none" stroke={C.cyan} strokeWidth={2} />
        </g>
        <g opacity={st}>
          <path d={`M 733 680 L 733 695 L 1166 695 L 1166 680`} fill="none" stroke={C.amber} strokeWidth={2} />
        </g>
      </svg>
      {xs.map((x, i) => {
        const k = sp(t, b[1] + 0.2 + i * 0.12);
        const inner = i === 1 || i === 2;
        const c = inner ? C.amber : i === 0 ? C.text : C.mint;
        return (
          <div key={i} style={{...abs(x - 40, y - 40), width: 80, height: 80, borderRadius: 40, border: `3px solid ${c}`, background: c + '18', transform: `scale(${k})`, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
            <div style={{...abs(-40, 92), width: 160, textAlign: 'center'}}><Label color={inner ? C.amber : C.muted}>{names[i]}</Label></div>
          </div>
        );
      })}
      <div style={{...abs(0, 402), width: 1920, textAlign: 'center', opacity: fl}}><Label color={C.cyan}>3 flights</Label></div>
      <div style={{...abs(0, 712), width: 1920, textAlign: 'center', opacity: st}}><Label color={C.amber}>2 stops</Label></div>
      <div style={{...abs(0, 790), width: 1920, display: 'flex', justifyContent: 'center', gap: 22, opacity: form, transform: `translateY(${(1 - form) * 16}px)`}}>
        <Chip c={C.text} fs={28}><span style={{fontFamily: F.mono}}>flights = stops + 1</span></Chip>
        <div style={{opacity: clamp01(k3), transform: `scale(${0.8 + 0.2 * k3})`}}><Chip c={C.amber} fs={28}><span style={{fontFamily: F.mono}}>k stops ⇒ ≤ k + 1 flights</span></Chip></div>
      </div>
    </>
  );
};
const POPC = {damping: 12, stiffness: 160, mass: 0.7};

// ───────────────────────── Q2: one more flight
export const Q2: React.FC<SP> = ({b, e}) => {
  const t = useT();
  const cx = (j: number) => 640 + j * 150;
  const y1 = 450, y2 = 690;
  const r1 = [0, 100, INF, INF].map(String);
  const rowsIn = sp(t, b[2] + 0.1, CALM);
  const arcD = tw(t, b[2] + 1.0, 0.9, EIO);
  const v = vtrack(t, [[b[2] + 0.4, INF, C.muted], [b[2] + 3.0, '700', C.mint]]);
  const f1 = sp(t, b[2] + 1.8, CALM), f2 = sp(t, b[3] + 0.1, CALM), eq = sp(t, b[2] + 2.6, CALM);
  const ux = cx(1), vx = cx(3);
  const path = `M ${ux} ${y1 + 44} C ${ux} ${y1 + 170}, ${vx} ${y2 - 170}, ${vx} ${y2 - 44}`;
  return (
    <>
      <QuestionHead t={t} n="Question 2" q="Knowing the cheapest costs with ≤ i flights, how do you get ≤ i + 1?" at={b[0]} thinkFrom={e[1]} thinkTo={b[2]} settle={b[2]} fs={54} />
      <div style={{opacity: rowsIn, transform: `translateY(${(1 - rowsIn) * 30}px)`}}>
        {[0, 1, 2, 3].map((j) => <div key={j} style={{...abs(cx(j) - 56, y1 - 80), width: 112, textAlign: 'center'}}><Label>city {j}</Label></div>)}
        <div style={{...abs(170, y1 - 30), width: 400}}>
          <div style={{fontFamily: F.mono, fontWeight: 700, fontSize: 28, color: C.text}}>dist</div>
          <Label>≤ i flights</Label>
        </div>
        <div style={{...abs(170, y2 - 30), width: 400}}>
          <div style={{fontFamily: F.mono, fontWeight: 700, fontSize: 28, color: C.text}}>next</div>
          <Label>≤ i + 1 flights</Label>
        </div>
        {r1.map((val, j) => (
          <div key={j} style={abs(cx(j) - 56, y1 - 38)}><Cell v={val} c={val === INF ? C.muted : C.text} ring={j === 1 && arcD > 0 ? C.cyan : undefined} /></div>
        ))}
        {r1.map((val, j) => (
          <div key={j} style={abs(cx(j) - 56, y2 - 38)}>
            {j === 3 ? <Cell v={v.v} c={v.c} pop={v.pop} ring={v.v === '700' ? C.mint : undefined} /> : <Cell v={val} c={C.muted} dim={0.2} />}
          </div>
        ))}
      </div>
      <svg width={1920} height={1080} style={abs(0, 0)}>
        <path d={path} fill="none" stroke={C.amber} strokeWidth={3.5} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - arcD} />
      </svg>
      <div style={{...abs(500, 548), opacity: tw(t, b[2] + 1.5, 0.4)}}>
        <Chip c={C.amber} fs={21}><span style={{fontFamily: F.mono}}>flight 1 → 3 · w = 600</span></Chip>
      </div>
      <Panel x={1300} y={420} w={520} h={330} style={{opacity: f1, transform: `translateX(${(1 - f1) * 40}px)`, padding: 34}}>
        <Label color={C.amber}>relax one flight</Label>
        <div style={{fontFamily: F.mono, fontSize: 27, color: C.text, marginTop: 22, lineHeight: 1.6}}>
          <div>next[v] =</div>
          <div style={{paddingLeft: 30}}>
            <span style={{color: C.amber, opacity: f2}}>min(</span><span style={{color: C.muted, opacity: f2}}>next[v], </span>
            <span>dist[u] + w</span><span style={{color: C.amber, opacity: f2}}>)</span>
          </div>
        </div>
        <div style={{fontFamily: F.mono, fontSize: 24, color: C.mint, marginTop: 22, opacity: eq}}>100 + 600 = 700 &lt; ∞ ✓</div>
      </Panel>
    </>
  );
};

// ───────────────────────── layers table
const LROWS: string[][] = [['0', INF, INF, INF], ['0', '100', INF, INF], ['0', '100', '200', '700']];
const NEWC = (r: number, j: number) => (r === 1 && j === 1) || (r === 2 && (j === 2 || j === 3));
export const Layers: React.FC<SP> = ({b}) => {
  const t = useT();
  const cx = (j: number) => 430 + j * 132;
  const ry = [340, 450, 560];
  const rowAt = [b[1] + 0.2, b[2] + 0.2, b[3] + 0.2];
  const head = sp(t, b[0] + 0.2, CALM);
  const pick = sp(t, b[4] + 0.2);
  return (
    <>
      <div style={{...abs(130, 170), opacity: head}}>
        <Label color={C.amber}>cheapest cost using at most i flights</Label>
      </div>
      <div style={{opacity: head}}>
        {[0, 1, 2, 3].map((j) => <div key={j} style={{...abs(cx(j) - 56, 250), width: 112, textAlign: 'center'}}><Label>city {j}</Label></div>)}
        {['0 flights', '≤ 1 flight', '≤ 2 flights'].map((s, r) => (
          <div key={s} style={{...abs(130, ry[r] - 12), opacity: tw(t, rowAt[r] - 0.2, 0.4)}}><Label color={r === 2 && pick > 0.5 ? C.amber : C.text}>{s}</Label></div>
        ))}
      </div>
      {LROWS.map((row, r) => row.map((v, j) => {
        const k = sp(t, rowAt[r] + j * 0.12);
        if (k <= 0) return null;
        const isNew = NEWC(r, j);
        const ring = r === 2 && j === 3 && pick > 0 ? C.amber : isNew ? C.cyan : undefined;
        return <div key={r + '-' + j} style={{...abs(cx(j) - 56, ry[r] - 38), opacity: clamp01(k)}}><Cell v={v} pop={k} c={v === INF ? C.muted : isNew ? C.cyan : C.text} ring={ring} /></div>;
      }))}
      {[1, 2].map((r) => (
        <div key={r} style={{...abs(cx(3) + 90, ry[r] - 70), opacity: tw(t, rowAt[r] - 0.1, 0.4), display: 'flex', alignItems: 'center', gap: 8}}>
          <svg width={30} height={60}><path d="M 8 4 Q 26 30 8 56" fill="none" stroke={C.cyan} strokeWidth={2.5} /><path d="M 2 50 L 8 57 L 15 52" fill="none" stroke={C.cyan} strokeWidth={2.5} /></svg>
          <Label color={C.cyan}>+1 flight</Label>
        </div>
      ))}
      <div style={{...abs(130, 660), opacity: clamp01(pick), transform: `translateY(${(1 - pick) * 16}px)`, display: 'flex', alignItems: 'center', gap: 22}}>
        <Chip c={C.amber} fs={24}><span>row k + 1, column dst</span></Chip>
        <span style={{fontFamily: F.mono, fontWeight: 800, fontSize: 60, color: C.amber, textShadow: `0 0 36px ${C.amber}66`}}>= 700</span>
      </div>
    </>
  );
};
export const gLayers: GFn = (t, b) => {
  const st = gs();
  const vals: Record<string, VKey[]> = {
    '0': [[b[1] + 0.2, '0', C.amber]],
    '1': [[b[1] + 0.32, INF, C.muted], [b[2] + 0.32, '100', C.cyan]],
    '2': [[b[1] + 0.44, INF, C.muted], [b[3] + 0.44, '200', C.cyan]],
    '3': [[b[1] + 0.56, INF, C.muted], [b[3] + 0.56, '700', C.cyan], [b[4] + 0.2, '700', C.amber]],
  };
  Object.entries(vals).forEach(([id, ks]) => { const v = vtrack(t, ks); Object.assign(N(st, id), {value: v.v, valueC: v.c, valuePop: v.pop}); });
  N(st, '0').ring = C.amber;
  routeAt(st, t, ['e01'], b[2] - 0.3, 0.7, C.cyan);
  routeAt(st, t, ['e12'], b[3] - 0.3, 0.7, C.cyan);
  routeAt(st, t, ['e13'], b[3] - 0.1, 0.7, C.cyan);
  Object.assign(N(st, '3'), {ring: C.amber, ringO: tw(t, b[4] + 0.2, 0.4)});
  return st;
};

// ───────────────────────── trap: in-place update
const TCH = ['0 → 1 · 100', '1 → 2 · 100', '2 → 0 · 100', '1 → 3 · 600', '2 → 3 · 200'];
export const Trap: React.FC<SP> = ({b, e}) => {
  const t = useT();
  const show = sp(t, b[1] + 0.1, CALM);
  const act = (at: number[]) => { let a = -1; at.forEach((x, i) => { if (t >= x) a = i; }); return a; };
  const chipAt = [b[2] + 0.3, b[3] + 0.3, b[4] + 0.0, b[4] + 0.7, b[4] + 1.8];
  const fix = sp(t, b[6] + 0.1, CALM);
  const ai = fix > 0.5 ? -1 : act(chipAt);
  const cells: VKey[][] = [
    [[0, '0', C.text]],
    [[0, INF, C.muted], [b[2] + 0.9, '100', C.cyan], [b[6] + 0.1, INF, C.muted]],
    [[0, INF, C.muted], [b[3] + 1.3, '200', C.coral], [b[6] + 0.1, INF, C.muted]],
    [[0, INF, C.muted], [b[4] + 1.1, '700', C.cyan], [b[4] + 2.3, '400', C.coral], [b[6] + 0.1, INF, C.muted]],
  ];
  const fresh = bump(t, b[3] + 0.3, 1.0, 0.4);
  const fresh2 = bump(t, b[4] + 1.9, 0.9, 0.4);
  const ban = sp(t, b[5] + 0.1) * (1 - tw(t, b[6], 0.4));
  const cx = (j: number) => 180 + j * 140;
  const nextV = ['0', '100', INF, INF];
  return (
    <>
      <QuestionHead t={t} n="Question 3" q="Can we update a single array in place?" at={b[0]} thinkFrom={e[0]} thinkTo={b[1]} settle={b[1]} />
      <div style={{opacity: show}}>
        <div style={{...abs(124, 300)}}><Label>flights, in input order</Label></div>
        <div style={{...abs(124, 336), display: 'flex', gap: 12}}>
          {TCH.map((s, i) => {
            const on = i === ai;
            const done = ai > i;
            return (
              <div key={s} style={{padding: '10px 14px', borderRadius: 12, fontFamily: F.mono, fontSize: 19, fontWeight: 700, whiteSpace: 'nowrap',
                color: on ? C.amber : done ? C.muted : C.text, border: `1.5px solid ${on ? C.amber : C.line2}`, background: on ? C.amber + '1C' : 'rgba(255,255,255,0.03)',
                transform: `translateY(${on ? -4 : 0}px)`, boxShadow: on ? `0 0 24px ${C.amber}44` : 'none'}}>{s}</div>
            );
          })}
        </div>
        <div style={{...abs(124, 450)}}><Label color={fix > 0.5 ? C.mint : C.muted}>{fix > 0.5 ? 'dist · read (old)' : 'dist · one array, written in place'}</Label></div>
        {[0, 1, 2, 3].map((j) => <div key={j} style={{...abs(cx(j) - 56, 486), width: 112, textAlign: 'center'}}><Label>{j}</Label></div>)}
        {cells.map((ks, j) => {
          const v = vtrack(t, ks);
          const ring = (j === 1 && fresh > 0.3) || (j === 2 && fresh2 > 0.3) ? C.amber : v.c === C.coral ? C.coral : undefined;
          const shake = j === 3 && ban > 0 ? Math.sin(t * 40) * 4 * bump(t, b[5] + 0.1, 0.3, 0.3) : 0;
          return <div key={j} style={{...abs(cx(j) - 56 + shake, 516)}}><Cell v={v.v} c={v.c} pop={v.pop} ring={ring} /></div>;
        })}
      </div>
      <div style={{...abs(124, 640), opacity: clamp01(ban), transform: `scale(${0.85 + 0.15 * ban})`, transformOrigin: 'left center', display: 'flex', gap: 16, alignItems: 'center'}}>
        <Chip c={C.coral} fs={24}>3 flights in one round ✗</Chip>
        <span style={{fontFamily: F.mono, fontSize: 24, color: C.coral}}>0 → 1 → 2 → 3 = 400</span>
      </div>
      {fix > 0.01 && (
        <div style={{opacity: fix, transform: `translateY(${(1 - fix) * 24}px)`}}>
          <div style={{...abs(124, 630)}}><Label color={C.mint}>next · write (copy)</Label></div>
          {nextV.map((v, j) => <div key={j} style={abs(cx(j) - 56, 664)}><Cell v={v} c={v === INF ? C.muted : C.mint} ring={j === 1 ? C.mint : undefined} pop={sp(t, b[6] + 0.3 + j * 0.1)} /></div>)}
          <div style={{...abs(124, 790)}}><Chip c={C.mint} fs={24}>read old, write new: 1 round = 1 flight ✓</Chip></div>
        </div>
      )}
    </>
  );
};
export const gTrap: GFn = (t, b) => {
  const st = gs();
  N(st, '0').ring = C.amber;
  const clear = 1 - tw(t, b[6] + 0.1, 0.4);
  routeAt(st, t, ['e01'], b[2] + 0.3, 0.6, C.amber, clear, true);
  routeAt(st, t, ['e12'], b[3] + 0.6, 0.6, C.coral, clear, true);
  routeAt(st, t, ['e13'], b[4] + 0.7, 0.5, C.cyan, clear * 0.5, false);
  routeAt(st, t, ['e23'], b[4] + 1.8, 0.6, C.coral, clear, true);
  routeAt(st, t, ['e01', 'e12', 'e23'], b[5] + 0.1, 2.0, C.coral, clear, true);
  route(st, ['e01'], 1, C.mint, tw(t, b[6] + 0.3, 0.5), false);
  const vals: Record<string, VKey[]> = {
    '1': [[b[2] + 0.9, '100', C.cyan], [b[6] + 0.3, '100', C.mint]],
    '2': [[b[3] + 1.3, '200', C.coral], [b[6] + 0.1, null]],
    '3': [[b[4] + 1.1, '700', C.cyan], [b[4] + 2.3, '400', C.coral], [b[6] + 0.1, null]],
  };
  Object.entries(vals).forEach(([id, ks]) => { const v = vtrack(t, ks); Object.assign(N(st, id), {value: v.v, valueC: v.c, valuePop: v.pop}); });
  return st;
};

// ───────────────────────── plain Dijkstra
type HS = {at: number; heap: [number, string][]; settled: [string, string, string][]};
const dijStates = (b: number[]): HS[] => [
  {at: b[1] - 0.6, heap: [[0, '0']], settled: []},
  {at: b[1] + 0.6, heap: [[100, '1']], settled: [['0', '0', C.amber]]},
  {at: b[1] + 1.8, heap: [[200, '2'], [700, '3']], settled: [['0', '0', C.amber], ['1', '100', C.cyan]]},
  {at: b[1] + 3.0, heap: [[300, '0'], [400, '3'], [700, '3']], settled: [['0', '0', C.amber], ['1', '100', C.cyan], ['2', '200', C.cyan]]},
  {at: b[2] + 0.3, heap: [[400, '3'], [700, '3']], settled: [['0', '0', C.amber], ['1', '100', C.cyan], ['2', '200', C.cyan]]},
  {at: b[2] + 1.0, heap: [[700, '3']], settled: [['0', '0', C.amber], ['1', '100', C.cyan], ['2', '200', C.cyan], ['3', '400', C.coral]]},
];
export const Dijkstra: React.FC<SP> = ({b, e}) => {
  const t = useT();
  const S = dijStates(b);
  let cur = S[0];
  S.forEach((s) => { if (t >= s.at) cur = s; });
  const show = sp(t, b[1] - 0.6, CALM);
  const tag = sp(t, b[3] + 0.1);
  const st = sp(t, b[4] + 0.2, CALM);
  return (
    <>
      <QuestionHead t={t} n="Last question" q="Why not plain Dijkstra?" at={b[0]} thinkFrom={e[0]} thinkTo={b[1] - 0.6} settle={b[1] - 0.6} />
      <Panel x={110} y={300} w={560} h={470} style={{opacity: show, transform: `translateX(${(1 - show) * -40}px)`, padding: 32}}>
        <Label color={C.amber}>min-heap · (cost, city)</Label>
        <div style={{marginTop: 22, height: 220, display: 'flex', flexDirection: 'column', gap: 12}}>
          {cur.heap.map(([c, n], i) => {
            const k = sp(t, cur.at + i * 0.08);
            return (
              <div key={c + n} style={{display: 'flex', alignItems: 'center', gap: 14, padding: '10px 18px', borderRadius: 12, border: `1.5px solid ${i === 0 ? C.amber : C.line2}`, background: i === 0 ? C.amber + '14' : 'rgba(255,255,255,0.03)', opacity: clamp01(k), transform: `translateX(${(1 - k) * 30}px)`, fontFamily: F.mono, fontSize: 24, fontWeight: 700, color: C.text}}>
                <span style={{color: C.amber, width: 70}}>{c}</span><span style={{color: C.muted}}>city</span><span>{n}</span>
                {i === 0 && <span style={{marginLeft: 'auto', fontFamily: F.sans, fontSize: 15, color: C.amber, letterSpacing: '0.12em'}}>NEXT POP</span>}
              </div>
            );
          })}
        </div>
        <div style={{height: 1, background: C.line, margin: '6px 0 20px'}} />
        <Label>settled (final)</Label>
        <div style={{display: 'flex', gap: 10, marginTop: 16}}>
          {cur.settled.map(([n, c, col]) => (
            <div key={n} style={{padding: '8px 14px', borderRadius: 10, border: `1.5px solid ${col}`, color: col, fontFamily: F.mono, fontSize: 21, fontWeight: 700, background: col + '14'}}>{n} · {c}</div>
          ))}
        </div>
      </Panel>
      <div style={{...abs(1250, 820), transform: `translateX(-50%) scale(${0.8 + 0.2 * tag})`, opacity: clamp01(tag), display: 'flex', gap: 16}}>
        <Chip c={C.coral} fs={24}>400 uses 3 flights &gt; k + 1 = 2 ✗</Chip>
      </div>
      <div style={{...abs(110, 800), opacity: st, transform: `translateY(${(1 - st) * 16}px)`, display: 'flex', alignItems: 'center', gap: 14}}>
        <Label>state must be</Label>
        <span style={{fontFamily: F.mono, fontSize: 30, fontWeight: 700, color: C.text}}>(cost, city, <span style={{color: C.amber}}>stops</span>)</span>
      </div>
    </>
  );
};
export const gDijkstra: GFn = (t, b) => {
  const st = gs();
  const vals: Record<string, VKey[]> = {
    '0': [[b[1] + 0.6, '0', C.amber]],
    '1': [[b[1] + 1.8, '100', C.cyan]],
    '2': [[b[1] + 3.0, '200', C.cyan]],
    '3': [[b[2] + 1.0, '400', C.coral]],
  };
  Object.entries(vals).forEach(([id, ks]) => { const v = vtrack(t, ks); Object.assign(N(st, id), {value: v.v, valueC: v.c, valuePop: v.pop}); });
  N(st, '0').ring = C.amber;
  const recol = tw(t, b[2] + 1.0, 0.4);
  routeAt(st, t, ['e01'], b[1] + 0.9, 0.6, C.cyan, 1 - recol, false);
  routeAt(st, t, ['e12'], b[1] + 2.1, 0.6, C.cyan, 1 - recol, false);
  flash(st, t, 'e13', b[1] + 1.4);
  routeAt(st, t, ['e01', 'e12', 'e23'], b[2] + 0.4, 1.4, C.coral, 1, true);
  Object.assign(N(st, '3'), {ring: C.coral, ringO: tw(t, b[3] + 0.1, 0.4)});
  return st;
};
