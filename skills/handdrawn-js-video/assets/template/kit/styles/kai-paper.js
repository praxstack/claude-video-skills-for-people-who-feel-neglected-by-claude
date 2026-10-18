// kit/styles/kai-paper.js: the house look (references/kai-paper-look.md), set by the Segment trees 01 pilot.
// It is the paper style with its own palette untouched, plus one change: every digit inside hand or brush lettering
// (captions, labels, titles) is drawn from JetBrains Mono Bold, because Patrick Hand's 7 has a crossbar and its 9
// reads like a q. Letters and symbols stay hand-drawn. Old films that set 'paper' render exactly as before.
'use strict';
defineStyle('kai-paper', {
  base: 'paper',
  palette(P) { return { ...P, digitFont: 'mono' }; },
});
