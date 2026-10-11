"""Narration for the LeetCode 787 Manim explainer.

Each entry is key -> caption text. The caption is burned into the video and is also
what the voice says, after the small spoken-form rewrites in `spoken()`.
Keys are grouped per scene; order matters.
"""
import re

SCENES = {
    "Intro": [
        ("i1", "Cheapest Flights Within K Stops. LeetCode 787."),
        ("i2", "Five parts: the problem, brute force, the intuition, every approach, and the C++ with a dry run."),
    ],
    "Problem": [
        ("p1", "n is the number of cities, numbered 0 to n − 1. Here, n is 4."),
        ("p2", "flights is a list of one-way flights. Each entry is from, to, price."),
        ("p3", "So [0, 1, 100] means: fly from city 0 to city 1 for 100."),
        ("p4", "The other four entries complete the map. They are one-way: 2 flies to 0, but 0 never flies to 2."),
        ("p5", "src is where you start. dst is where you must end. Here, 0 to 3."),
        ("p6", "k limits stops. A stop is a city you land in along the way, not src or dst. Here, k = 1."),
        ("p7", "Return the cheapest total price with at most k stops. If no route fits, return −1."),
        ("p8", "Route 0 → 1 → 3: 100 + 600 = 700. One stop, at city 1. Allowed."),
        ("p9", "Route 0 → 1 → 2 → 3 costs only 400. Cheaper! But it stops at 1 and at 2. Two stops is too many."),
        ("p10", "So the answer is 700. The cheapest route is not always a legal one."),
        ("p11", "Change k and the answer changes. k = 0 needs a direct flight, and there is none: −1. k = 2 makes the 400 route legal."),
        ("p12", "Examples 2 and 3 use a triangle. 0 → 1 → 2 costs 200 with one stop, so k = 1 gives 200."),
        ("p13", "With k = 0, only the direct flight counts: 500."),
    ],
    "Brute": [
        ("b1", "Brute force: from src, try every flight, then every flight from there. Each path is one branch."),
        ("b2", "With k = 1 we may land in at most one city on the way, so a path is at most 2 flights deep. Cut the tree there."),
        ("b3", "Branches that reach 3 in time are candidates. Here there is one: 700. Keep the minimum."),
        ("b4", "Each level can fan out to n cities, and there are k + 1 levels. That is up to n to the power k + 1 paths."),
        ("b5", "Time: O(n^(k+1)). Space is just the recursion depth: O(k)."),
        ("b6", "With 100 cities and k = 10, that is 10^22 paths. We keep re-exploring the same places."),
    ],
    "Intuition": [
        ("q1", "Question 1. The limit counts stops. Is there something simpler to count?"),
        ("a1", "Count flights instead. A route with s stops takes s + 1 flights. So at most k stops means at most k + 1 flights."),
        ("q2", "Question 2. You know the cheapest cost to every city using at most 1 flight. How do you get the cheapest using at most 2?"),
        ("a2", "Try every flight once more. If cost[u] + price beats cost[v], improve v."),
        ("a3", "Start with 0 flights: only src is reachable, at cost 0. One pass over every flight gives row 1. Another pass gives row 2."),
        ("a4", "Row i holds the cheapest cost using at most i flights. The answer is row k + 1 at dst: 700."),
        ("q3", "Question 3. Why keep two rows? Why not update one row in place?"),
        ("a5", "Watch. 0 → 1 sets 100. Then 1 → 2 reads that fresh 100 and sets 200. Then 2 → 3 sets 400. All in one pass."),
        ("a6", "One pass chained three flights and broke the limit. The fix: read the old row, write a new one."),
    ],
    "Approaches": [
        ("c1", "Now every approach, and the idea that moves us to the next one."),
        ("c2", "Brute-force DFS tries every path: O(n^(k+1)) time, O(k) space."),
        ("c3", "The same question repeats: cheapest from this city with this many flights left. Memoize it: O(k·E) time, O(n·k) space."),
        ("c4", "BFS goes one level per flight and keeps a city only when its cost improves: O(k·E) time, O(n + E) space."),
        ("c5", "Dijkstra works if the state carries the stops used: O(E·k·log(E·k)) time, O(n·k) space."),
        ("c6", "Bellman-Ford: k + 1 rounds over two rows. O(k·E) time, O(n) space. Simple, and the interview pick."),
        ("c7", "Why not plain Dijkstra? It always settles the cheapest city first."),
        ("c8", "It settles 3 at 400, through two stops, and never looks at 700 again. With k = 1, 400 is illegal. Wrong answer."),
    ],
    "Code": [
        ("d1", "Here is the C++. dist starts at infinity everywhere, except 0 at src."),
        ("d2", "We run k + 1 rounds. Each round copies dist into next, reads from dist, and writes into next."),
        ("d3", "Round 0. Flight 0 → 1: 0 + 100 beats infinity, so next[1] = 100. Every other flight starts at infinity, so it is skipped."),
        ("d4", "dist becomes 0, 100, ∞, ∞."),
        ("d5", "Round 1. 1 → 2 gives 200. 1 → 3 gives 700. 2 → 3 reads the old dist[2], still infinity, so it is skipped. That skip is the copy doing its job."),
        ("d6", "dist is now 0, 100, 200, 700. Return dist[dst]: 700."),
        ("d7", "O(k·E) time, O(n) space. Remember: k stops means k + 1 flights. Read old, write new."),
    ],
}

LINES = {k: v for scene in SCENES.values() for k, v in scene}


def spoken(text: str) -> str:
    """Rewrite a caption into what the voice should say."""
    s = text
    reps = [
        ("O(n^(k+1))", "O of n to the k plus 1"),
        ("O(E·k·log(E·k))", "O of E k log E k"),
        ("10^22", "10 to the 22"),
        ("O(", "O of "), ("·", " times "),
        ("cost[u]", "cost of u"), ("cost[v]", "cost of v"),
        ("next[1]", "next of 1"), ("dist[2]", "dist of 2"), ("dist[dst]", "dist of destination"),
        ("[0, 1, 100]", "0, 1, 100"),
        ("C++", "C plus plus"), ("LeetCode 787", "LeetCode 7 87"),
        (" → ", " to "), ("−1", "minus 1"), ("n − 1", "n minus 1"),
        (" + ", " plus "), ("k = ", "k equals "), (" = ", " equals "),
        ("∞", "infinity"), ("Bellman-Ford", "Bellman Ford"), ("Brute-force", "Brute force"),
        ("dist", "dist"),
    ]
    for a, b in reps:
        s = s.replace(a, b)
    s = s.replace(")", "").replace("(", " ")
    s = re.sub(r"\bsrc\b", "source", s)
    s = re.sub(r"\bdst\b", "destination", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


if __name__ == "__main__":
    n = 0
    for k, v in LINES.items():
        n += len(v.split())
        print(k, "|", spoken(v))
    print("words", n)
