// Narration script and timing for the LC 787 explainer.
// Pure data (no imports) so `node src/export-beats.ts` can read it too.

export const FPS = 30;

export type Cam = {x: number; y: number; s: number; o: number};
export const CAMS: Record<string, Cam> = {
  hide: {x: -1, y: -1, s: 1, o: 0}, // o:0 keeps the current position
  right: {x: 1300, y: 480, s: 0.8, o: 1},
  ex1: {x: 640, y: 500, s: 0.9, o: 1},
  ex2: {x: 560, y: 500, s: 0.74, o: 1},
  ex2dim: {x: 560, y: 500, s: 0.74, o: 0.28},
  corner: {x: 330, y: 330, s: 0.4, o: 1},
  layers: {x: 1390, y: 520, s: 0.72, o: 1},
  trap: {x: 1400, y: 560, s: 0.64, o: 1},
  dijk: {x: 1250, y: 520, s: 0.84, o: 1},
  code: {x: 1525, y: 330, s: 0.58, o: 1},
  outro: {x: 1400, y: 500, s: 0.7, o: 1},
};

export type Beat = {text: string; say?: string; gap?: number; min?: number};
export type SceneDef = {
  id: string;
  chapter: number;
  cam: string;
  camKeys?: [number, string, number?][]; // [beat index, cam, delay]
  beats: Beat[];
  lead?: number;
  tail?: number;
  enter?: boolean;
  exit?: boolean;
};

export const CHAPTERS = ['Problem', 'Brute force', 'Intuition', 'Approaches', 'C++ dry run'];

