import React from 'react';
import {useCurrentFrame} from 'remotion';
import {C, F, FPS, tw, sp, track, vtrack, CALM, clamp01, bump, VKey} from './lib';
import {abs, Panel, Label, Chip, Cell, Cx, hl, CodeCard, CODE, hlTrack} from './ui';
import {gs, E, N, route, routeAt, flash} from './graph';
import type {SP, GFn} from './scenes1';

const useT = () => useCurrentFrame() / FPS;
const INF = '∞';

// ───────────────────────── approaches
type App = {short: string; name: string; idea: string; time: string; space: string; tc: string; code: string[]; insight: string};
const APPS: App[] = [
  {short: 'Brute-force DFS', name: 'Brute-force DFS', idea: 'Try every route of up to k + 1 flights.', time: 'O(n^(k+1))', space: 'O(k)', tc: C.coral, code: [
    'dfs(city, left, cost):',
    '  if city == dst: best = min(best, cost)',
    '  if left == 0: return',
    '  for (next, w) in adj[city]:',
    '    dfs(next, left - 1, cost + w)',
  ], insight: 'Waste: the same (city, flights left) is solved again and again. Cache it.'},
  {short: 'DFS + memo', name: 'DFS + memo', idea: 'The cheapest cost from (city, flights left) never changes. Solve each state once.', time: 'O(k·E)', space: 'O(n·k)', tc: C.cyan, code: [
    'solve(city, left):',
    '  if city == dst: return 0',
    '  if left == 0: return INF',
    '  if memo[city][left] known: return it',
    '  memo[city][left] = min over (next, w) of',
    '                     w + solve(next, left - 1)',
  ], insight: 'Recursion works top-down. Process one flight-level at a time instead.'},
  {short: 'BFS by levels', name: 'BFS by levels', idea: 'Level i holds the cities reachable with i flights. Stop after k + 1 levels.', time: 'O(k·E)', space: 'O(n + E)', tc: C.cyan, code: [
    'best[src] = 0; level = {(src, 0)}',
    'repeat k + 1 times:',
    '  for (u, cost) in level:',
    '    for (v, w) in adj[u]:',
    '      if cost + w < best[v]:',
    '        best[v] = cost + w; push (v, cost + w)',
  ], insight: 'Want the cheapest city first? Use a heap, but carry the stops.'},
  {short: 'Dijkstra + stops', name: 'Dijkstra with stops', idea: 'Heap of (cost, city, stops). Stops are part of the state.', time: 'O(E·k·log(E·k))', space: 'O(n·k)', tc: C.violet, code: [
    'push (0, src, 0)',
    'while heap: (c, u, s) = pop min',
    '  if u == dst: return c',
    '  if s > k or s >= fewest[u]: continue',
    '  fewest[u] = s',
    '  for (v, w) in adj[u]: push (c + w, v, s + 1)',
  ], insight: 'The heap costs a log factor. Drop the ordering and just run rounds.'},
  {short: 'Bellman-Ford', name: 'Bellman-Ford, k + 1 rounds', idea: 'Round i relaxes every flight using the costs from round i − 1.', time: 'O(k·E)', space: 'O(n)', tc: C.mint, code: [
    'dist[src] = 0',
    'repeat k + 1 times:',
    '  next = copy of dist',
    '  for (u, v, w) in flights:',
    '    next[v] = min(next[v], dist[u] + w)',
    '  dist = next',
  ], insight: 'Interview pick: shortest code, linear memory, easy to prove.'},
];

