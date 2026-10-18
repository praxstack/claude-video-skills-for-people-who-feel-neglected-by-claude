// The film's clock. Every animation is keyed to a narration line from the timing file that
// voice.py writes (src/timing.ts), never to a hard-coded second, so the picture follows the voice.
//
//   yield* at(L.p3.voiceAt);          // wait until the voice starts line p3
//   yield* at(cue('p4', 'seven'));    // ... until the word "seven" in p4 (estimated from its position)
//   yield* at(voiceEnd('q1'));        // ... until the voice finishes q1 (the think pause starts here)
//
// at() waits for an ABSOLUTE film time. If the scene is already past it (an animation ran long), it logs
// "LATE|<label>|<seconds>" so render_revideo.mjs can report it, and continues without waiting.
import {createSignal, useThread, waitFor, ThreadGenerator} from '@revideo/core';
import {TIMING} from '../timing';

export {TIMING};
export type Line = (typeof TIMING)['lines'][number];
export type Chapter = (typeof TIMING)['chapters'][number];

export const FPS: number = TIMING.fps;
export const TOTAL: number = TIMING.total;
export const LINES: Line[] = TIMING.lines;
export const CHAPTERS: Chapter[] = TIMING.chapters;

const byId: Record<string, Line> = Object.fromEntries(LINES.map(l => [l.id, l]));

/** L.p3 is line "p3" of the script: {start, voiceAt, voiceDur, think, end, dur, cap, say, chapter, scene}. */
export const L: Record<string, Line> = new Proxy(byId, {
  get(target, id: string) {
    if (typeof id !== 'string' || id in target) return (target as any)[id];
    if (id === 'then' || id === 'toJSON' || id.startsWith('__')) return undefined;
    throw new Error(`Unknown line id "${id}". timing.ts has: ${Object.keys(target).join(', ')}`);
  },
});

/** Current absolute time of the running thread (seconds since the film started). */
export function now(): number {
  return useThread().time();
}

/** The line playing at time t (the last one that has started). */
export function lineAt(t: number): Line {
  let cur = LINES[0];
  for (const l of LINES) if (l.start <= t + 1e-6) cur = l;
  return cur;
}

/** Wait until absolute film time t. The label (default: the line playing at t) names it in LATE reports. */
export function* at(t: number, label = ''): ThreadGenerator {
  const dt = t - now();
  if (dt > 1e-6) {
    yield* waitFor(dt);
  } else if (dt < -1.5 / FPS) {
    console.warn(`LATE|${label || lineAt(t).id}@${t.toFixed(2)}|${(-dt).toFixed(2)}`);
  }
}

/** Run `task` starting at absolute time t (inside all(...) to schedule several things on one timeline). */
export function* when(t: number, task: ThreadGenerator, label = ''): ThreadGenerator {
  yield* at(t, label);
  yield* task;
}

/** The moment the voice finishes line `id` (a think pause, if any, starts here). */
export const voiceEnd = (id: string) => L[id].voiceAt + L[id].voiceDur;

