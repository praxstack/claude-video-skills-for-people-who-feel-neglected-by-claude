import React, {useEffect, useState} from 'react';
import {AbsoluteFill, Sequence, useCurrentFrame, delayRender, continueRender} from 'remotion';
import '@fontsource/inter/400.css';
import '@fontsource/inter/500.css';
import '@fontsource/inter/600.css';
import '@fontsource/inter/700.css';
import '@fontsource/inter/800.css';
import '@fontsource/instrument-serif/400.css';
import '@fontsource/instrument-serif/400-italic.css';
import '@fontsource/jetbrains-mono/400.css';
import '@fontsource/jetbrains-mono/700.css';
import '@fontsource/jetbrains-mono/800.css';
import './fonts/fallback.css';
import durs from './durations.json';
import {buildTimeline, CAMS, CHAPTERS, Cam, TScene} from './script';
import {C, F, FPS, lerp, sp, tw, clamp01} from './lib';
import {EX1, FlightMap, GS} from './graph';
import * as S1 from './scenes1';
import * as S2 from './scenes2';
import * as S3 from './scenes3';

export const TL: TScene[] = buildTimeline(durs as Record<string, number>);
export const TOTAL_F = TL[TL.length - 1].startF + TL[TL.length - 1].durF;

const Ch = (n: number): React.FC<S1.SP> => (p) => <S1.Chapter {...p} n={n} />;
const REG: Record<string, {V: React.FC<S1.SP>; g: S1.GFn}> = {
  title: {V: S1.Title, g: S1.gNone},
  input: {V: S1.Input, g: S1.gInput},
  flights: {V: S1.Flights, g: S1.gFlights},
  sdk: {V: S1.Sdk, g: S1.gSdk},
  output: {V: S1.Output, g: S1.gOutput},
  ex1: {V: S1.Ex1, g: S1.gEx1},
  ex2: {V: S1.Ex2, g: S1.gEx2},
  ch2: {V: Ch(1), g: S1.gNone},
  dfs: {V: S2.Dfs, g: S2.gDfs},
  dfscost: {V: S2.DfsCost, g: S1.gNone},
  ch3: {V: Ch(2), g: S1.gNone},
  q1: {V: S2.Q1, g: S1.gNone},
  q2: {V: S2.Q2, g: S1.gNone},
  layers: {V: S2.Layers, g: S2.gLayers},
  trap: {V: S2.Trap, g: S2.gTrap},
  dijkstra: {V: S2.Dijkstra, g: S2.gDijkstra},
  ch4: {V: Ch(3), g: S1.gNone},
  a1: {V: S3.A1, g: S1.gNone},
  a2: {V: S3.A2, g: S1.gNone},
  a3: {V: S3.A3, g: S1.gNone},
  a4: {V: S3.A4, g: S1.gNone},
  a5: {V: S3.A5, g: S1.gNone},
  table: {V: S3.Table, g: S1.gNone},
  ch5: {V: Ch(4), g: S1.gNone},
  code: {V: S3.Code, g: S3.gCode},
  dry0: {V: S3.Dry0, g: S3.gDry0},
  dry1: {V: S3.Dry1, g: S3.gDry1},
  answer: {V: S3.Answer, g: S3.gAnswer},
  outro: {V: S3.Outro, g: S3.gOutro},
};

const beatsOf = (sc: TScene) => ({b: sc.beats.map((x) => x.at), e: sc.beats.map((x) => x.end), d: sc.dur});
const sceneAt = (f: number) => { let i = 0; TL.forEach((s, k) => { if (f >= s.startF) i = k; }); return i; };