const Ladder: React.FC<{t: number; cur: number; pickAt?: number}> = ({t, cur, pickAt}) => (
  <>
    {APPS.map((a, i) => {
      const y = 180 + i * 138;
      if (i > cur) return <div key={i} style={{...abs(100, y), width: 620, height: 120, borderRadius: 20, border: `1.5px dashed ${C.line2}`, opacity: 0.45}} />;
      const k = i === cur ? sp(t, 0.15, CALM) : 1;
      const on = i === cur;
      const pick = pickAt != null && i === 4 ? sp(t, pickAt) : 0;
      return (
        <div key={i} style={{...abs(100, y), width: 620, height: 120, borderRadius: 20, padding: '0 26px', display: 'flex', alignItems: 'center', gap: 22,
          background: on ? 'linear-gradient(90deg, rgba(245,181,68,0.13), rgba(20,27,43,0.95))' : 'rgba(20,27,43,0.9)', border: `1.5px solid ${on ? C.amber : C.line2}`,
          opacity: k * (on ? 1 : 0.62), transform: `translateX(${(1 - k) * -50}px)`, boxShadow: on ? `0 0 40px -10px ${C.amber}66` : 'none'}}>
          <div style={{width: 50, height: 50, borderRadius: 25, flexShrink: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: F.mono, fontWeight: 700, fontSize: 24, color: on ? '#141006' : C.text, background: on ? C.amber : 'rgba(255,255,255,0.06)'}}>{i + 1}</div>
          <div>
            <div style={{fontFamily: F.sans, fontWeight: 700, fontSize: 27, color: C.text}}>{a.short}</div>
            <div style={{display: 'flex', gap: 16, marginTop: 8, fontSize: 18}}>
              <span style={{color: C.muted, fontFamily: F.sans, fontWeight: 600}}>T <Cx s={a.time} style={{color: a.tc}} /></span>
              <span style={{color: C.muted, fontFamily: F.sans, fontWeight: 600}}>S <Cx s={a.space} style={{color: C.text}} /></span>
            </div>
          </div>
          {pick > 0 && <div style={{marginLeft: 'auto', opacity: clamp01(pick), transform: `scale(${0.6 + 0.4 * pick})`}}><Chip c={C.amber} fs={16} style={{letterSpacing: '0.14em'}}>PICK</Chip></div>}
        </div>
      );
    })}
  </>
);

const Spotlight: React.FC<{t: number; i: number; cxAt: number; inAt: number; d: number; exit: boolean}> = ({t, i, cxAt, inAt, d, exit}) => {
  const a = APPS[i];
  const k = sp(t, 0.05, CALM) * (exit ? 1 - tw(t, d - 0.45, 0.4) : 1);
  const cx = sp(t, cxAt, CALM);
  const ins = sp(t, inAt, CALM);
  return (
    <Panel x={790} y={180} w={1030} h={690} style={{opacity: k, transform: `translateY(${(1 - k) * 30}px)`, padding: '36px 44px'}}>
      <Label color={C.amber}>approach {i + 1} of 5</Label>
      <div style={{fontFamily: F.sans, fontWeight: 800, fontSize: 52, letterSpacing: '-0.02em', color: C.text, marginTop: 10}}>{a.name}</div>
      <div style={{fontFamily: F.sans, fontSize: 25, color: C.muted, marginTop: 10, lineHeight: 1.35, maxWidth: 930}}>{a.idea}</div>
      <div style={{marginTop: 24, padding: '18px 26px', borderRadius: 14, background: 'rgba(0,0,0,0.28)', border: `1px solid ${C.line}`}}>
        {a.code.map((ln, j) => {
          const r = tw(t, 0.4 + j * 0.13, 0.4);
          return <div key={j} style={{fontFamily: F.mono, fontSize: 21, lineHeight: '34px', whiteSpace: 'pre', opacity: r, transform: `translateX(${(1 - r) * -10}px)`}}>{hl(ln)}</div>;
        })}
      </div>
      <div style={{display: 'flex', gap: 18, marginTop: 24, opacity: cx, transform: `translateY(${(1 - cx) * 14}px)`}}>
        <Chip c={a.tc} fs={26}><span style={{fontSize: 18, letterSpacing: '0.12em'}}>TIME</span><Cx s={a.time} /></Chip>
        <Chip c={C.text} fs={26}><span style={{fontSize: 18, letterSpacing: '0.12em'}}>SPACE</span><Cx s={a.space} /></Chip>
      </div>
      <div style={{...abs(44, 690 - 74), display: 'flex', alignItems: 'center', gap: 14, opacity: ins, transform: `translateX(${(1 - ins) * -16}px)`}}>
        <span style={{fontSize: 26, color: i === 4 ? C.amber : C.cyan}}>{i === 4 ? '★' : '→'}</span>
        <span style={{fontFamily: F.sans, fontSize: 23, fontWeight: 600, color: i === 4 ? C.amber : C.cyan}}>{a.insight}</span>
      </div>
    </Panel>
  );
};