export const SCENES: SceneDef[] = [
  // ───────────── 1. Problem
  {id: 'title', chapter: 0, cam: 'hide', lead: 0.9, beats: [
    {text: 'Cheapest Flights Within K Stops. LeetCode 787.', say: 'Cheapest Flights Within K Stops. LeetCode seven eighty seven.'},
    {text: 'Five parts: the problem, brute force, intuition, every approach, then C++ with a dry run.', say: 'Five parts: the problem, brute force, intuition, every approach, then C plus plus with a dry run.', gap: 0.5},
  ]},
  {id: 'input', chapter: 0, cam: 'right', exit: false, beats: [
    {text: 'Here is the input. n is the number of cities.'},
    {text: 'n = 4, so the cities are 0, 1, 2 and 3.', say: 'n is four, so the cities are zero, one, two and three.', min: 3.4},
  ]},
  {id: 'flights', chapter: 0, cam: 'right', enter: false, exit: false, lead: 0.2, beats: [
    {text: 'Each flight is [from, to, price].', say: 'Each flight is: from, to, price.', min: 2.6},
    {text: '[0, 1, 100] is a one-way flight from city 0 to city 1 that costs 100.', say: 'Zero, one, one hundred is a one way flight from city zero to city one that costs one hundred.', min: 5},
    {text: 'Five rows, five one-way flights.', gap: 1.6, min: 1.8},
  ]},
  {id: 'sdk', chapter: 0, cam: 'right', enter: false, exit: false, lead: 0.2, beats: [
    {text: 'src is where you start: city 0.', say: 'src is where you start: city zero.'},
    {text: 'dst is where you must end: city 3.', say: 'dst is where you must end: city three.'},
    {text: 'k is the most stops you may make. A stop is a city you land in on the way.', min: 4.6},
    {text: 'Here k = 1, so one stop is allowed.', say: 'Here k is one, so one stop is allowed.'},
  ]},
  {id: 'output', chapter: 0, cam: 'right', enter: false, lead: 0.2, beats: [
    {text: 'Return the cheapest total price that uses at most k stops.'},
    {text: 'If no route fits, return -1.', say: 'If no route fits, return minus one.', gap: 0.5},
  ]},
  {id: 'ex1', chapter: 0, cam: 'ex1', beats: [
    {text: 'Example 1: which routes reach city 3?', say: 'Example one: which routes reach city three?'},
    {text: '0 → 1 → 3 costs 100 + 600 = 700, with one stop. Allowed.', say: 'Zero, one, three costs one hundred plus six hundred, seven hundred, with one stop. Allowed.', min: 5.5},
    {text: '0 → 1 → 2 → 3 costs only 400, but it makes two stops. Not allowed.', say: 'Zero, one, two, three costs only four hundred, but it makes two stops. Not allowed.', min: 5.5},
    {text: 'So the answer is 700.', say: 'So the answer is seven hundred.', gap: 0.5},
  ]},
  {id: 'ex2', chapter: 0, cam: 'ex2', camKeys: [[3, 'ex2dim', 0]], beats: [
    {text: 'Change k, and the answer changes.'},
    {text: 'k = 2: the 400 route becomes legal, so the answer is 400.', say: 'With k equal to two, the four hundred route becomes legal, so the answer is four hundred.'},
    {text: 'k = 0: there is no direct flight from 0 to 3, so -1.', say: 'With k equal to zero, there is no direct flight from zero to three, so minus one.'},
    {text: 'Example 2 is a triangle. With k = 1: 100 + 100 = 200.', say: 'Example two is a triangle. With k equal to one: one hundred plus one hundred, two hundred.', min: 4.6},
    {text: 'With k = 0, only the direct flight is left: 500.', say: 'With k equal to zero, only the direct flight is left: five hundred.', gap: 0.7},
  ]},

  // ───────────── 2. Brute force
  {id: 'ch2', chapter: 1, cam: 'hide', lead: 0.4, tail: 0.3, beats: [{text: 'Part 2. Brute force.', say: 'Part two. Brute force.', min: 2.2}]},
  {id: 'dfs', chapter: 1, cam: 'corner', beats: [
    {text: 'Brute force: from the source, try every route with depth-first search.'},
    {text: 'Each level of the tree is one more flight.', min: 3},
    {text: 'k = 1 allows at most 2 flights, so we cut the tree below depth 2.', say: 'k equal to one allows at most two flights, so we cut the tree below depth two.', min: 4.4},
    {text: 'Of the routes that reach city 3, the cheapest is 700.', say: 'Of the routes that reach city three, the cheapest is seven hundred.', gap: 0.5},
  ]},
  {id: 'dfscost', chapter: 1, cam: 'hide', beats: [
    {text: 'In general, each level can branch to n cities, and there are k + 1 levels.', say: 'In general, each level can branch to n cities, and there are k plus one levels.', min: 4.4},
    {text: 'That is O(n^(k+1)) time, and O(k) space for the recursion stack.', say: 'That is O of n to the power k plus one time, and O of k space for the recursion stack.'},
    {text: 'Worse, it keeps re-solving the same state: same city, same flights left.', gap: 0.8},
  ]},

  // ───────────── 3. Intuition
  {id: 'ch3', chapter: 2, cam: 'hide', lead: 0.4, tail: 0.3, beats: [{text: 'Part 3. Building the intuition.', say: 'Part three. Building the intuition.', min: 2.2}]},
  {id: 'q1', chapter: 2, cam: 'hide', beats: [
    {text: 'Question 1: what does "at most k stops" actually limit?', say: 'Question one: what does at most k stops actually limit?', gap: 2.4},
    {text: 'Flights. A route with k stops uses k + 1 flights.', say: 'Flights. A route with k stops uses k plus one flights.', min: 3.8},
    {text: 'So we count flights, not stops.', gap: 0.6},
  ]},
  {id: 'q2', chapter: 2, cam: 'hide', beats: [
    {text: 'Question 2: say you know the cheapest cost to every city using at most i flights.', say: 'Question two: say you know the cheapest cost to every city using at most i flights.'},
    {text: 'How do you get the costs for i + 1 flights?', say: 'How do you get the costs for i plus one flights?', gap: 2.4},
    {text: 'Use every flight once more. A flight u → v with price w offers v the cost dist[u] + w.', say: 'Use every flight once more. A flight from u to v with price w offers v the cost dist of u plus w.', min: 5.5},
    {text: 'Keep the smaller value.', gap: 1.2},
  ]},
  {id: 'layers', chapter: 2, cam: 'layers', beats: [
    {text: 'So build the answer in layers, one flight at a time.'},
    {text: 'With 0 flights, only the source is reachable, at cost 0.', say: 'With zero flights, only the source is reachable, at cost zero.'},
    {text: 'With up to 1 flight, city 1 costs 100.', say: 'With up to one flight, city one costs one hundred.'},
    {text: 'With up to 2 flights, city 2 costs 200 and city 3 costs 700.', say: 'With up to two flights, city two costs two hundred and city three costs seven hundred.'},
    {text: 'The answer sits in row k + 1, column dst: 700.', say: 'The answer sits in row k plus one, column dst: seven hundred.', gap: 0.7},
  ]},
  {id: 'trap', chapter: 2, cam: 'trap', beats: [
    {text: 'Question 3: can we save memory and update a single array in place?', say: 'Question three: can we save memory and update a single array in place?', gap: 1.8},
    {text: 'Watch one round, with flights in input order.'},
    {text: '0 → 1 sets city 1 to 100.', say: 'Zero to one sets city one to one hundred.'},
    {text: '1 → 2 reads that fresh 100 and sets city 2 to 200.', say: 'One to two reads that fresh one hundred and sets city two to two hundred.'},
    {text: 'Then 2 → 3 reads 200 and sets city 3 to 400.', say: 'Then two to three reads two hundred and sets city three to four hundred.', min: 5},
    {text: 'One round just chained three flights. The limit is broken.'},
    {text: 'The fix: read from the old array, write into a copy.', gap: 1.2},
  ]},
  {id: 'dijkstra', chapter: 2, cam: 'dijk', beats: [
    {text: 'Last question: why not plain Dijkstra?', gap: 1.4},
    {text: 'It settles the cheapest city first: 0, then 1 at 100, then 2 at 200.', say: 'It settles the cheapest city first: zero, then one at one hundred, then two at two hundred.', min: 4.6},
    {text: 'So it reaches city 3 for 400, using three flights.', say: 'So it reaches city three for four hundred, using three flights.'},
    {text: 'Cheapest is not the same as allowed.'},
    {text: 'With Dijkstra, the stop count has to be part of the state.', gap: 0.9},
  ]},

  // ───────────── 4. Approaches
  {id: 'ch4', chapter: 3, cam: 'hide', lead: 0.4, tail: 0.3, beats: [{text: 'Part 4. Every approach.', say: 'Part four. Every approach.', min: 2.2}]},
  {id: 'a1', chapter: 3, cam: 'hide', exit: false, beats: [
    {text: 'Approach 1: brute-force DFS over every route, up to k + 1 flights.', say: 'Approach one: brute force DFS over every route, up to k plus one flights.'},
    {text: 'O(n^(k+1)) time, O(k) space.', say: 'O of n to the k plus one time. O of k space.'},
    {text: 'Its waste: the same city with the same flights left is solved again and again.', gap: 0.6},
  ]},
  {id: 'a2', chapter: 3, cam: 'hide', enter: false, exit: false, beats: [
    {text: 'Approach 2: memoize on (city, flights left), so each state is solved once.', say: 'Approach two: memoize on city and flights left, so each state is solved once.'},
    {text: 'O(k·E) time, O(n·k) space.', say: 'O of k times E time. O of n times k space.', gap: 1.4},
  ]},
  {id: 'a3', chapter: 3, cam: 'hide', enter: false, exit: false, beats: [
    {text: 'Approach 3: BFS by levels. Each level is one more flight; stop after k + 1 levels.', say: 'Approach three: BFS by levels. Each level is one more flight. Stop after k plus one levels.'},
    {text: 'Only push a city when its cost improves. O(k·E) time, O(n + E) space.', say: 'Only push a city when its cost improves. O of k times E time, O of n plus E space.', gap: 1.2},
  ]},
  {id: 'a4', chapter: 3, cam: 'hide', enter: false, exit: false, beats: [
    {text: 'Approach 4: Dijkstra with stops in the state. Correct, but the heap adds a log factor.'},
    {text: 'O(E·k·log(E·k)) time, O(n·k) space.', say: 'O of E k log E k time. O of n times k space.', gap: 1.4},
  ]},
  {id: 'a5', chapter: 3, cam: 'hide', enter: false, beats: [
    {text: 'Approach 5: Bellman-Ford with k + 1 rounds. Each round relaxes every flight from the previous round.', say: 'Approach five: Bellman Ford with k plus one rounds. Each round relaxes every flight from the previous round.'},
    {text: 'O(k·E) time, only O(n) space. This is the interview pick.', say: 'O of k times E time, and only O of n space. This is the interview pick.', gap: 1.2},
  ]},
  {id: 'table', chapter: 3, cam: 'hide', beats: [
    {text: 'Side by side: Bellman-Ford ties on time and wins on memory and simplicity.', say: 'Side by side: Bellman Ford ties on time, and wins on memory and simplicity.', gap: 1.8},
  ]},

  // ───────────── 5. C++ and dry run
  {id: 'ch5', chapter: 4, cam: 'hide', lead: 0.4, tail: 0.3, beats: [{text: 'Part 5. The C++ and a dry run.', say: 'Part five. The C plus plus, and a dry run.', min: 2.2}]},
  {id: 'code', chapter: 4, cam: 'code', exit: false, beats: [
    {text: 'Here is the C++.', say: 'Here is the C plus plus.', min: 2.2},
    {text: 'dist starts at infinity everywhere, with 0 at the source.', say: 'dist starts at infinity everywhere, with zero at the source.'},
    {text: 'Run k + 1 rounds, because k stops means k + 1 flights.', say: 'Run k plus one rounds, because k stops means k plus one flights.'},
    {text: 'Each round copies dist into next: read old values, write new ones.'},
    {text: 'Relax every flight: if dist[u] + w beats next[v], take it.', say: 'Relax every flight: if dist of u plus w beats next of v, take it.'},
    {text: 'At the end, return dist[dst], or -1 if it is unreachable.', say: 'At the end, return dist of dst, or minus one if it is unreachable.', gap: 0.4},
  ]},
  {id: 'dry0', chapter: 4, cam: 'code', enter: false, exit: false, lead: 0.3, beats: [
    {text: 'Dry run on example 1. Start: dist = [0, ∞, ∞, ∞].', say: 'Dry run on example one. Start: dist is zero, infinity, infinity, infinity.'},
    {text: 'Round 0. next starts as a copy of dist.', say: 'Round zero. next starts as a copy of dist.'},
    {text: '0 → 1: 0 + 100 beats ∞, so next[1] = 100.', say: 'Zero to one: zero plus one hundred beats infinity, so next of one is one hundred.'},
    {text: 'The other four flights leave cities that are still ∞ in dist. Skipped.', say: 'The other four flights leave cities that are still infinity in dist. Skipped.', min: 4.4},
    {text: 'dist = next: [0, 100, ∞, ∞].', say: 'dist becomes next: zero, one hundred, infinity, infinity.', gap: 0.3},
  ]},
  {id: 'dry1', chapter: 4, cam: 'code', enter: false, exit: false, lead: 0.3, beats: [
    {text: 'Round 1. 0 → 1 gives 100 again: no improvement.', say: 'Round one. Zero to one gives one hundred again: no improvement.'},
    {text: '1 → 2: 100 + 100 = 200.', say: 'One to two: one hundred plus one hundred, two hundred.'},
    {text: '2 → 0 is skipped: the old dist[2] is still ∞.', say: 'Two to zero is skipped: the old dist of two is still infinity.'},
    {text: '1 → 3: 100 + 600 = 700.', say: 'One to three: one hundred plus six hundred, seven hundred.'},
    {text: '2 → 3 is skipped too. That is exactly what blocks the 400 route.', say: 'Two to three is skipped too. That is exactly what blocks the four hundred route.'},
    {text: 'dist = [0, 100, 200, 700].', say: 'dist becomes zero, one hundred, two hundred, seven hundred.', gap: 0.3},
  ]},
  {id: 'answer', chapter: 4, cam: 'code', enter: false, lead: 0.3, beats: [
    {text: 'k + 1 = 2 rounds are done.', say: 'k plus one, that is two rounds, are done.'},
    {text: 'dist[3] = 700, so we return 700.', say: 'dist of three is seven hundred, so we return seven hundred.'},
    {text: 'Time O(k·E), space O(n).', say: 'Time: O of k times E. Space: O of n.', gap: 1},
  ]},
  {id: 'outro', chapter: 4, cam: 'hide', camKeys: [[4, 'outro', 0]], tail: 2.2, beats: [
    {text: 'Three things to remember.'},
    {text: 'k stops means k + 1 flights.', say: 'k stops means k plus one flights.'},
    {text: 'One round adds one flight.'},
    {text: 'Read the old array, write the new one.'},
    {text: 'Quick check: with k = 2, what does it return? Pause and work it out.', say: 'Quick check: with k equal to two, what does it return? Pause and work it out.', gap: 2.6},
    {text: '400. The third round lets 2 → 3 use dist[2] = 200.', say: 'Four hundred. The third round lets two to three use dist of two, which is two hundred.', gap: 0.8},
  ]},
];

