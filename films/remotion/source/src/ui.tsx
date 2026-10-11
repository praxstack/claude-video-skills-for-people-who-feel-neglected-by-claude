import React from 'react';
import {C, F, clamp01, tw, sp, track, CALM} from './lib';

export const abs = (x: number, y: number, extra: React.CSSProperties = {}): React.CSSProperties => ({position: 'absolute', left: x, top: y, ...extra});

export const Panel: React.FC<{x: number; y: number; w: number; h?: number; style?: React.CSSProperties; children?: React.ReactNode}> = ({x, y, w, h, style, children}) => (
  <div style={{
    ...abs(x, y), width: w, height: h,
    background: 'linear-gradient(180deg, rgba(24,31,49,0.94), rgba(12,17,28,0.94))',
    border: `1px solid ${C.line}`, borderRadius: 22,
    boxShadow: '0 40px 90px -30px rgba(0,0,0,0.75), inset 0 1px 0 rgba(255,255,255,0.06)',
    ...style,
  }}>{children}</div>
);

export const Label: React.FC<{color?: string; style?: React.CSSProperties; children?: React.ReactNode}> = ({color = C.muted, style, children}) => (
  <div style={{fontFamily: F.sans, fontSize: 15, fontWeight: 700, letterSpacing: '0.18em', textTransform: 'uppercase', color, ...style}}>{children}</div>
);

export const Dots: React.FC = () => (
  <div style={{display: 'flex', gap: 8}}>
    {['#FF5F57', '#FEBC2E', '#28C840'].map((c) => <div key={c} style={{width: 12, height: 12, borderRadius: 6, background: c, opacity: 0.75}} />)}
  </div>
);

// O(n^(k+1)) → O(n<sup>k+1</sup>)
export const Cx: React.FC<{s: string; style?: React.CSSProperties}> = ({s, style}) => {
  const parts = s.split(/\^\(([^)]*)\)/);
  return (
    <span style={{fontFamily: F.mono, fontWeight: 700, ...style}}>
      {parts.map((p, i) => (i % 2 ? <sup key={i} style={{fontSize: '0.62em', marginLeft: 1}}>{p}</sup> : <span key={i}>{p}</span>))}
    </span>
  );
};

export const Chip: React.FC<{c: string; children?: React.ReactNode; style?: React.CSSProperties; fs?: number}> = ({c, children, style, fs = 20}) => (
  <div style={{
    display: 'inline-flex', alignItems: 'center', gap: 10, padding: '8px 18px', borderRadius: 999,
    background: c + '1F', border: `1.5px solid ${c}`, color: c, fontFamily: F.sans, fontWeight: 700, fontSize: fs, whiteSpace: 'nowrap', ...style,
  }}>{children}</div>
);

export const Cell: React.FC<{v: string | null; c?: string; ring?: string; pop?: number; w?: number; h?: number; fs?: number; dim?: number; style?: React.CSSProperties}> = ({v, c = C.text, ring, pop = 1, w = 112, h = 76, fs = 30, dim = 0, style}) => (
  <div style={{
    width: w, height: h, borderRadius: 14, display: 'flex', alignItems: 'center', justifyContent: 'center',
    background: ring ? ring + '1A' : 'rgba(255,255,255,0.035)', border: `2px solid ${ring ?? C.line2}`,
    boxShadow: ring ? `0 0 24px ${ring}55` : 'none', opacity: 1 - dim * 0.65, ...style,
  }}>
    <span style={{fontFamily: F.mono, fontWeight: 700, fontSize: fs, color: c, transform: `scale(${0.55 + 0.45 * pop})`, display: 'inline-block'}}>{v ?? ''}</span>
  </div>
);

// ─────────── syntax colouring
const KW = /^(int|const|for|auto|if|return|vector|while|repeat|in|and|else|min)$/;
export const CODE_COL = {kw: '#C4A7FF', type: '#7DD3FC', num: '#F5B544', com: '#64748B', fn: '#86EFAC', txt: '#E2E8F0', punct: '#94A3B8'};
export const hl = (line: string) => {
  const out: React.ReactNode[] = [];
  const ci = line.indexOf('//');
  const code = ci >= 0 ? line.slice(0, ci) : line;
  const re = /([A-Za-z_][A-Za-z_0-9]*)|(\d+e\d+|\d+)|(\s+)|([^\sA-Za-z_0-9]+)/g;
  let m: RegExpExecArray | null;
  let i = 0;
  while ((m = re.exec(code))) {
    const [tok, id, num, ws] = m;
    let col = CODE_COL.punct;
    if (id) col = KW.test(id) ? (id === 'vector' || id === 'int' || id === 'auto' ? CODE_COL.type : CODE_COL.kw) : id === 'findCheapestPrice' || id === 'dfs' || id === 'solve' ? CODE_COL.fn : CODE_COL.txt;
    else if (num) col = CODE_COL.num;
    else if (ws) col = CODE_COL.txt;
    out.push(<span key={i++} style={{color: col}}>{tok}</span>);
  }
  if (ci >= 0) out.push(<span key={i++} style={{color: CODE_COL.com, fontStyle: 'italic'}}>{line.slice(ci)}</span>);
  return out;
};

