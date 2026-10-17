import React from 'react';
import {C, F, clamp01, tw, EIO, bump} from './lib';
import type {Cam} from './script';

export type GNode = {id: string; x: number; y: number; vy?: number; by?: number};
export type GEdge = {id: string; from: string; to: string; w: number; bend: number};
export type GData = {W: number; H: number; R: number; nodes: GNode[]; edges: GEdge[]};

// Example 1: n=4, flights=[[0,1,100],[1,2,100],[2,0,100],[1,3,600],[2,3,200]]
export const EX1: GData = {
  W: 1000, H: 640, R: 46,
  nodes: [
    {id: '0', x: 120, y: 320},
    {id: '1', x: 500, y: 115, vy: -80},
    {id: '2', x: 500, y: 525, by: 82},
    {id: '3', x: 880, y: 320},
  ],
  edges: [
    {id: 'e01', from: '0', to: '1', w: 100, bend: -38},
    {id: 'e12', from: '1', to: '2', w: 100, bend: -60},
    {id: 'e20', from: '2', to: '0', w: 100, bend: -38},
    {id: 'e13', from: '1', to: '3', w: 600, bend: -38},
    {id: 'e23', from: '2', to: '3', w: 200, bend: 38},
  ],
};

// Example 2: n=3, flights=[[0,1,100],[1,2,100],[0,2,500]]
export const EX2: GData = {
  W: 1000, H: 640, R: 46,
  nodes: [
    {id: '0', x: 150, y: 430},
    {id: '1', x: 500, y: 140, vy: -80},
    {id: '2', x: 850, y: 430},
  ],
  edges: [
    {id: 'a', from: '0', to: '1', w: 100, bend: -34},
    {id: 'b', from: '1', to: '2', w: 100, bend: -34},
    {id: 'c', from: '0', to: '2', w: 500, bend: 70},
  ],
};

export type Layer = {c: string; d: number; o: number};
export type EdgeS = {draw?: number; dim?: number; hl?: Layer[]};
export type NodeS = {
  show?: number; dim?: number;
  ring?: string; ringO?: number;
  badge?: string; badgeC?: string; badgeO?: number;
  value?: string | null; valueC?: string; valuePop?: number; valueO?: number;
};
export type Plane = {route: string[]; t: number; c: string; o: number};
export type GS = {edges: Record<string, EdgeS>; nodes: Record<string, NodeS>; planes: Plane[]};

export const gs = (): GS => ({edges: {}, nodes: {}, planes: []});
export const E = (st: GS, id: string) => (st.edges[id] = st.edges[id] ?? {});
export const N = (st: GS, id: string) => (st.nodes[id] = st.nodes[id] ?? {});

// highlight a route; p runs 0 → ids.length (+0.3 lets the plane fade after landing)
export const route = (st: GS, ids: string[], p: number, c: string, o = 1, plane = true) => {
  ids.forEach((id, i) => {
    const e = E(st, id);
    e.hl = [...(e.hl ?? []), {c, d: clamp01(p - i), o}];
  });
  const L = ids.length;
  if (plane && p > 0 && p < L + 0.3) {
    st.planes.push({route: ids, t: Math.min(p, L), c, o: o * clamp01(p / 0.12) * clamp01((L + 0.3 - p) / 0.3)});
  }
};
// animated route: starts at t0, lasts dur seconds
export const routeAt = (st: GS, t: number, ids: string[], t0: number, dur: number, c: string, o = 1, plane = true) =>
  route(st, ids, tw(t, t0, dur, EIO) * (ids.length + 0.3), c, o, plane);

export const flash = (st: GS, t: number, id: string, t0: number, c = C.slate) => {
  const e = E(st, id);
  e.hl = [...(e.hl ?? []), {c, d: 1, o: bump(t, t0, 0.5, 0.45) * 0.9}];
};

