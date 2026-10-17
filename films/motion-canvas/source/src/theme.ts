import {LezerHighlighter} from '@motion-canvas/2d';
import {HighlightStyle} from '@codemirror/language';
import {tags as t} from '@lezer/highlight';
import {parser} from '@lezer/cpp';

export const C = {
  bg: '#0A0C10',
  panel: '#121620',
  panel2: '#181D29',
  edge: '#2B3244',
  ink: '#ECEFF4',
  muted: '#8C93A3',
  dim: '#4A5266',
  amber: '#F6B73C',
  teal: '#3DD6C4',
  coral: '#FF6B6B',
  blue: '#7AA2F7',
  violet: '#B48EF7',
};

export const F = {
  display: '"Space Grotesk", Inter, sans-serif',
  body: 'Inter, sans-serif',
  mono: '"JetBrains Mono", "Mono Symbols", "DejaVu Sans Mono", monospace',   // Mono Symbols: fonts/mono-symbols.css
};

const style = HighlightStyle.define([
  {tag: [t.keyword, t.controlKeyword, t.modifier], color: C.violet},
  {tag: [t.typeName, t.standard(t.typeName)], color: C.blue},
  {tag: [t.number, t.bool], color: C.amber},
  {tag: t.comment, color: '#5F6880'},
  {tag: [t.function(t.variableName), t.function(t.definition(t.variableName))], color: C.teal},
  {tag: [t.operator, t.punctuation, t.bracket, t.separator], color: '#9AA3B5'},
  {tag: [t.variableName, t.definition(t.variableName), t.propertyName], color: C.ink},
]);

export const cpp = new LezerHighlighter(parser, style);