// ─────────── input card (problem chapter)
export const INPUT_LINES: [string, string][] = [
  ['n', '4'], ['flights', '['], ['', '[0, 1, 100],'], ['', '[1, 2, 100],'], ['', '[2, 0, 100],'], ['', '[1, 3, 600],'], ['', '[2, 3, 200],'], ['', ']'],
  ['src', '0'], ['dst', '3'], ['k', '1'],
];
export const INPUT = {x: 100, y: 190, w: 640, lineH: 47, top: 92, padX: 40, fs: 27};

const RowTokens: React.FC<{s: string}> = ({s}) => {
  // [a, b, price],
  const m = s.match(/^\[(\d), (\d), (\d+)\],$/);
  if (!m) return <span style={{color: C.muted}}>{s}</span>;
  return (
    <span>
      <span style={{color: C.muted}}>[</span><span style={{color: C.text}}>{m[1]}</span><span style={{color: C.muted}}>, </span>
      <span style={{color: C.text}}>{m[2]}</span><span style={{color: C.muted}}>, </span>
      <span style={{color: C.amber}}>{m[3]}</span><span style={{color: C.muted}}>],</span>
    </span>
  );
};

export const InputCard: React.FC<{hy0: number; hy1: number; ho: number; children?: React.ReactNode}> = ({hy0, hy1, ho, children}) => {
  const {x, y, w, lineH, top, padX, fs} = INPUT;
  const h = top + INPUT_LINES.length * lineH + 30;
  return (
    <Panel x={x} y={y} w={w} h={h}>
      <div style={{...abs(28, 26), display: 'flex', alignItems: 'center', gap: 22}}>
        <Dots /><Label>input · example 1</Label>
      </div>
      <div style={{...abs(0, 70), width: w, height: 1, background: C.line}} />
      <div style={{
        ...abs(14, top + hy0 * lineH - 3), width: w - 28, height: (hy1 - hy0 + 1) * lineH + 6, borderRadius: 10, opacity: ho,
        background: 'linear-gradient(90deg, rgba(245,181,68,0.18), rgba(245,181,68,0.05))', borderLeft: `3px solid ${C.amber}`,
      }} />
      {INPUT_LINES.map(([k, v], i) => (
        <div key={i} style={{...abs(padX, top + i * lineH), height: lineH, display: 'flex', alignItems: 'center', fontFamily: F.mono, fontSize: fs, whiteSpace: 'pre'}}>
          {k ? <>
            <span style={{color: C.cyan, width: 8 * fs * 0.6, display: 'inline-block'}}>{k}</span>
            <span style={{color: C.muted}}>= </span>
            <span style={{color: v === '[' ? C.muted : C.text}}>{v}</span>
          </> : <span style={{paddingLeft: v === ']' ? 0 : 2 * fs * 0.6}}><RowTokens s={v} /></span>}
        </div>
      ))}
      {children}
    </Panel>
  );
};

// ─────────── C++ code card
export const CPP = [
  'int findCheapestPrice(int n, vector<vector<int>>& flights,',
  '                      int src, int dst, int k) {',
  '    const int INF = 1e9;',
  '    vector<int> dist(n, INF);',
  '    dist[src] = 0;',
  '    for (int round = 0; round <= k; ++round) {  // k stops = k+1 flights',
  '        vector<int> next = dist;                // read old, write new',
  '        for (auto& f : flights) {',
  '            int u = f[0], v = f[1], w = f[2];',
  '            if (dist[u] != INF && dist[u] + w < next[v])',
  '                next[v] = dist[u] + w;',
  '        }',
  '        dist = next;',
  '    }',
  '    return dist[dst] == INF ? -1 : dist[dst];',
  '}',
];
export const CODE = {x: 64, y: 140, w: 1100, top: 84, lineH: 40, fs: 21.5};