type Pt = {x: number; y: number};
const towards = (a: Pt, b: Pt, r: number) => {
  const dx = b.x - a.x, dy = b.y - a.y, L = Math.hypot(dx, dy);
  return {x: a.x + (dx / L) * r, y: a.y + (dy / L) * r};
};
export const edgeGeom = (a: Pt, b: Pt, bend: number, R: number) => {
  const dx = b.x - a.x, dy = b.y - a.y, L = Math.hypot(dx, dy);
  const c = {x: (a.x + b.x) / 2 + (-dy / L) * bend, y: (a.y + b.y) / 2 + (dx / L) * bend};
  const s = towards(a, c, R + 5), e = towards(b, c, R + 12);
  const pt = (t: number) => ({
    x: (1 - t) ** 2 * s.x + 2 * (1 - t) * t * c.x + t * t * e.x,
    y: (1 - t) ** 2 * s.y + 2 * (1 - t) * t * c.y + t * t * e.y,
  });
  const tan = (t: number) => ({x: 2 * (1 - t) * (c.x - s.x) + 2 * t * (e.x - c.x), y: 2 * (1 - t) * (c.y - s.y) + 2 * t * (e.y - c.y)});
  let len = 0, prev = pt(0);
  for (let i = 1; i <= 40; i++) { const p = pt(i / 40); len += Math.hypot(p.x - prev.x, p.y - prev.y); prev = p; }
  return {d: `M ${s.x} ${s.y} Q ${c.x} ${c.y} ${e.x} ${e.y}`, pt, tan, len, s, e, mid: pt(0.5)};
};

export const toScreen = (data: GData, cam: Cam, p: Pt) => ({
  x: cam.x + (p.x - data.W / 2) * cam.s,
  y: cam.y + (p.y - data.H / 2) * cam.s,
});

const PLANE = 'M 16 0 L 5 -3 L -1 -14 L -6 -14 L -2 -3 L -10 -2.5 L -13 -8 L -16 -8 L -14 0 L -16 8 L -13 8 L -10 2.5 L -2 3 L -6 14 L -1 14 L 5 3 Z';

const Arrow: React.FC<{g: ReturnType<typeof edgeGeom>; fill: string; o: number}> = ({g, fill, o}) => {
  const tn = g.tan(1);
  const ang = (Math.atan2(tn.y, tn.x) * 180) / Math.PI;
  return <path d="M 4 0 L -10 -7.5 L -6.5 0 L -10 7.5 Z" fill={fill} opacity={o} transform={`translate(${g.e.x} ${g.e.y}) rotate(${ang})`} />;
};

