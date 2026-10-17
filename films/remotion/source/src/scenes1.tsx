import React from 'react';
import {useCurrentFrame} from 'remotion';
import {C, F, FPS, tw, sp, track, vtrack, EIO, CALM, clamp01, bump} from './lib';
import {abs, Panel, Label, Chip, InputCard, INPUT, hlTrack, Cx} from './ui';
import {EX1, EX2, FlightMap, gs, E, N, route, routeAt, edgeGeom, toScreen, GS} from './graph';
import {CAMS, CHAPTERS} from './script';

export type SP = {b: number[]; e: number[]; d: number};
export type GFn = (t: number, b: number[], e: number[], d: number) => GS;
const useT = () => useCurrentFrame() / FPS;
const ALL = ['e01', 'e12', 'e20', 'e13', 'e23'];

// ───────────────────────── Title
export const Title: React.FC<SP> = ({b}) => {
  const t = useT();
  const p = tw(t, 0.15, 3.6, EIO);
  const arc = (u: number) => ({x: (1 - u) ** 2 * 120 + 2 * (1 - u) * u * 900 + u * u * 1800, y: (1 - u) ** 2 * 820 + 2 * (1 - u) * u * 60 + u * u * 600});
  const dots = Array.from({length: 70}, (_, i) => i / 69).filter((u) => u <= p);
  const q = arc(p), q2 = arc(Math.min(1, p + 0.01));
  const ang = (Math.atan2(q2.y - q.y, q2.x - q.x) * 180) / Math.PI;
  const l1 = 'Cheapest Flights';
  return (
    <>
      <svg width={1920} height={1080} style={abs(0, 0)}>
        {dots.map((u, i) => { const a = arc(u); return <circle key={i} cx={a.x} cy={a.y} r={2.6} fill={C.amber} opacity={0.15 + 0.5 * (u / Math.max(p, 0.01))} />; })}
        {p > 0 && p < 1 && (
          <g transform={`translate(${q.x} ${q.y}) rotate(${ang}) scale(2.3)`} opacity={clamp01((1 - p) / 0.08)}>
            <path d="M 16 0 L 5 -3 L -1 -14 L -6 -14 L -2 -3 L -10 -2.5 L -13 -8 L -16 -8 L -14 0 L -16 8 L -13 8 L -10 2.5 L -2 3 L -6 14 L -1 14 L 5 3 Z" fill={C.amber} opacity={0.6} style={{filter: 'blur(6px)'}} />
            <path d="M 16 0 L 5 -3 L -1 -14 L -6 -14 L -2 -3 L -10 -2.5 L -13 -8 L -16 -8 L -14 0 L -16 8 L -13 8 L -10 2.5 L -2 3 L -6 14 L -1 14 L 5 3 Z" fill="#fff" />
          </g>
        )}
      </svg>
      <div style={{...abs(0, 250), width: 1920, display: 'flex', justifyContent: 'center', opacity: sp(t, 0.3, CALM)}}>
        <Chip c={C.amber} fs={17} style={{letterSpacing: '0.16em'}}>LEETCODE 787 · MEDIUM · GRAPHS</Chip>
      </div>
      <div style={{...abs(0, 320), width: 1920, textAlign: 'center', fontFamily: F.serif, fontStyle: 'italic', fontSize: 168, color: C.text, lineHeight: 1}}>
        {l1.split('').map((ch, i) => {
          const k = sp(t, 0.45 + i * 0.035);
          return <span key={i} style={{display: 'inline-block', whiteSpace: 'pre', opacity: clamp01(k), transform: `translateY(${(1 - k) * 60}px)`}}>{ch}</span>;
        })}
      </div>
      <div style={{...abs(0, 520), width: 1920, textAlign: 'center', fontFamily: F.sans, fontWeight: 800, fontSize: 96, letterSpacing: '-0.03em', color: C.text}}>
        {['Within', 'K', 'Stops'].map((w, i) => {
          const k = sp(t, 1.15 + i * 0.12);
          return <span key={i} style={{display: 'inline-block', margin: '0 18px', opacity: clamp01(k), transform: `translateY(${(1 - k) * 40}px) scale(${0.9 + 0.1 * k})`, color: w === 'K' ? C.amber : C.text}}>{w}</span>;
        })}
      </div>
      <div style={{...abs(0, 770), width: 1920, display: 'flex', justifyContent: 'center', gap: 18}}>
        {CHAPTERS.map((c, i) => {
          const k = sp(t, b[1] + 0.9 + i * 0.32, CALM);
          return (
            <div key={c} style={{opacity: k, transform: `translateY(${(1 - k) * 24}px)`, display: 'flex', alignItems: 'center', gap: 12, padding: '14px 24px', borderRadius: 16, border: `1px solid ${C.line2}`, background: 'rgba(255,255,255,0.03)'}}>
              <span style={{fontFamily: F.mono, fontWeight: 700, color: C.amber, fontSize: 20}}>0{i + 1}</span>
              <span style={{fontFamily: F.sans, fontWeight: 600, color: C.text, fontSize: 24}}>{c}</span>
            </div>
          );
        })}
      </div>
    </>
  );
};