export const CodeCard: React.FC<{t: number; reveal: number; hy0: number; hy1: number; ho: number; dim?: number; children?: React.ReactNode}> = ({reveal, hy0, hy1, ho, dim = 0, children}) => {
  const {x, y, w, top, lineH, fs} = CODE;
  const h = top + CPP.length * lineH + 28;
  return (
    <Panel x={x} y={y} w={w} h={h}>
      <div style={{...abs(28, 26), display: 'flex', alignItems: 'center', gap: 22}}>
        <Dots /><Label>solution.cpp</Label>
        <Label color={C.amber} style={{marginLeft: 12}}>bellman-ford · k + 1 rounds</Label>
      </div>
      <div style={{...abs(0, 70), width: w, height: 1, background: C.line}} />
      <div style={{opacity: 1 - dim * 0.75}}>
        <div style={{
          ...abs(12, top + hy0 * lineH - 2), width: w - 24, height: (hy1 - hy0 + 1) * lineH + 4, borderRadius: 8, opacity: ho,
          background: 'linear-gradient(90deg, rgba(245,181,68,0.17), rgba(245,181,68,0.04))', borderLeft: `3px solid ${C.amber}`,
        }} />
        {CPP.map((ln, i) => {
          const r = clamp01(reveal * CPP.length - i);
          return (
            <div key={i} style={{...abs(22, top + i * lineH), height: lineH, display: 'flex', alignItems: 'center', fontFamily: F.mono, fontSize: fs, whiteSpace: 'pre', opacity: r, transform: `translateX(${(1 - r) * -14}px)`}}>
              <span style={{color: C.faint, width: 46, display: 'inline-block', textAlign: 'right', marginRight: 22}}>{i + 1}</span>
              {hl(ln)}
            </div>
          );
        })}
      </div>
      {children}
    </Panel>
  );
};

// ─────────── question header with a "think" ring
export const QuestionHead: React.FC<{t: number; n: string; q: string; at: number; thinkFrom?: number; thinkTo?: number; y?: number; fs?: number; settle?: number}> = ({t, n, q, at, thinkFrom, thinkTo, y = 150, fs = 64, settle}) => {
  const a = sp(t, at, CALM);
  const words = q.split(' ');
  const think = thinkFrom != null && thinkTo != null ? clamp01((t - thinkFrom) / (thinkTo - thinkFrom)) : 0;
  const thinkO = thinkFrom != null ? tw(t, thinkFrom, 0.3) * (1 - tw(t, thinkTo! + 0.1, 0.4)) : 0;
  const sc = settle != null ? 1 - 0.18 * sp(t, settle, CALM) : 1;
  const yy = settle != null ? y - 30 * sp(t, settle, CALM) : y;
  return (
    <div style={{...abs(0, yy), width: 1920, display: 'flex', flexDirection: 'column', alignItems: 'center', transform: `scale(${sc})`, transformOrigin: '50% 0%'}}>
      <div style={{display: 'flex', alignItems: 'center', gap: 18, opacity: a}}>
        <Label color={C.amber}>{n}</Label>
        {thinkO > 0 && (
          <div style={{display: 'flex', alignItems: 'center', gap: 10, opacity: thinkO}}>
            <svg width={28} height={28}>
              <circle cx={14} cy={14} r={11} stroke={C.line2} strokeWidth={3} fill="none" />
              <circle cx={14} cy={14} r={11} stroke={C.amber} strokeWidth={3} fill="none" strokeDasharray={`${69.1 * think} 69.1`} transform="rotate(-90 14 14)" strokeLinecap="round" />
            </svg>
            <Label color={C.muted}>pause and think</Label>
          </div>
        )}
      </div>
      <div style={{marginTop: 18, maxWidth: 1560, textAlign: 'center', fontFamily: F.serif, fontStyle: 'italic', fontSize: fs, lineHeight: 1.12, color: C.text}}>
        {words.map((w, i) => {
          const k = sp(t, at + 0.15 + i * 0.045, CALM);
          return <span key={i} style={{display: 'inline-block', opacity: k, transform: `translateY(${(1 - k) * 22}px)`, marginRight: '0.26em'}}>{w}</span>;
        })}
      </div>
    </div>
  );
};

export const hlTrack = (t: number, keys: [number, number, number][]) => ({
  hy0: track(t, keys.map(([tt, a]) => [tt, a] as [number, number])),
  hy1: track(t, keys.map(([tt, , b]) => [tt, b] as [number, number])),
});
