// Style tokens: the only place colours, fonts and sizes live. A new film changes this file, not the kit.
// Recipe: "dark editorial" (references/quality-bar.md): near-black ground with warm light, one warm accent
// for the thing being looked at, mint for valid / the answer, rose for illegal / wrong, a cool blue for
// secondary information. Inter for words, JetBrains Mono (ligatures off) for code and numbers, Bangers for
// comic callouts only.
import {LezerHighlighter} from '@motion-canvas/2d';
import {HighlightStyle} from '@codemirror/language';
import {tags as t} from '@lezer/highlight';
import {parser as cppParser} from '@lezer/cpp';

export const C = {
  bg: '#0B0B0D', // ground
  bgGlow: '#241C16', // warm light behind the subject
  bgCool: '#111B2A', // cool light in the far corner
  grid: '#2D2925', // backdrop dots
  panel: '#151519', // cards and panels
  panelHi: '#1F1E25', // top of a panel's gradient
  cell: '#1B1A20', // table cells
  line: '#2E2C34', // borders, idle edges
  ink: '#F2EDE4', // primary text
  muted: '#A39E96', // secondary text
  dim: '#6B6760', // tertiary text, idle strokes
  accent: '#FF5B2E', // signal orange: the thing being looked at
  good: '#7BE3B5', // mint: valid, the answer
  bad: '#FF4F6E', // rose: illegal, wrong
  cool: '#6FB7FF', // secondary info (src, reads)
  gold: '#FFC94A', // comic burst fill, the interview pick
  black: '#000000',
};

/** Colour with alpha: alpha('#FF5B2E', 0.3) -> '#FF5B2E4D'. */
export function alpha(hex: string, a: number) {
  return hex.slice(0, 7) + Math.round(Math.max(0, Math.min(1, a)) * 255).toString(16).padStart(2, '0');
}

export const F = {
  display: '"Inter Display", Inter, sans-serif', // system Inter Display when present, else Inter 800
  body: 'Inter, sans-serif',
  mono: '"JetBrains Mono", "DejaVu Sans Mono", monospace',
  comic: 'Bangers, Inter, sans-serif',
};

/** Sizes at 1080p (quality-bar.md: nothing under 26 px). */
export const S = {
  hero: 120,
  headline: 84,
  title: 56,
  body: 42,
  caption: 40,
  label: 30,
  small: 26,
  code: 27,
  mono: 32,
};

/** Frame geometry. The scene's origin (0, 0) is the centre of the frame. */
export const FRAME = {
  w: 1920,
  h: 1080,
  safe: 96, // keep text this far from every edge
  captionBand: 180, // bottom band reserved for captions
  /** usable content area between the top chrome and the caption band, in scene coordinates */
  top: -540 + 110,
  bottom: 540 - 180 - 20,
  left: -960 + 96,
  right: 960 - 96,
};

/** Default motion lengths (seconds). Enter 0.3 to 0.6, exit faster. */
export const M = {
  enter: 0.45,
  exit: 0.3,
  move: 0.9,
  stagger: 0.09,
};

const cppStyle = HighlightStyle.define([
  {tag: [t.keyword, t.controlKeyword, t.modifier, t.definitionKeyword], color: '#FF8A5C'},
  {tag: [t.typeName, t.standard(t.typeName)], color: C.cool},
  {tag: [t.number, t.bool], color: C.gold},
  {tag: t.comment, color: '#7A756D', fontStyle: 'italic'},
  {tag: [t.function(t.variableName), t.function(t.definition(t.variableName))], color: C.good},
  {tag: [t.operator, t.punctuation, t.bracket, t.separator, t.derefOperator], color: '#BDB6AA'},
  {tag: [t.variableName, t.definition(t.variableName), t.propertyName], color: C.ink},
  {tag: t.string, color: '#E6C07B'},
]);

/** C++ syntax colours for the Code node (swap the parser for another language: @lezer/python, @lezer/java...). */
export const cpp = new LezerHighlighter(cppParser, cppStyle);
