// Chapter 3: intuition through timed questions (q1, a1, q2, a2). The subject stays on the left; the
// question card sits on the right with a countdown ring for each think pause.
import {all, delay} from '@motion-canvas/core';
import {
  C,
  Chip,
  QuestionCard,
  Table,
  burst,
  chapter,
  line,
  vanish,
  waitUntilLine,
  waitUntilLineEnd,
  waitUntilThink,
  waitUntilTime,
} from '../kit';
import type {Film} from './film-context';

export function* intuition(f: Film) {
  const {w, g, cam} = f;
  yield* waitUntilTime(chapter(3).start - 0.6);
  yield cam.frame(g.center(), [-500, 40], 0.84, 1.2);

  const q = new QuestionCard({position: [440, -170], width: 860});
  w.hud.add(q.node);

  // q1: the route has one stop; is there something simpler to count?
  yield* waitUntilLine('q1');
  yield q.ask(1, 'What is simpler to count than stops?');
  const r = g.route([0, 1, 3], C.accent);
  const stop = g.tag(1, 'stop', C.gold, 'top');
  yield* r.fly(1.4);
  yield all(stop.show(), g.highlightNode(1, C.gold));
  yield* waitUntilThink('q1');
  yield* q.countdown(line('q1').think);

  // a1: count flights instead
  yield* waitUntilLine('a1');
  const f1 = new Chip('flight 1', C.good, {position: g.along(0, 1).add([-100, -112])});
  const f2 = new Chip('flight 2', C.good, {position: g.along(1, 3).add([100, -112])});
  g.tokenLayer.add([f1.node, f2.node]);
  yield all(r.recolor(C.good), g.resetNode(1), stop.hide(), f1.show(), delay(0.35, f2.show()), q.answer('Flights: at most k + 1 = 2'));

  // q2: read the old row while writing a new one?
  yield* waitUntilLine('q2');
  yield all(r.fade(0.4), f1.hide(), f2.hide());
  yield q.ask(2, 'Why read the old row while writing a new one?');
  const t = new Table({
    position: [440, 205],
    cols: ['0', '1', '2', '3'],
    rows: [
      {label: 'old', values: ['0', '∞', '∞', '∞']},
      {label: 'new', values: ['0', '∞', '∞', '∞']},
    ],
    headLabel: 'city',
  });
  w.hud.add(t.node);
  yield delay(0.5, all(t.showHeader(), t.showRow(0), g.setValue(0, '0', C.good)));
  yield* waitUntilThink('q2');
  yield* q.countdown(line('q2').think);

  // a2: one round = one more flight
  yield* waitUntilLine('a2');
  yield* t.copyRow(0, 1, 0.5);
  yield all(g.fire(0, 1, C.good, 0.5), t.flash(0, 0, C.cool, 0.2), delay(0.4, all(t.set(1, 1, '100', C.good), g.setValue(1, '100', C.good))));
  yield delay(0.6, all(q.answer('Read old, write new: one round = one more flight'), burst(w.top, '+1 FLIGHT', {at: [-690, -300], size: 90, hold: 0.8, rotation: -6})));

  yield* waitUntilLineEnd('a2', -0.05);
  yield all(q.hide(), t.hide(), g.setValue(0, ''), g.setValue(1, ''), delay(0.5, all(vanish(q.node, 0), vanish(t.node, 0))));
}