// ───────────── timing
const RATE = 2.45; // words per second, used only when no measured voice durations exist
const words = (s: string) => s.split(/\s+/).filter((w) => /\w/.test(w)).length;

export type TBeat = Beat & {say: string; at: number; end: number; key: string};
export type TScene = SceneDef & {beats: TBeat[]; startF: number; durF: number; start: number; dur: number};

// durs: measured voice length (seconds) per beat key "<scene>.<index>"
export function buildTimeline(durs: Record<string, number> = {}): TScene[] {
  let startF = 0;
  return SCENES.map((sc) => {
    let t = sc.lead ?? (sc.enter === false ? 0.25 : 0.6);
    const beats = sc.beats.map((bt, i) => {
      const key = `${sc.id}.${i}`;
      const say = bt.say ?? bt.text;
      const speech = durs[key] != null ? durs[key] + 0.3 : words(say) / RATE + 0.35;
      const at = t;
      t = at + Math.max(speech, bt.min ?? 0) + (bt.gap ?? 0);
      return {...bt, say, at, end: at + speech, key};
    });
    const durF = Math.round((t + (sc.tail ?? 0.5)) * FPS);
    const out = {...sc, beats, startF, durF, start: startF / FPS, dur: durF / FPS};
    startF += durF;
    return out;
  });
}
