import {Easing, spring} from 'remotion';
import {FPS} from './script';

export {FPS};

export const C = {
  bg: '#06080E',
  text: '#ECEFF6',
  muted: '#8B95A8',
  faint: '#4A5468',
  line: 'rgba(255,255,255,0.08)',
  line2: 'rgba(255,255,255,0.15)',
  amber: '#F5B544',
  cyan: '#5CC8FF',
  coral: '#FF6B6B',
  mint: '#4ADE80',
  violet: '#B79BFF',
  slate: '#94A3B8',
};

export const F = {
  sans: 'Inter, "LC787 symbols", sans-serif',
  serif: '"Instrument Serif", "LC787 symbols", serif',
  mono: '"JetBrains Mono", monospace',
};

export const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
export const lerp = (a: number, b: number, x: number) => a + (b - a) * x;
export const EO = Easing.bezier(0.16, 1, 0.3, 1);
export const EIO = Easing.bezier(0.65, 0, 0.35, 1);

// eased 0..1 between t0 and t0+d (seconds)
export const tw = (t: number, t0: number, d = 0.6, e: (x: number) => number = EO) =>
  d <= 0 ? (t >= t0 ? 1 : 0) : e(clamp01((t - t0) / d));

// spring 0..1 starting at t0 (seconds). Default is a lively pop.
export const POP = {damping: 14, stiffness: 150, mass: 0.8};
export const CALM = {damping: 26, stiffness: 110, mass: 1};
export const sp = (t: number, t0: number, cfg: object = POP) =>
  t < t0 ? 0 : spring({frame: (t - t0) * FPS, fps: FPS, config: cfg});

// rise then fall: 0 → 1 at t0, back to 0 after hold
export const bump = (t: number, t0: number, hold = 0.6, fade = 0.5) =>
  tw(t, t0, 0.25) * (1 - tw(t, t0 + 0.25 + hold, fade));

// spring-smoothed step track: keys [time, value]
export const track = (t: number, keys: [number, number][], cfg: object = CALM) => {
  let v = keys[0][1];
  for (let i = 1; i < keys.length; i++) {
    const [kt, kv] = keys[i];
    if (t >= kt) v = lerp(v, kv, sp(t, kt, cfg));
  }
  return v;
};

// discrete value track with a pop each time it changes
export type VKey = [number, string | null, string?];
export const vtrack = (t: number, keys: VKey[]) => {
  let cur: {v: string | null; c?: string; pop: number} = {v: null, pop: 0};
  for (const [kt, v, c] of keys) if (t >= kt) cur = {v, c, pop: sp(t, kt)};
  return cur;
};