const mkApp = (i: number): React.FC<SP> => ({b, d}) => {
  const t = useT();
  const cxAt = b[1] + 0.2;
  const inAt = i === 0 ? b[2] + 0.1 : b[1] + 1.6;
  return (
    <>
      <Ladder t={t} cur={i} pickAt={i === 4 ? b[1] + 2.4 : undefined} />
      <Spotlight t={t} i={i} cxAt={cxAt} inAt={inAt} d={d} exit={i < 4} />
    </>
  );
};
export const A1 = mkApp(0), A2 = mkApp(1), A3 = mkApp(2), A4 = mkApp(3), A5 = mkApp(4);

export const Table: React.FC<SP> = ({b}) => {
  const t = useT();
  const x = 300, w = 1320, y = 200;
  const tie = tw(t, b[0] + 1.8, 0.5), mem = tw(t, b[0] + 3.0, 0.5);
  return (
    <div style={{...abs(x, y), width: w}}>
      <div style={{display: 'flex', padding: '0 40px', height: 60, alignItems: 'center', opacity: sp(t, 0.1, CALM)}}>
        <Label style={{width: 600}}>approach</Label><Label style={{width: 360}}>time</Label><Label>space</Label>
      </div>
      {APPS.map((a, i) => {
        const k = sp(t, 0.25 + i * 0.12, CALM);
        const pick = i === 4;
        const tieOn = (i === 1 || i === 2 || i === 4) && tie > 0;
        return (
          <div key={i} style={{display: 'flex', alignItems: 'center', height: 92, padding: '0 40px', marginBottom: 10, borderRadius: 18,
            background: pick ? 'linear-gradient(90deg, rgba(245,181,68,0.16), rgba(245,181,68,0.04))' : 'rgba(255,255,255,0.025)', border: `1.5px solid ${pick ? C.amber : C.line}`,
            opacity: k, transform: `translateY(${(1 - k) * 24}px)`}}>
            <div style={{width: 600, display: 'flex', alignItems: 'center', gap: 18}}>
              <span style={{fontFamily: F.mono, fontWeight: 700, fontSize: 22, color: pick ? C.amber : C.faint}}>{i + 1}</span>
              <span style={{fontFamily: F.sans, fontWeight: 700, fontSize: 30, color: C.text}}>{a.short}</span>
              {pick && <Chip c={C.amber} fs={15} style={{letterSpacing: '0.14em', padding: '5px 12px'}}>INTERVIEW PICK</Chip>}
            </div>
            <div style={{width: 360}}>
              <span style={{padding: '4px 10px', borderRadius: 8, background: tieOn ? `rgba(92,200,255,${0.16 * tie})` : 'transparent'}}><Cx s={a.time} style={{fontSize: 28, color: a.tc}} /></span>
            </div>
            <div><span style={{padding: '4px 10px', borderRadius: 8, background: pick ? `rgba(74,222,128,${0.2 * mem})` : 'transparent'}}><Cx s={a.space} style={{fontSize: 28, color: pick ? C.mint : C.text}} /></span></div>
          </div>
        );
      })}
      <div style={{marginTop: 18, fontFamily: F.sans, fontSize: 21, color: C.muted, opacity: tw(t, b[0] + 1.0, 0.5)}}>n = cities, E = flights, k = max stops</div>
    </div>
  );
};