// ───────── camera for the persistent flight map
const CAM_SPRING = {damping: 200, stiffness: 70, mass: 1};
const camEndCache = new Map<number, Cam>();
const camAt = (i: number, t: number): Cam => {
  const sc = TL[i];
  let cur: Cam = i === 0 ? {...CAMS.right, o: 0} : camEnd(i - 1);
  const keys: [number, string][] = [[0, sc.cam], ...(sc.camKeys ?? []).map(([bi, c, dl]) => [sc.beats[bi].at + (dl ?? 0), c] as [number, string])];
  for (const [kt, name] of keys) {
    if (t < kt) break;
    const raw = CAMS[name];
    const target: Cam = raw.x < 0 ? {...cur, o: 0} : raw;
    if (cur.o < 0.04 && target.o > 0) cur = {...target, s: target.s * 0.93, o: cur.o};
    const k = sp(t, kt, CAM_SPRING);
    cur = {x: lerp(cur.x, target.x, k), y: lerp(cur.y, target.y, k), s: lerp(cur.s, target.s, k), o: lerp(cur.o, target.o, k)};
  }
  return cur;
};
const camEnd = (i: number): Cam => {
  if (!camEndCache.has(i)) camEndCache.set(i, camAt(i, TL[i].dur));
  return camEndCache.get(i)!;
};
const graphAt = (i: number, t: number): GS => {
  const sc = TL[i];
  if (CAMS[sc.cam].x < 0 && i > 0 && !sc.camKeys) return graphAt(i - 1, TL[i - 1].dur);
  const {b, e, d} = beatsOf(sc);
  return REG[sc.id].g(t, b, e, d);
};

// ───────── chrome
const Background: React.FC<{t: number}> = ({t}) => (
  <AbsoluteFill style={{background: C.bg, overflow: 'hidden'}}>
    <div style={{position: 'absolute', left: -500 + Math.sin(t * 0.07) * 120, top: -700 + Math.cos(t * 0.05) * 80, width: 1700, height: 1700, borderRadius: '50%', background: 'radial-gradient(circle, rgba(245,181,68,0.10), rgba(245,181,68,0) 62%)'}} />
    <div style={{position: 'absolute', right: -600 + Math.cos(t * 0.06) * 140, bottom: -800 + Math.sin(t * 0.045) * 90, width: 1900, height: 1900, borderRadius: '50%', background: 'radial-gradient(circle, rgba(92,200,255,0.09), rgba(92,200,255,0) 62%)'}} />
    <div style={{position: 'absolute', inset: -40, backgroundImage: 'radial-gradient(rgba(255,255,255,0.075) 1.2px, transparent 1.6px)', backgroundSize: '36px 36px', transform: `translate(${(t * 3) % 36}px, ${(t * 1.5) % 36}px)`,
      WebkitMaskImage: 'radial-gradient(ellipse at 50% 45%, black 20%, transparent 75%)'}} />
    <div style={{position: 'absolute', inset: 0, background: 'radial-gradient(ellipse at 50% 50%, transparent 55%, rgba(0,0,0,0.55) 100%)'}} />
  </AbsoluteFill>
);

const chapterSpans = CHAPTERS.map((_, c) => {
  const ss = TL.filter((s) => s.chapter === c);
  return {from: ss[0].startF, to: ss[ss.length - 1].startF + ss[ss.length - 1].durF};
});