// ───────────────────────── Input: n
export const Input: React.FC<SP> = ({b}) => {
  const t = useT();
  const k = sp(t, 0, CALM);
  return (
    <div style={{opacity: k, transform: `translateX(${(1 - k) * -60}px)`}}>
      <InputCard hy0={0} hy1={0} ho={tw(t, b[0], 0.5)} />
    </div>
  );
};
export const gInput: GFn = (t, b) => {
  const st = gs();
  ALL.forEach((id) => (E(st, id).draw = 0));
  ['0', '1', '2', '3'].forEach((id, i) => (N(st, id).show = sp(t, b[1] + 0.2 + i * 0.3)));
  return st;
};

// ───────────────────────── Flights rows → edges
const FL_START = (b: number[]) => ({e01: b[1] + 1.9, e12: b[2] + 0.15, e20: b[2] + 0.7, e13: b[2] + 1.25, e23: b[2] + 1.8} as Record<string, number>);
export const Flights: React.FC<SP> = ({b}) => {
  const t = useT();
  const {hy0, hy1} = hlTrack(t, [[0, 0, 0], [b[0], 2, 6], [b[1], 2, 2], [b[2] + 0.15, 3, 3], [b[2] + 0.7, 4, 4], [b[2] + 1.25, 5, 5], [b[2] + 1.8, 6, 6], [b[2] + 2.6, 2, 6]]);
  const tagO = tw(t, b[0] + 0.4, 0.4) * (1 - tw(t, b[2], 0.4));
  const rowY = INPUT.y + INPUT.top + 2 * INPUT.lineH;
  const cw = INPUT.fs * 0.6;
  const tags: [string, string][] = [['from', C.cyan], ['to', C.mint], ['price', C.amber]];
  // ghost chip flying from row 0 to edge e01
  const g = edgeGeom(EX1.nodes[0], EX1.nodes[1], -38, EX1.R);
  const dest = toScreen(EX1, CAMS.right, g.mid);
  const fly = tw(t, b[1] + 0.9, 1.0, EIO);
  const flyO = tw(t, b[1] + 0.85, 0.15) * (1 - tw(t, b[1] + 1.95, 0.3));
  const sx = INPUT.x + INPUT.padX + 2 * cw + 100, sy = rowY + 22;
  const gx = sx + (dest.x - sx) * fly, gy = sy + (dest.y - sy) * fly - Math.sin(fly * Math.PI) * 90;
  return (
    <>
      <InputCard hy0={hy0} hy1={hy1} ho={1}>
        <div style={{...abs(INPUT.padX + 15 * cw, INPUT.top + 2 * INPUT.lineH), height: INPUT.lineH, display: 'flex', alignItems: 'center', gap: 8, opacity: tagO}}>
          <span style={{color: C.muted, fontSize: 22, marginRight: 4}}>←</span>
          {tags.map(([s, c], i) => {
            const k = sp(t, b[0] + 0.4 + i * 0.18);
            return <div key={s} style={{opacity: clamp01(k), transform: `translateX(${(1 - k) * -10}px)`, fontFamily: F.sans, fontWeight: 700, fontSize: 14, letterSpacing: '0.12em', color: c, textTransform: 'uppercase', padding: '4px 9px', borderRadius: 8, background: c + '22', border: `1px solid ${c}88`}}>{s}</div>;
          })}
        </div>
      </InputCard>
      {flyO > 0 && (
        <div style={{...abs(gx, gy), transform: `translate(-50%,-50%) scale(${1 - 0.25 * fly})`, opacity: flyO, fontFamily: F.mono, fontWeight: 700, fontSize: 26, color: C.amber, padding: '8px 16px', borderRadius: 12, background: '#1A1408', border: `1.5px solid ${C.amber}`, boxShadow: `0 0 30px ${C.amber}55`}}>
          [0, 1, 100]
        </div>
      )}
    </>
  );
};
export const gFlights: GFn = (t, b) => {
  const st = gs();
  const s = FL_START(b);
  ALL.forEach((id) => {
    const d = tw(t, s[id], 0.75, EIO);
    E(st, id).draw = d;
    if (d > 0 && d < 1) st.planes.push({route: [id], t: d, c: C.cyan, o: 1});
  });
  E(st, 'e01').hl = [{c: C.amber, d: tw(t, s.e01, 0.75, EIO), o: 1 - tw(t, b[2], 0.6)}];
  return st;
};

