// Chapter 5: the C++ and a dry run on Example 1 (c1, o1). Code on the left with the active line
// highlighted; the subject top right fires the edge that each table cell comes from.
import {all, chain, delay} from '@motion-canvas/core';
import {C, Chip, CodePanel, Table, burst, chapter, waitUntilCue, waitUntilLine, waitUntilTime} from '../kit';
import {CODE, CPP} from './data';
import type {Film} from './film-context';

export function* codeAndDryRun(f: Film) {
  const {w, g, cam} = f;
  yield* waitUntilTime(chapter(5).start - 0.6);
  yield cam.frame(g.center(), [560, -244], 0.6, 1.2);

  const cp = new CodePanel({position: [-364, -48], width: 1000, height: 660, title: 'solution.cpp', code: CPP, fontSize: 26});
  w.hud.add(cp.node);
  const t = new Table({
    position: [536, 168],
    cols: ['0', '1', '2', '3'],
    rows: [{label: 'start', values: ['0', '∞', '∞', '∞']}, {label: 'round 0'}, {label: 'round 1'}],
    cellW: 104,
    cellH: 62,
    labelW: 160,
    headLabel: 'dist',
  });
  w.hud.add(t.node);
  yield all(cp.show(), delay(0.2, cp.reveal(Infinity, 0.9)));

  // c1: start row, round 0, round 1 (each cell lands as its edge fires on the graph)
  yield* waitUntilLine('c1');
  yield all(cp.focus(CODE.init), t.showHeader(), t.showRow(0), g.highlightNode(0, C.good));

  yield* waitUntilCue('c1', 'Round zero', -0.2);
  yield chain(
    all(cp.focus(CODE.copy, 0.3), t.copyRow(0, 1, 0.45)),
    all(cp.focus(CODE.relax, 0.3), g.fire(0, 1, C.good, 0.45), delay(0.35, all(t.set(1, 1, '100'), g.highlightNode(1, C.good)))),
  );

  yield* waitUntilCue('c1', 'Round one', -0.25);
  yield chain(
    all(cp.focus(CODE.copy, 0.3), t.copyRow(1, 2, 0.45)),
    all(cp.focus(CODE.relax, 0.3), g.fire(1, 2, C.good, 0.4), delay(0.3, all(t.set(2, 2, '200'), g.highlightNode(2, C.good)))),
    all(g.fire(1, 3, C.good, 0.4), delay(0.3, all(t.set(2, 3, '700'), g.highlightNode(3, C.good)))),
    // 2 -> 3 is skipped: the old row still has dist[2] = ∞
    all(g.fire(2, 3, C.bad, 0.4, false), t.flash(1, 2, C.bad, 0.3)),
  );

  // o1: the recap
  yield* waitUntilLine('o1');
  const rounds = new Chip('k + 1 = 2 rounds', C.gold, {position: [536, -12], fontSize: 28, mono: true});
  w.hud.add(rounds.node);
  const r = g.route([0, 1, 3], C.good, 'none');
  yield all(cp.focus(CODE.loop), rounds.show(), t.mark(2, 3, C.good), r.fly(0.8));
  yield* waitUntilCue('o1', 'Copy before', -0.15);
  yield all(cp.focus(CODE.copy), burst(w.top, 'COPY FIRST!', {at: [-120, 190], size: 105, hold: 1.2, rotation: -6}));
}