// a phrase written as in `say` ("0.5"): its place in the voice ("zero point five"), by the line's sayMap
const fromSay = (l: any, q: string, n: number, end = false, whole = false): number => {
  // (a whole number or word first: "5" is not the 5 inside "1.5"; with `end`, where the phrase ends in the voice)
  const say = String(l.say || '').toLowerCase(), w = (c?: string) => /[a-z0-9]/.test(c || '');
  let j = -1;
  for (let k = say.indexOf(q); k >= 0 && j < 0; k = say.indexOf(q, k + 1))
    if (!(w(q[0]) && (w(say[k - 1]) || say[k - 1] === '.')) && !(w(q[q.length - 1]) && w(say[k + q.length]))) j = k;
  if (j < 0 && !whole) j = say.indexOf(q);   // (with `whole`, a whole match only)
  if (j < 0 || !Array.isArray(l.sayMap)) return -1;
  if (end) { const e = j + q.length; for (const [x, y] of l.sayMap as [number, number][]) if (x >= e) return Math.max(0, y - (x - e)); return n; }
  let a = 0, b = 0;
  for (const [x, y] of l.sayMap as [number, number][]) if (x <= j) { a = x; b = y; }
  return Math.min(Math.max(0, n - 1), b + (j - a));
};
// where the voice says `q` (s: the voiced text, in lower case): at the place `say` has it, through sayMap ("five"
// in "5 then five" is the second one), else the first place the voice has it ("zero point five"); a whole word or
// number first ("5" is not the 5 in "15")
const voicedAt = (l: any, q: string, s: string): number => {
  if (!q) return 0;
  const m = fromSay(l, q, s.length, false, true), w = (c?: string) => /[a-z0-9]/.test(c || '');
  const whole = (k: number) => !(w(q[0]) && (w(s[k - 1]) || (s[k - 1] === '.' && /\d/.test(s[k - 2] || ''))))
    && !(w(q[q.length - 1]) && w(s[k + q.length]));
  let best = -1, first = -1;
  for (let k = s.indexOf(q); k >= 0; k = s.indexOf(q, k + 1)) {
    if (first < 0) first = k;
    if (!whole(k)) continue;
    if (m < 0) return k;
    if (best < 0 || Math.abs(k - m) < Math.abs(best - m)) best = k;
  }
  // (a part of a word in `say` too, as "1.5" in "1.5s", only when the voice has the phrase nowhere whole:
  // "point" in "Endpoint returns 0.5" is the voiced "zero point five")
  if (m < 0) { const p = fromSay(l, q, s.length); return p >= 0 ? p : first; }
  return best >= 0 && Math.abs(best - m) <= Math.max(6, q.length) ? best : m;
};
/** The moment the voice says `phrase` inside line `id` (estimated from its character position). */
export function cue(id: string, phrase: string, after = 0): number {
  const l = L[id];
  const s = String((l as any).spoken || l.say);  // the text as voiced: spoken.py spells out numbers
  const i = voicedAt(l, phrase.toLowerCase(), s.toLowerCase());   // as in `say` ("0.5") or as voiced
  if (i < 0) throw new Error(`cue: "${phrase}" is not in the say text of ${id} as voiced: "${s}"`);
  return l.voiceAt + l.voiceDur * (i / Math.max(1, s.length)) + after;
}

/** Lines of one chapter, in order. */
export const linesOf = (chapter: number) => LINES.filter(l => l.chapter === chapter);
export const chapterOf = (n: number) => CHAPTERS.find(c => c.n === n)!;

/**
 * Chapter card schedule (kit/cards.ts plays it; scenes use it to re-arrange the stage while the card
 * covers the screen, which is where hard cuts belong):
 *   inAt      the wipe starts (just before the previous chapter's last line ends)
 *   coveredAt the screen is fully covered: change layouts here
 *   outAt     the wipe-out starts
 *   clearAt   the stage is fully visible again
 */
export interface CardTimes {n: number; inAt: number; coveredAt: number; outAt: number; clearAt: number}
export const WIPE = 0.5;
export const CARD: Record<number, CardTimes> = {};
CHAPTERS.forEach((c, i) => {
  if (i === 0) return; // the first chapter opens with the title card instead
  const prevEnd = CHAPTERS[i - 1].end;
  const inAt = Math.max(prevEnd - 0.15, CHAPTERS[i - 1].start + 0.5);
  const coveredAt = inAt + WIPE;
  const outAt = Math.max(coveredAt + 0.85, c.start + 0.4);
  CARD[c.n] = {n: c.n, inAt, coveredAt, outAt, clearAt: outAt + WIPE};
});

// ---------------------------------------------------------------- per-frame clock + ticker
// Revideo gotcha: never give a Txt a function as `text` (it throws "The scene is not available in the
// current context" when the value changes during drawing). Update text from a thread instead:
//   onFrame(() => costTxt.text(`COST ${Math.round(cost())}`));
// The stage runs the ticker once per frame (kit/stage.ts), so registered updaters stay deterministic.
export const clock = createSignal(0);
const updaters: (() => void)[] = [];
export function onFrame(fn: () => void) {
  updaters.push(fn);
  return fn;
}
/** Called by setupStage: the scene function runs several times per render, so start from an empty list. */
export function resetFrameUpdaters() {
  updaters.length = 0;
}
export function* ticker(): ThreadGenerator {
  while (true) {
    clock(now());
    for (const u of updaters) u();
    yield;
  }
}

/** Deterministic pseudo-random numbers (never Math.random: every render worker must draw the same frame). */
export function rng(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Log a beat for debugging: "TL|id|time". Harmless in renders. */
export function mark(id: string) {
  console.log(`TL|${id}|${now().toFixed(3)}`);
}