// ───────────────────────── src / dst / k
const startGoal = (st: GS, o0 = 1, o3 = 1) => {
  Object.assign(N(st, '0'), {ring: C.amber, ringO: o0, badge: 'START', badgeC: C.amber, badgeO: o0});
  Object.assign(N(st, '3'), {ring: C.mint, ringO: o3, badge: 'GOAL', badgeC: C.mint, badgeO: o3});
};
export const Sdk: React.FC<SP> = ({b}) => {
  const t = useT();
  const {hy0, hy1} = hlTrack(t, [[0, 2, 6], [b[0], 8, 8], [b[1], 9, 9], [b[2], 10, 10]]);
  const k = sp(t, b[3] + 0.2);
  return (
    <>
      <InputCard hy0={hy0} hy1={hy1} ho={1} />
      <div style={{...abs(1300, 800), transform: `translate(-50%, 0) scale(${0.8 + 0.2 * k})`, opacity: clamp01(k)}}>
        <Chip c={C.mint} fs={24}><span style={{fontFamily: F.mono}}>stops = 1 ≤ k = 1</span><span>✓</span></Chip>
      </div>
    </>
  );
};
export const gSdk: GFn = (t, b) => {
  const st = gs();
  startGoal(st, tw(t, b[0] + 0.2, 0.5), tw(t, b[1] + 0.2, 0.5));
  routeAt(st, t, ['e01', 'e13'], b[2] + 1.0, 2.4, C.amber);
  Object.assign(N(st, '1'), {ring: C.cyan, ringO: tw(t, b[2] + 2.0, 0.4), badge: 'STOP', badgeC: C.cyan, badgeO: tw(t, b[2] + 2.0, 0.4)});
  return st;
};

// ───────────────────────── output
export const Output: React.FC<SP> = ({b}) => {
  const t = useT();
  const {hy0, hy1} = hlTrack(t, [[0, 10, 10]]);
  const k = sp(t, b[0] + 0.1, CALM);
  const k2 = sp(t, b[1] + 0.1);
  const fade = 1 - tw(t, 0, 0.5);
  return (
    <>
      <InputCard hy0={hy0} hy1={hy1} ho={fade} />
      <Panel x={880} y={790} w={840} h={110} style={{opacity: k, transform: `translateY(${(1 - k) * 30}px)`, display: 'flex', alignItems: 'center', padding: '0 34px', gap: 26}}>
        <Label color={C.amber}>return</Label>
        <div style={{fontFamily: F.sans, fontSize: 30, fontWeight: 600, color: C.text}}>cheapest price with ≤ k stops</div>
        <div style={{opacity: clamp01(k2), transform: `scale(${0.7 + 0.3 * k2})`, display: 'flex', alignItems: 'center', gap: 14}}>
          <span style={{fontFamily: F.sans, fontSize: 26, color: C.muted}}>else</span>
          <span style={{fontFamily: F.mono, fontSize: 34, fontWeight: 700, color: C.coral}}>-1</span>
        </div>
      </Panel>
    </>
  );
};
export const gOutput: GFn = (t) => {
  const st = gs();
  startGoal(st);
  const f = 1 - tw(t, 0, 0.7);
  route(st, ['e01', 'e13'], 2, C.amber, f, false);
  Object.assign(N(st, '1'), {ring: C.cyan, ringO: f, badge: 'STOP', badgeC: C.cyan, badgeO: f});
  return st;
};