// ───────────────────────── code + dry run
const ARR = {x: 1220, y: 568, w: 620, h: 316};
const ArraysPanel: React.FC<{t: number; o: number; dist: VKey[][]; next: VKey[][]; nextO: number; status: [number, string, string][]; rings?: (string | undefined)[]}> = ({t, o, dist, next, nextO, status, rings = []}) => {
  let st = status[0];
  status.forEach((s) => { if (t >= s[0]) st = s; });
  const sk = sp(t, st[0], CALM);
  const cx = (j: number) => 132 + j * 116;
  return (
    <Panel x={ARR.x} y={ARR.y} w={ARR.w} h={ARR.h} style={{opacity: o, transform: `translateY(${(1 - o) * 30}px)`}}>
      <div style={{...abs(28, 22), right: 28, height: 40, display: 'flex', alignItems: 'center', fontFamily: F.mono, fontSize: 20, fontWeight: 700, color: st[2], opacity: clamp01(sk), transform: `translateY(${(1 - sk) * 8}px)`, whiteSpace: 'nowrap'}}>{st[1]}</div>
      <div style={{...abs(0, 72), width: ARR.w, height: 1, background: C.line}} />
      {[0, 1, 2, 3].map((j) => <div key={j} style={{...abs(cx(j), 86), width: 100, textAlign: 'center'}}><Label>{j}</Label></div>)}
      <div style={{...abs(28, 140), fontFamily: F.mono, fontWeight: 700, fontSize: 24, color: C.text}}>dist</div>
      <div style={{...abs(28, 226), fontFamily: F.mono, fontWeight: 700, fontSize: 24, color: C.text, opacity: nextO}}>next</div>
      {dist.map((ks, j) => { const v = vtrack(t, ks); return <div key={j} style={abs(cx(j), 118)}><Cell v={v.v} c={v.c} pop={v.pop} w={100} h={68} fs={26} ring={rings[j]} /></div>; })}
      {next.map((ks, j) => { const v = vtrack(t, ks); return <div key={j} style={{...abs(cx(j), 204), opacity: nextO}}><Cell v={v.v} c={v.c} pop={v.pop} w={100} h={68} fs={26} ring={v.c === C.amber ? C.amber : undefined} /></div>; })}
    </Panel>
  );
};

export const Code: React.FC<SP> = ({b}) => {
  const t = useT();
  const k = sp(t, 0, CALM);
  const reveal = tw(t, 0.3, 2.2, (x) => x);
  const {hy0, hy1} = hlTrack(t, [[0, 2, 4], [b[1], 2, 4], [b[2], 5, 5], [b[3], 6, 6], [b[4], 8, 10], [b[5], 14, 14]]);
  return (
    <div style={{opacity: k, transform: `translateY(${(1 - k) * 30}px)`}}>
      <CodeCard t={t} reveal={reveal} hy0={hy0} hy1={hy1} ho={tw(t, b[1], 0.4)} />
    </div>
  );
};
export const gCode: GFn = () => {
  const st = gs();
  Object.assign(N(st, '0'), {ring: C.amber, ringO: 0.7});
  Object.assign(N(st, '3'), {ring: C.mint, ringO: 0.7});
  return st;
};

