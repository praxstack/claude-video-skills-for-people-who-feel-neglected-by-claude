// Small timing and easing helpers shared by every module.
import TL from './timeline.json';

export const SC = Object.fromEntries(TL.map(s => [s.id, s]));
export const TOTAL = TL[TL.length - 1].start + TL[TL.length - 1].dur;
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a, b, u) => a + (b - a) * u;
export const ease = u => (u = clamp(u), u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2);
export const easeOut = u => 1 - Math.pow(1 - clamp(u), 3);
export const easeIn = u => Math.pow(clamp(u), 3);
export const backOut = u => { u = clamp(u); const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2); };
// scene start / end / duration
export const st = id => SC[id].start;
export const en = id => SC[id].start + SC[id].dur;
export const du = id => SC[id].dur;
// seconds into a scene (negative counts back from its end)
export const as = (id, s) => (s < 0 ? en(id) + s : st(id) + s);
// fraction of the scene's narration (keeps beats in sync with the voice)
export const av = (id, f) => SC[id].voiceAt + f * SC[id].audio;
// linear progress of t through [a, a+d]
export const p = (t, a, d = 0.6) => clamp((t - a) / d);
// visible window with fade in/out
export const win = (t, a, b, fi = 0.4, fo = 0.4) => Math.min(p(t, a, fi), 1 - p(t, b - fo, fo));
export const sceneAt = t => { let s = TL[0]; for (const x of TL) if (x.start <= t) s = x; return s; };
export const chapterAt = t => sceneAt(t).ch;