// ───────────────────────── example 1: two routes
const PathChips: React.FC<{p: string[]; c: string; t: number; t0: number}> = ({p, c, t, t0}) => (
  <div style={{display: 'flex', alignItems: 'center', gap: 10}}>
    {p.map((n, i) => {
      const k = sp(t, t0 + i * 0.35);
      return (
        <React.Fragment key={i}>
          {i > 0 && <span style={{color: C.faint, fontSize: 26, opacity: clamp01(k)}}>→</span>}
          <div style={{width: 50, height: 50, borderRadius: 25, border: `2px solid ${c}`, color: C.text, display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: F.mono, fontWeight: 700, fontSize: 24, opacity: clamp01(k), transform: `scale(${k})`, background: c + '18'}}>{n}</div>
        </React.Fragment>
      );
    })}
  </div>
);
const SumLine: React.FC<{parts: string[]; total: string; c: string; t: number; t0: number; strike?: number}> = ({parts, total, c, t, t0, strike = 0}) => (
  <div style={{position: 'relative', display: 'inline-flex', alignItems: 'baseline', gap: 12, fontFamily: F.mono, fontWeight: 700, fontSize: 34}}>
    {parts.map((p, i) => {
      const k = sp(t, t0 + i * 0.4);
      return <React.Fragment key={i}>{i > 0 && <span style={{color: C.faint, opacity: clamp01(k)}}>+</span>}<span style={{color: C.amber, opacity: clamp01(k), display: 'inline-block', transform: `translateY(${(1 - k) * 12}px)`}}>{p}</span></React.Fragment>;
    })}
    <span style={{color: C.faint, opacity: tw(t, t0 + parts.length * 0.4, 0.3)}}>=</span>
    <span style={{color: c, fontSize: 44, opacity: tw(t, t0 + parts.length * 0.4 + 0.15, 0.3), display: 'inline-block', transform: `scale(${0.6 + 0.4 * sp(t, t0 + parts.length * 0.4 + 0.15)})`}}>{total}</span>
    {strike > 0 && <div style={{position: 'absolute', left: -6, top: '55%', height: 4, width: `${strike * 104}%`, background: C.coral, borderRadius: 2}} />}
  </div>
);
export const Ex1: React.FC<SP> = ({b}) => {
  const t = useT();
  const kA = sp(t, b[1], CALM), kB = sp(t, b[2], CALM);
  const dimB = tw(t, b[2] + 4.0, 0.6);
  const ans = sp(t, b[3] + 0.1);
  return (
    <>
      <div style={{...abs(1160, 175), opacity: sp(t, b[0], CALM)}}>
        <Label color={C.amber}>example 1 · k = 1</Label>
        <div style={{fontFamily: F.serif, fontStyle: 'italic', fontSize: 58, color: C.text, marginTop: 8}}>Which routes reach city 3?</div>
      </div>
      <Panel x={1160} y={330} w={660} h={200} style={{opacity: kA, transform: `translateX(${(1 - kA) * 50}px)`, padding: 28, borderColor: C.mint + '66'}}>
        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
          <PathChips p={['0', '1', '3']} c={C.mint} t={t} t0={b[1] + 0.2} />
          <Chip c={C.mint} fs={19} style={{opacity: tw(t, b[1] + 3.6, 0.4)}}>1 stop · allowed ✓</Chip>
        </div>
        <div style={{marginTop: 28}}><SumLine parts={['100', '600']} total="700" c={C.mint} t={t} t0={b[1] + 1.2} /></div>
      </Panel>
      <Panel x={1160} y={556} w={660} h={200} style={{opacity: kB * (1 - dimB * 0.45), transform: `translateX(${(1 - kB) * 50}px)`, padding: 28, borderColor: C.coral + '66'}}>
        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
          <PathChips p={['0', '1', '2', '3']} c={C.coral} t={t} t0={b[2] + 0.2} />
          <Chip c={C.coral} fs={19} style={{opacity: tw(t, b[2] + 3.4, 0.4)}}>2 stops · over k ✗</Chip>
        </div>
        <div style={{marginTop: 28}}><SumLine parts={['100', '100', '200']} total="400" c={C.coral} t={t} t0={b[2] + 1.4} strike={tw(t, b[2] + 4.0, 0.5)} /></div>
      </Panel>
      <div style={{...abs(1160, 790), opacity: clamp01(ans), transform: `scale(${0.8 + 0.2 * ans})`, transformOrigin: 'left center', display: 'flex', alignItems: 'center', gap: 20}}>
        <Label color={C.muted}>answer</Label>
        <span style={{fontFamily: F.mono, fontWeight: 800, fontSize: 64, color: C.amber, textShadow: `0 0 40px ${C.amber}66`}}>700</span>
      </div>
    </>
  );
};
export const gEx1: GFn = (t, b) => {
  const st = gs();
  startGoal(st);
  const oA = track(t, [[0, 1], [b[2], 0.3], [b[3], 1]]);
  const oB = track(t, [[0, 1], [b[3], 0.2]]);
  routeAt(st, t, ['e01', 'e13'], b[1] + 0.3, 2.6, C.mint, oA);
  routeAt(st, t, ['e01', 'e12', 'e23'], b[2] + 0.3, 3.2, C.coral, oB);
  const v = vtrack(t, [[b[1] + 2.9, '700', C.mint], [b[3] + 0.1, '700', C.amber]]);
  Object.assign(N(st, '3'), {value: v.v, valueC: v.c, valuePop: v.pop});
  return st;
};