const D0 = (b: number[]): VKey[][] => [[[b[0] + 0.3, '0', C.text]], [[b[0] + 0.4, INF, C.muted], [b[4] + 0.4, '100', C.cyan]], [[b[0] + 0.5, INF, C.muted]], [[b[0] + 0.6, INF, C.muted]]];
const N0 = (b: number[]): VKey[][] => [[[b[1] + 0.3, '0', C.text]], [[b[1] + 0.4, INF, C.muted], [b[2] + 1.4, '100', C.amber], [b[4] + 0.4, '100', C.text]], [[b[1] + 0.5, INF, C.muted]], [[b[1] + 0.6, INF, C.muted]]];
export const Dry0: React.FC<SP> = ({b}) => {
  const t = useT();
  const {hy0, hy1} = hlTrack(t, [[0, 14, 14], [b[0], 3, 4], [b[1], 5, 6], [b[2], 9, 10], [b[3], 9, 9], [b[4], 12, 12]]);
  return (
    <>
      <CodeCard t={t} reveal={1} hy0={hy0} hy1={hy1} ho={1} />
      <ArraysPanel t={t} o={sp(t, b[0], CALM)} dist={D0(b)} next={N0(b)} nextO={tw(t, b[1] + 0.2, 0.4)} status={[
        [b[0], 'start: dist[src] = 0', C.text],
        [b[1], 'round 0 · next = copy of dist', C.amber],
        [b[2], '0 → 1:  0 + 100 < ∞   ✓', C.mint],
        [b[3], 'u still ∞ in dist  →  skip', C.slate],
        [b[4], 'dist = next', C.cyan],
      ]} />
    </>
  );
};
export const gDry0: GFn = (t, b) => {
  const st = gs();
  const vals: Record<string, VKey[]> = {
    '0': [[b[0] + 0.3, '0', C.text]],
    '1': [[b[0] + 0.4, INF, C.muted], [b[4] + 0.4, '100', C.cyan]],
    '2': [[b[0] + 0.5, INF, C.muted]],
    '3': [[b[0] + 0.6, INF, C.muted]],
  };
  Object.entries(vals).forEach(([id, ks]) => { const v = vtrack(t, ks); Object.assign(N(st, id), {value: v.v, valueC: v.c, valuePop: v.pop}); });
  routeAt(st, t, ['e01'], b[2] + 0.4, 1.0, C.amber, 1 - tw(t, b[3], 0.5));
  ['e12', 'e20', 'e13', 'e23'].forEach((id, i) => flash(st, t, id, b[3] + 0.3 + i * 0.6));
  return st;
};

const D1 = (b: number[]): VKey[][] => [[[0, '0', C.text]], [[0, '100', C.text]], [[0, INF, C.muted], [b[5] + 0.4, '200', C.cyan]], [[0, INF, C.muted], [b[5] + 0.5, '700', C.cyan]]];
const N1 = (b: number[]): VKey[][] => [[[0, '0', C.text]], [[0, '100', C.text]], [[0, INF, C.muted], [b[1] + 1.2, '200', C.amber], [b[5] + 0.4, '200', C.text]], [[0, INF, C.muted], [b[3] + 1.2, '700', C.amber], [b[5] + 0.4, '700', C.text]]];
export const Dry1: React.FC<SP> = ({b}) => {
  const t = useT();
  const {hy0, hy1} = hlTrack(t, [[0, 12, 12], [b[0], 5, 6], [b[0] + 1.6, 9, 9], [b[1], 9, 10], [b[2], 9, 9], [b[3], 9, 10], [b[4], 9, 9], [b[5], 12, 12]]);
  const r2 = Math.max(bump(t, b[2] + 0.3, 2.2, 0.4), bump(t, b[4] + 0.3, 2.6, 0.4));
  return (
    <>
      <CodeCard t={t} reveal={1} hy0={hy0} hy1={hy1} ho={1} />
      <ArraysPanel t={t} o={1} dist={D1(b)} next={N1(b)} nextO={1} rings={[undefined, undefined, r2 > 0.3 ? C.coral : undefined, undefined]} status={[
        [0, 'dist = next', C.cyan],
        [b[0], 'round 1 · 0 → 1:  100, not < 100', C.slate],
        [b[1], '1 → 2:  100 + 100 = 200   ✓', C.mint],
        [b[2], '2 → 0:  old dist[2] = ∞  →  skip', C.coral],
        [b[3], '1 → 3:  100 + 600 = 700   ✓', C.mint],
        [b[4], '2 → 3:  old dist[2] = ∞  →  skip', C.coral],
        [b[5], 'dist = next', C.cyan],
      ]} />
    </>
  );
};
export const gDry1: GFn = (t, b) => {
  const st = gs();
  const vals: Record<string, VKey[]> = {
    '0': [[0, '0', C.text]], '1': [[0, '100', C.text]],
    '2': [[0, INF, C.muted], [b[5] + 0.4, '200', C.cyan]],
    '3': [[0, INF, C.muted], [b[5] + 0.5, '700', C.cyan]],
  };
  Object.entries(vals).forEach(([id, ks]) => { const v = vtrack(t, ks); Object.assign(N(st, id), {value: v.v, valueC: v.c, valuePop: v.pop, valuePop2: 0} as any); });
  flash(st, t, 'e01', b[0] + 0.4);
  const fade = 1 - tw(t, b[5], 0.5);
  routeAt(st, t, ['e12'], b[1] + 0.2, 1.0, C.amber, fade);
  flash(st, t, 'e20', b[2] + 0.3, C.coral);
  routeAt(st, t, ['e13'], b[3] + 0.2, 1.0, C.amber, fade);
  flash(st, t, 'e23', b[4] + 0.3, C.coral);
  const r2 = Math.max(bump(t, b[2] + 0.3, 2.2, 0.4), bump(t, b[4] + 0.3, 2.6, 0.4));
  Object.assign(N(st, '2'), {ring: C.coral, ringO: r2});
  return st;
};

