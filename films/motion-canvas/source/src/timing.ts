// Generated from voice/timeline.json (Kokoro narration). Seconds.
export const T: Record<string,{start:number;dur:number;end:number;text:string;chapter:string}> = {
 "title": {
  "start": 0.6,
  "dur": 4.949,
  "end": 5.549,
  "text": "Cheapest Flights Within K Stops. Before solving anything, let's decode the problem.",
  "chapter": "Intro"
 },
 "cities": {
  "start": 6.599,
  "dur": 4.288,
  "end": 10.887,
  "text": "You get n cities, numbered 0 to n − 1. Here, n = 4.",
  "chapter": "1 · Problem"
 },
 "flights": {
  "start": 11.337,
  "dur": 5.973,
  "end": 17.31,
  "text": "Each flight is [from, to, price]: a one-way arrow with a cost.",
  "chapter": "1 · Problem"
 },
 "srcdst": {
  "start": 17.761,
  "dur": 4.437,
  "end": 22.198,
  "text": "You start at src = 0 and want to reach dst = 3.",
  "chapter": "1 · Problem"
 },
 "stop": {
  "start": 22.648,
  "dur": 7.189,
  "end": 29.837,
  "text": "A stop is a city you land in between. k = 1 means at most 1 stop, so at most 2 flights.",
  "chapter": "1 · Problem"
 },
 "output": {
  "start": 30.287,
  "dur": 5.227,
  "end": 35.514,
  "text": "Return the cheapest price within that limit, or −1 if no route fits.",
  "chapter": "1 · Problem"
 },
 "route700": {
  "start": 35.964,
  "dur": 4.139,
  "end": 40.103,
  "text": "0 → 1 → 3 costs 700 with one stop. Allowed.",
  "chapter": "1 · Problem"
 },
 "route400": {
  "start": 40.553,
  "dur": 7.275,
  "end": 47.828,
  "text": "0 → 1 → 2 → 3 costs only 400, but that is two stops. Not allowed. Answer: 700.",
  "chapter": "1 · Problem"
 },
 "kvary": {
  "start": 48.277,
  "dur": 8.363,
  "end": 56.64,
  "text": "With k = 2, the 400 route becomes legal. With k = 0 there is no direct flight, so −1.",
  "chapter": "1 · Problem"
 },
 "brute1": {
  "start": 57.69,
  "dur": 8.512,
  "end": 66.202,
  "text": "Brute force: from src, try every flight, then every flight from there, up to k + 1 flights deep.",
  "chapter": "2 · Brute force"
 },
 "brute2": {
  "start": 66.652,
  "dur": 8.149,
  "end": 74.801,
  "text": "Each level can branch n ways: O(n^(k+1)) time, O(k) recursion space.",
  "chapter": "2 · Brute force"
 },
 "q1": {
  "start": 75.851,
  "dur": 4.011,
  "end": 79.862,
  "text": "Question 1: with no stop limit, what would you reach for?",
  "chapter": "3 · Intuition"
 },
 "a1": {
  "start": 80.312,
  "dur": 3.563,
  "end": 83.875,
  "text": "Dijkstra. And Dijkstra happily finds 400 for city 3.",
  "chapter": "3 · Intuition"
 },
 "q2": {
  "start": 84.325,
  "dur": 4.608,
  "end": 88.933,
  "text": "Question 2: but that path used 3 flights. What fact did Dijkstra forget?",
  "chapter": "3 · Intuition"
 },
 "a2": {
  "start": 89.383,
  "dur": 5.547,
  "end": 94.93,
  "text": "How many flights it took. The answer depends on (city, flights used), not city alone.",
  "chapter": "3 · Intuition"
 },
 "q3": {
  "start": 95.379,
  "dur": 5.973,
  "end": 101.352,
  "text": "Question 3: what is the cheapest cost to every city using at most 1 flight? At most 2?",
  "chapter": "3 · Intuition"
 },
 "a3": {
  "start": 101.803,
  "dur": 8.448,
  "end": 110.251,
  "text": "Row i = cheapest cost with ≤ i flights. Row i+1 = row i plus one more flight on every edge.",
  "chapter": "3 · Intuition"
 },
 "q4": {
  "start": 110.701,
  "dur": 4.501,
  "end": 115.202,
  "text": "Question 4: what goes wrong if we update the same array while scanning flights?",
  "chapter": "3 · Intuition"
 },
 "a4": {
  "start": 115.652,
  "dur": 9.621,
  "end": 125.273,
  "text": "0→1 writes 100, 1→2 reads it: 200, 2→3 reads that: 400. One round chained three flights.",
  "chapter": "3 · Intuition"
 },
 "a4b": {
  "start": 125.723,
  "dur": 3.157,
  "end": 128.88,
  "text": "Fix: read from the old row, write into a new one.",
  "chapter": "3 · Intuition"
 },
 "ap1": {
  "start": 129.931,
  "dur": 5.291,
  "end": 135.222,
  "text": "Brute-force DFS: O(n^(k+1)) time, O(k) space.",
  "chapter": "4 · Approaches"
 },
 "ap2": {
  "start": 135.671,
  "dur": 8.256,
  "end": 143.927,
  "text": "DFS + memo on (city, flights left): O(k·E) time, O(n·k) space.",
  "chapter": "4 · Approaches"
 },
 "ap3": {
  "start": 144.377,
  "dur": 7.211,
  "end": 151.588,
  "text": "BFS by levels, one level per flight: O(k·E) time, O(n + E) space.",
  "chapter": "4 · Approaches"
 },
 "ap4": {
  "start": 152.038,
  "dur": 5.483,
  "end": 157.521,
  "text": "Dijkstra with stops in the state: O(E·k·log(E·k)) time, O(n·k) space.",
  "chapter": "4 · Approaches"
 },
 "ap5": {
  "start": 157.971,
  "dur": 9.92,
  "end": 167.891,
  "text": "Bellman-Ford, k + 1 rounds: O(k·E) time, O(n) space. The interview pick.",
  "chapter": "4 · Approaches"
 },
 "code1": {
  "start": 168.941,
  "dur": 5.973,
  "end": 174.914,
  "text": "dist[] starts at INF everywhere except src, which costs 0.",
  "chapter": "5 · Code"
 },
 "code2": {
  "start": 175.364,
  "dur": 4.203,
  "end": 179.567,
  "text": "k stops = k + 1 flights, so we run k + 1 rounds.",
  "chapter": "5 · Code"
 },
 "code3": {
  "start": 180.017,
  "dur": 4.395,
  "end": 184.412,
  "text": "Each round copies dist into next: read old, write new.",
  "chapter": "5 · Code"
 },
 "code4": {
  "start": 184.861,
  "dur": 5.077,
  "end": 189.938,
  "text": "Relax every flight: if dist[u] + w beats next[v], take it.",
  "chapter": "5 · Code"
 },
 "code5": {
  "start": 190.389,
  "dur": 4.715,
  "end": 195.104,
  "text": "Return dist[dst], or −1 if it is still INF.",
  "chapter": "5 · Code"
 },
 "dry0": {
  "start": 195.553,
  "dur": 4.949,
  "end": 200.502,
  "text": "Dry run, Example 1. Start: [0, INF, INF, INF].",
  "chapter": "5 · Dry run"
 },
 "dry1": {
  "start": 200.953,
  "dur": 5.397,
  "end": 206.35,
  "text": "Round 0: only 0→1 can fire. dist = [0, 100, INF, INF].",
  "chapter": "5 · Dry run"
 },
 "dry2": {
  "start": 206.8,
  "dur": 9.173,
  "end": 215.973,
  "text": "Round 1: 1→2 gives 200, 1→3 gives 700. 2→3 is skipped: old dist[2] is INF.",
  "chapter": "5 · Dry run"
 },
 "dry3": {
  "start": 216.423,
  "dur": 3.925,
  "end": 220.348,
  "text": "dist[3] = 700. Matches the expected output.",
  "chapter": "5 · Dry run"
 },
 "recap": {
  "start": 221.399,
  "dur": 8.896,
  "end": 230.295,
  "text": "Stops → flights → rounds. Each round reads the old row. O(k·E) time, O(n) space.",
  "chapter": "Recap"
 }
};
export const TOTAL = 231.795;