const ChapterBar: React.FC<{f: number}> = ({f}) => {
  const o = clamp01((f - TL[1].startF) / 20);
  if (o <= 0) return null;
  return (
    <div style={{position: 'absolute', left: 64, right: 64, top: 40, display: 'flex', alignItems: 'center', opacity: o}}>
      <span style={{fontFamily: F.mono, fontWeight: 700, fontSize: 18, color: C.amber}}>LC 787</span>
      <span style={{fontFamily: F.sans, fontWeight: 600, fontSize: 18, color: C.muted, marginLeft: 14}}>Cheapest Flights Within K Stops</span>
      <div style={{marginLeft: 'auto', display: 'flex', gap: 14}}>
        {CHAPTERS.map((c, i) => {
          const sp_ = chapterSpans[i];
          const p = clamp01((f - sp_.from) / (sp_.to - sp_.from));
          const on = f >= sp_.from && f < sp_.to;
          return (
            <div key={c} style={{width: 150}}>
              <div style={{fontFamily: F.sans, fontWeight: 700, fontSize: 13, letterSpacing: '0.14em', textTransform: 'uppercase', color: on ? C.text : C.faint, marginBottom: 8}}>{c}</div>
              <div style={{height: 3, borderRadius: 2, background: 'rgba(255,255,255,0.09)', overflow: 'hidden'}}>
                <div style={{width: `${p * 100}%`, height: '100%', background: on ? C.amber : 'rgba(245,181,68,0.45)'}} />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

const Captions: React.FC<{sc: TScene; t: number}> = ({sc, t}) => {
  let bi = -1;
  sc.beats.forEach((b, i) => { if (t >= b.at - 0.05) bi = i; });
  if (bi < 0) return null;
  const b = sc.beats[bi];
  const until = bi + 1 < sc.beats.length ? sc.beats[bi + 1].at - 0.05 : Math.min(sc.dur, b.end + 1.2);
  const o = tw(t, b.at - 0.05, 0.25) * (1 - tw(t, until - 0.2, 0.2));
  if (o <= 0) return null;
  return (
    <div style={{position: 'absolute', left: 0, right: 0, bottom: 46, display: 'flex', justifyContent: 'center', opacity: o, transform: `translateY(${(1 - o) * 8}px)`}}>
      <div style={{maxWidth: 1480, padding: '12px 28px', borderRadius: 14, background: 'rgba(5,7,12,0.78)', border: `1px solid ${C.line}`, fontFamily: F.sans, fontWeight: 500, fontSize: 31, lineHeight: 1.35, color: '#F3F5FA', textAlign: 'center'}}>
        {b.text}
      </div>
    </div>
  );
};

const SceneWrap: React.FC<{sc: TScene; children: React.ReactNode}> = ({sc, children}) => {
  const t = useCurrentFrame() / FPS;
  const inO = sc.enter === false ? 1 : tw(t, 0, 0.5);
  const outO = sc.exit === false ? 1 : 1 - tw(t, sc.dur - 0.45, 0.42);
  return <AbsoluteFill style={{opacity: inO * outO, transform: `translateY(${(1 - outO) * -14}px)`}}>{children}</AbsoluteFill>;
};

export const Main: React.FC = () => {
  const f = useCurrentFrame();
  const [handle] = useState(() => delayRender('fonts'));
  useEffect(() => {
    const fams = ['400 20px Inter', '500 20px Inter', '600 20px Inter', '700 20px Inter', '800 20px Inter', '400 20px "Instrument Serif"', 'italic 400 20px "Instrument Serif"', '400 20px "JetBrains Mono"', '700 20px "JetBrains Mono"', '800 20px "JetBrains Mono"', '400 20px "LC787 symbols"'];
    Promise.all(fams.map((x) => document.fonts.load(x, '0123 Abc²³·’“”…←→⇒−∞≤─★✓✕✗'))).then(() => continueRender(handle)).catch(() => continueRender(handle));
  }, [handle]);
  const i = sceneAt(f);
  const sc = TL[i];
  const t = (f - sc.startF) / FPS;
  const cam = camAt(i, t);
  if (sc.id === 'outro') cam.o *= 1 - tw(t, sc.dur - 1.6, 1.0) * 0.9;
  const st = graphAt(i, t);
  return (
    <AbsoluteFill style={{background: C.bg, fontFeatureSettings: '"calt" 0, "liga" 0', fontVariantLigatures: 'none'}}>
      <Background t={f / FPS} />
      <FlightMap data={EX1} st={st} cam={cam} uid="main" valueSize={sc.cam === 'code' ? 34 : 26} />
      {TL.map((s) => {
        const V = REG[s.id].V;
        return (
          <Sequence key={s.id} from={s.startF} durationInFrames={s.durF} layout="none">
            <SceneWrap sc={s}><V {...beatsOf(s)} /></SceneWrap>
          </Sequence>
        );
      })}
      <ChapterBar f={f} />
      <Captions sc={sc} t={t} />
    </AbsoluteFill>
  );
};