export const Answer: React.FC<SP> = ({b}) => {
  const t = useT();
  const {hy0, hy1} = hlTrack(t, [[0, 12, 12], [b[0], 5, 5], [b[1], 14, 14]]);
  const dim = tw(t, b[1] + 0.8, 0.6) * 0.9;
  const ans = sp(t, b[1] + 0.9);
  const cx = sp(t, b[2] + 0.1, CALM);
  const fin: VKey[][] = [[[0, '0', C.text]], [[0, '100', C.text]], [[0, '200', C.text]], [[0, '700', C.text], [b[1] + 0.3, '700', C.amber]]];
  return (
    <>
      <CodeCard t={t} reveal={1} hy0={hy0} hy1={hy1} ho={1} dim={dim} />
      <ArraysPanel t={t} o={1} dist={fin} next={fin} nextO={1 - tw(t, b[0], 0.4)} rings={[undefined, undefined, undefined, t > b[1] + 0.3 ? C.amber : undefined]} status={[
        [0, 'dist = next', C.cyan],
        [b[0], 'round 2 > k  →  stop', C.text],
        [b[1], 'dist[dst] = dist[3] = 700', C.amber],
      ]} />
      <div style={{...abs(CODE.x, 0), width: CODE.w, height: 1080, display: 'flex', alignItems: 'center', justifyContent: 'center', opacity: clamp01(ans * 1.4)}}>
        <Panel x={0} y={0} w={640} style={{position: 'relative', padding: '40px 56px', display: 'flex', flexDirection: 'column', alignItems: 'center', transform: `scale(${0.8 + 0.2 * ans})`, borderColor: C.amber + '66', boxShadow: `0 40px 120px -20px rgba(0,0,0,0.9), 0 0 80px -30px ${C.amber}88`}}>
          <Label color={C.amber}>findCheapestPrice(…) returns</Label>
          <span style={{fontFamily: F.mono, fontWeight: 800, fontSize: 150, lineHeight: 1.1, color: C.amber, textShadow: `0 0 60px ${C.amber}66`}}>700</span>
          <div style={{display: 'flex', gap: 20, marginTop: 14, opacity: cx, transform: `translateY(${(1 - cx) * 16}px)`}}>
            <Chip c={C.mint} fs={28}><span style={{fontSize: 18, letterSpacing: '0.12em'}}>TIME</span><Cx s="O(k·E)" /></Chip>
            <Chip c={C.text} fs={28}><span style={{fontSize: 18, letterSpacing: '0.12em'}}>SPACE</span><Cx s="O(n)" /></Chip>
          </div>
        </Panel>
      </div>
    </>
  );
};
const CODE_KW = '#C4A7FF';
export const gAnswer: GFn = (t, b) => {
  const st = gs();
  const v3 = vtrack(t, [[0, '700', C.text], [b[1] + 0.3, '700', C.amber]]);
  Object.assign(N(st, '0'), {value: '0', valueC: C.text});
  Object.assign(N(st, '1'), {value: '100', valueC: C.text});
  Object.assign(N(st, '2'), {value: '200', valueC: C.text});
  Object.assign(N(st, '3'), {value: v3.v, valueC: v3.c, valuePop: v3.pop, ring: C.amber, ringO: tw(t, b[1] + 0.3, 0.4)});
  routeAt(st, t, ['e01', 'e13'], b[1] + 0.3, 1.6, C.mint);
  return st;
};