export const FlightMap: React.FC<{data: GData; st: GS; cam: Cam; uid: string; valueSize?: number}> = ({data, st, cam, uid, valueSize = 24}) => {
  if (cam.o <= 0.003) return null;
  const {W, H, R} = data;
  const pos: Record<string, GNode> = Object.fromEntries(data.nodes.map((n) => [n.id, n]));
  const geo = Object.fromEntries(data.edges.map((e) => [e.id, edgeGeom(pos[e.from], pos[e.to], e.bend, R)]));
  const glow = `glow-${uid}`;
  return (
    <div style={{position: 'absolute', left: cam.x - W / 2, top: cam.y - H / 2, width: W, height: H, transform: `scale(${cam.s})`, opacity: Math.min(1, cam.o)}}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{overflow: 'visible'}}>
        <defs>
          <filter id={glow} x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="7" /></filter>
          <radialGradient id={`nf-${uid}`} cx="40%" cy="35%" r="75%">
            <stop offset="0%" stopColor="#222C42" />
            <stop offset="100%" stopColor="#0D1320" />
          </radialGradient>
        </defs>
        {/* base edges */}
        {data.edges.map((e) => {
          const s = st.edges[e.id] ?? {};
          const g = geo[e.id];
          const draw = s.draw ?? 1;
          const op = 1 - (s.dim ?? 0) * 0.8;
          if (draw <= 0) return null;
          return (
            <g key={e.id} opacity={op}>
              <path d={g.d} fill="none" stroke="rgba(148,163,184,0.42)" strokeWidth={2.6} strokeLinecap="round"
                strokeDasharray={`${g.len} ${g.len}`} strokeDashoffset={g.len * (1 - draw)} />
              <Arrow g={g} fill="rgba(148,163,184,0.6)" o={clamp01((draw - 0.92) / 0.08)} />
            </g>
          );
        })}
        {/* highlight layers */}
        {data.edges.map((e) => {
          const s = st.edges[e.id] ?? {};
          const g = geo[e.id];
          return (s.hl ?? []).map((l, i) => l.d > 0 && l.o > 0.01 ? (
            <g key={e.id + i} opacity={l.o}>
              <path d={g.d} fill="none" stroke={l.c} strokeWidth={12} opacity={0.4} filter={`url(#${glow})`}
                strokeDasharray={`${g.len} ${g.len}`} strokeDashoffset={g.len * (1 - l.d)} strokeLinecap="round" />
              <path d={g.d} fill="none" stroke={l.c} strokeWidth={4.5} strokeLinecap="round"
                strokeDasharray={`${g.len} ${g.len}`} strokeDashoffset={g.len * (1 - l.d)} />
              <Arrow g={g} fill={l.c} o={clamp01((l.d - 0.9) / 0.1)} />
            </g>
          ) : null);
        })}
        {/* price tags */}
        {data.edges.map((e) => {
          const s = st.edges[e.id] ?? {};
          const g = geo[e.id];
          const o = clamp01(((s.draw ?? 1) - 0.35) / 0.35) * (1 - (s.dim ?? 0) * 0.8);
          if (o <= 0) return null;
          const top = (s.hl ?? []).filter((l) => l.d > 0.5 && l.o > 0.5).pop();
          const col = top ? top.c : C.muted;
          const w = String(e.w).length * 14 + 28;
          return (
            <g key={e.id + 'p'} opacity={o} transform={`translate(${g.mid.x} ${g.mid.y}) scale(${0.85 + 0.15 * o})`}>
              <rect x={-w / 2} y={-18} width={w} height={36} rx={18} fill="#0A0F1A" stroke={top ? col : C.line2} strokeWidth={1.5} />
              <text y={7} textAnchor="middle" fontFamily={F.mono} fontWeight={700} fontSize={20} fill={top ? col : '#AEB7C7'}>{e.w}</text>
            </g>
          );
        })}
        {/* nodes */}
        {data.nodes.map((n) => {
          const s = st.nodes[n.id] ?? {};
          const show = s.show ?? 1;
          if (show <= 0.001) return null;
          const ringO = s.ring ? s.ringO ?? 1 : 0;
          const badgeO = s.badge ? s.badgeO ?? 1 : 0;
          const bw = (s.badge ?? '').length * 12.5 + 30;
          const by = n.by ?? -82;
          const vy = n.vy ?? 82;
          const valO = s.value != null ? s.valueO ?? 1 : 0;
          const vw = (s.value ?? '').length * valueSize * 0.62 + 30;
          const vh = valueSize + 18;
          const vs = 0.6 + 0.4 * (s.valuePop ?? 1);
          return (
            <g key={n.id} transform={`translate(${n.x} ${n.y})`} opacity={(1 - (s.dim ?? 0) * 0.7)}>
              <g transform={`scale(${show})`} opacity={clamp01(show * 1.4)}>
                {ringO > 0 && <>
                  <circle r={R + 8} fill="none" stroke={s.ring} strokeWidth={12} opacity={0.35 * ringO} filter={`url(#${glow})`} />
                  <circle r={R + 7} fill="none" stroke={s.ring} strokeWidth={3} opacity={ringO} />
                </>}
                <circle r={R} fill={`url(#nf-${uid})`} stroke="rgba(255,255,255,0.2)" strokeWidth={2} />
                <text y={12} textAnchor="middle" fontFamily={F.mono} fontWeight={700} fontSize={34} fill={C.text}>{n.id}</text>
              </g>
              {badgeO > 0 && (
                <g opacity={badgeO} transform={`translate(0 ${by + (1 - badgeO) * 10})`}>
                  <rect x={-bw / 2} y={-17} width={bw} height={34} rx={17} fill={s.badgeC} fillOpacity={0.14} stroke={s.badgeC} strokeWidth={1.5} />
                  <text y={6} textAnchor="middle" fontFamily={F.sans} fontWeight={700} fontSize={16} letterSpacing="0.12em" fill={s.badgeC}>{s.badge}</text>
                </g>
              )}
              {valO > 0 && (
                <g opacity={valO} transform={`translate(0 ${vy}) scale(${vs})`}>
                  <rect x={-vw / 2} y={-vh / 2} width={vw} height={vh} rx={vh / 2} fill="#0B1220" stroke={s.valueC ?? C.text} strokeWidth={2} />
                  <text y={valueSize * 0.36} textAnchor="middle" fontFamily={F.mono} fontWeight={700} fontSize={valueSize} fill={s.valueC ?? C.text}>{s.value}</text>
                </g>
              )}
            </g>
          );
        })}
        {/* planes */}
        {st.planes.map((p, i) => {
          const L = p.route.length;
          const k = Math.min(Math.floor(p.t), L - 1);
          const g = geo[p.route[k]];
          const u = clamp01(p.t - k);
          const q = g.pt(u), tn = g.tan(u);
          const ang = (Math.atan2(tn.y, tn.x) * 180) / Math.PI;
          return (
            <g key={'pl' + i} opacity={p.o} transform={`translate(${q.x} ${q.y}) rotate(${ang})`}>
              <path d={PLANE} fill={p.c} opacity={0.7} filter={`url(#${glow})`} transform="scale(1.3)" />
              <path d={PLANE} fill="#FFFFFF" transform="scale(1.15)" />
            </g>
          );
        })}
      </svg>
    </div>
  );
};

export const tween = tw;