// ───────────────────────── k changes + example 2
export const Ex2: React.FC<SP> = ({b}) => {
  const t = useT();
  const kin = sp(t, 0, CALM) * (1 - tw(t, b[3] - 0.1, 0.5));
  const kv = track(t, [[0, 1], [b[1] + 0.1, 2], [b[2] + 0.1, 0]]);
  const ro = vtrack(t, [[0, '700', C.amber], [b[1] + 0.4, '400', C.mint], [b[2] + 0.4, '-1', C.coral]]);
  const segW = 150;
  // example 2
  const e2 = sp(t, b[3], CALM);
  const st2 = gs();
  Object.assign(N(st2, '0'), {ring: C.amber, badge: 'START', badgeC: C.amber});
  Object.assign(N(st2, '2'), {ring: C.mint, badge: 'GOAL', badgeC: C.mint});
  const o1 = track(t, [[0, 1], [b[4], 0.3]]);
  routeAt(st2, t, ['a', 'b'], b[3] + 1.4, 2.2, C.mint, o1);
  routeAt(st2, t, ['c'], b[4] + 0.6, 1.6, C.amber);
  const r1 = sp(t, b[3] + 3.4), r2 = sp(t, b[4] + 2.0);
  return (
    <>
      {kin > 0.01 && (
        <Panel x={1090} y={300} w={700} h={420} style={{opacity: kin, transform: `translateY(${(1 - kin) * 30}px)`, padding: 40}}>
          <Label color={C.amber}>what if k changes?</Label>
          <div style={{position: 'relative', marginTop: 34, width: segW * 3, height: 72, borderRadius: 18, background: 'rgba(255,255,255,0.04)', border: `1px solid ${C.line2}`}}>
            <div style={{...abs(6 + kv * segW, 6), width: segW - 12, height: 60, borderRadius: 14, background: C.amber + '26', border: `2px solid ${C.amber}`}} />
            {[0, 1, 2].map((i) => (
              <div key={i} style={{...abs(i * segW, 0), width: segW, height: 72, display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: F.mono, fontWeight: 700, fontSize: 28, color: Math.abs(kv - i) < 0.5 ? C.amber : C.muted}}>k = {i}</div>
            ))}
          </div>
          <div style={{marginTop: 46, display: 'flex', alignItems: 'baseline', gap: 24}}>
            <Label>answer</Label>
            <span style={{fontFamily: F.mono, fontWeight: 800, fontSize: 92, color: ro.c, display: 'inline-block', transform: `scale(${0.7 + 0.3 * ro.pop})`, transformOrigin: 'left center', textShadow: `0 0 40px ${ro.c}55`}}>{ro.v}</span>
          </div>
          <div style={{fontFamily: F.sans, fontSize: 22, color: C.muted, marginTop: 6, opacity: tw(t, b[2] + 0.6, 0.4)}}>k = 0 means direct flights only, and 0 → 3 doesn’t exist</div>
        </Panel>
      )}
      {e2 > 0.01 && (
        <>
          <div style={{...abs(1090, 190), opacity: e2}}>
            <Label color={C.amber}>example 2 · n = 3 · src 0 → dst 2</Label>
          </div>
          <FlightMap data={EX2} st={st2} cam={{x: 1420, y: 520, s: 0.66 + 0.04 * e2, o: e2}} uid="ex2" />
          <div style={{...abs(1110, 820), display: 'flex', gap: 18}}>
            <div style={{opacity: clamp01(r1), transform: `scale(${0.8 + 0.2 * r1})`}}><Chip c={C.mint} fs={24}><span style={{fontFamily: F.mono}}>k = 1 → 200</span></Chip></div>
            <div style={{opacity: clamp01(r2), transform: `scale(${0.8 + 0.2 * r2})`}}><Chip c={C.amber} fs={24}><span style={{fontFamily: F.mono}}>k = 0 → 500</span></Chip></div>
          </div>
        </>
      )}
    </>
  );
};
export const gEx2: GFn = (t, b) => {
  const st = gs();
  startGoal(st);
  const k0 = tw(t, b[2] + 0.1, 0.5);
  const oA = track(t, [[0, 1], [b[1] + 0.1, 0.25], [b[2] + 0.1, 0]]);
  const oB = track(t, [[0, 0.2], [b[1] + 0.1, 0], [b[2] + 0.1, 0]]);
  route(st, ['e01', 'e13'], 2, C.mint, oA, false);
  route(st, ['e01', 'e12', 'e23'], 3, C.coral, oB, false);
  route(st, ['e01', 'e12', 'e23'], 3, C.mint, bump(t, b[1] + 0.1, b[2] - b[1] - 0.6, 0.4), false);
  ['e12', 'e20', 'e13', 'e23'].forEach((id) => (E(st, id).dim = k0));
  route(st, ['e01'], 1, C.amber, k0, false);
  const v = vtrack(t, [[0, '700', C.amber], [b[1] + 0.4, '400', C.mint], [b[2] + 0.4, '-1', C.coral]]);
  Object.assign(N(st, '3'), {value: v.v, valueC: v.c, valuePop: v.pop});
  return st;
};

// ───────────────────────── chapter card
export const Chapter: React.FC<SP & {n: number}> = ({n}) => {
  const t = useT();
  const k = sp(t, 0.05, CALM), k2 = sp(t, 0.25, CALM);
  const line = tw(t, 0.15, 0.9);
  return (
    <div style={{...abs(0, 0), width: 1920, height: 1080, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center'}}>
      <div style={{fontFamily: F.serif, fontStyle: 'italic', fontSize: 230, lineHeight: 0.9, color: C.amber, opacity: k, transform: `translateY(${(1 - k) * 40}px)`, textShadow: `0 0 60px ${C.amber}44`}}>0{n + 1}</div>
      <div style={{width: 420 * line, height: 2, background: `linear-gradient(90deg, transparent, ${C.amber}, transparent)`, margin: '26px 0'}} />
      <div style={{fontFamily: F.sans, fontWeight: 800, fontSize: 80, letterSpacing: '-0.02em', color: C.text, opacity: k2, transform: `translateY(${(1 - k2) * 30}px)`}}>{['The problem', 'Brute force', 'Building intuition', 'Every approach', 'C++ and a dry run'][n]}</div>
    </div>
  );
};
export const gNone: GFn = () => gs();
export {Cx};