// ───────────────────────── outro
export const Outro: React.FC<SP> = ({b, d}) => {
  const t = useT();
  const items = ['k stops = k + 1 flights', 'One round adds one flight', 'Read old, write new'];
  const q = sp(t, b[4] + 0.1, CALM);
  const a = sp(t, b[5] + 0.1);
  const end = tw(t, d - 1.6, 1.0);
  return (
    <div style={{opacity: 1 - end * 0.85}}>
      <div style={{...abs(120, 190), opacity: sp(t, b[0], CALM)}}><Label color={C.amber}>remember</Label></div>
      {items.map((s, i) => {
        const k = sp(t, b[i + 1], CALM);
        return (
          <div key={i} style={{...abs(120, 240 + i * 130), width: 780, height: 108, borderRadius: 20, display: 'flex', alignItems: 'center', gap: 24, padding: '0 30px',
            background: 'rgba(20,27,43,0.92)', border: `1.5px solid ${C.line2}`, opacity: k, transform: `translateX(${(1 - k) * -40}px)`}}>
            <span style={{fontFamily: F.serif, fontStyle: 'italic', fontSize: 64, color: C.amber, width: 40}}>{i + 1}</span>
            <span style={{fontFamily: F.sans, fontWeight: 700, fontSize: 36, color: C.text}}>{s}</span>
          </div>
        );
      })}
      <div style={{...abs(120, 650), width: 780, opacity: q, transform: `translateY(${(1 - q) * 24}px)`, padding: '24px 30px', borderRadius: 20, border: `1.5px solid ${C.amber}`, background: 'linear-gradient(90deg, rgba(245,181,68,0.12), rgba(20,27,43,0.9))'}}>
        <Label color={C.amber}>quick check</Label>
        <div style={{display: 'flex', alignItems: 'baseline', gap: 22, marginTop: 10}}>
          <span style={{fontFamily: F.mono, fontWeight: 700, fontSize: 40, color: C.text}}>k = 2 →</span>
          {a > 0 ? <span style={{fontFamily: F.mono, fontWeight: 800, fontSize: 56, color: C.mint, display: 'inline-block', transform: `scale(${0.6 + 0.4 * a})`, transformOrigin: 'left center'}}>400</span>
            : <span style={{fontFamily: F.mono, fontWeight: 800, fontSize: 56, color: C.faint}}>?</span>}
        </div>
      </div>
      <div style={{...abs(0, 470), width: 1920, textAlign: 'center', opacity: end}}>
        <div style={{fontFamily: F.serif, fontStyle: 'italic', fontSize: 90, color: C.text}}>Cheapest Flights Within <span style={{color: C.amber}}>K</span> Stops</div>
      </div>
    </div>
  );
};
export const gOutro: GFn = (t, b) => {
  const st = gs();
  Object.assign(N(st, '0'), {ring: C.amber, badge: 'START', badgeC: C.amber});
  routeAt(st, t, ['e01', 'e12', 'e23'], b[5] + 0.3, 2.4, C.mint);
  const v = vtrack(t, [[b[5] + 2.6, '400', C.mint]]);
  Object.assign(N(st, '3'), {value: v.v, valueC: v.c, valuePop: v.pop, ring: C.mint, ringO: tw(t, b[5] + 2.6, 0.4)});
  return st;
};
