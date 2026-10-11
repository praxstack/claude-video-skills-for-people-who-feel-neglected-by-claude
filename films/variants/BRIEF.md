# Brief: LeetCode 787 explainer video, one variant per tool

The learner is preparing for software engineering interviews and asked for explainer videos as polished as the best "Claude made this animation" posts on X.

## Content (all variants)
LeetCode 787, Cheapest Flights Within K Stops. Five chapters, each kept short:
1. **Problem:** what n, flights `[from,to,price]`, src, dst and k mean. A stop is a city between src and dst. The output is the cheapest price using at most k stops, or -1.
2. **Brute force:** DFS over every route, up to k+1 flights. Time O(n^(k+1)), space O(k).
3. **Intuition:** k stops is the same as at most k+1 flights. Let row i be the cheapest cost to each city using at most i flights; row i+1 is row i plus one more flight. Trap: updating the same array in place lets one round chain several flights.
4. **Approaches:**
   - brute DFS: O(n^(k+1)) time, O(k) space
   - DFS + memo on (city, flights): O(k·E) time, O(n·k) space
   - BFS by levels: O(k·E) time, O(n+E) space
   - Dijkstra with stops in the state: O(E·k·log(E·k)) time, O(n·k) space
   - Bellman-Ford with k+1 rounds: O(k·E) time, O(n) space. This is the interview pick.
   - Plain Dijkstra fails because it reaches city 3 for 400 using 3 flights when k = 1.
5. **C++ code plus a dry run of Example 1.**

## Verified facts (compiled and run, use exactly)
Example 1: n=4, flights=[[0,1,100],[1,2,100],[2,0,100],[1,3,600],[2,3,200]], src=0, dst=3, k=1. Output 700.
- Routes: 0→1→3 costs 700 with 1 stop (allowed). 0→1→2→3 costs 400 with 2 stops (not allowed).
- With k=2 the output is 400; with k=0 it is -1.

Example 2: n=3, flights=[[0,1,100],[1,2,100],[0,2,500]], src=0, dst=2, k=1. Output 200.

Example 3: the same as Example 2 with k=0. Output 500.

Dry run of Bellman-Ford on Example 1 (INF = unreachable):
- start: [0, INF, INF, INF]
- round 0: [0, 100, INF, INF]. Only flight 0→1 updates.
- round 1: [0, 100, 200, 700]. 1→2 gives 200 and 1→3 gives 700. 2→3 is skipped because the old dist[2] is INF.
- In-place (wrong) round 0 gives [0, 100, 200, 400].

C++:
```cpp
int findCheapestPrice(int n, vector<vector<int>>& flights, int src, int dst, int k) {
    const int INF = 1e9;
    vector<int> dist(n, INF);
    dist[src] = 0;
    for (int round = 0; round <= k; ++round) {      // k stops = k+1 flights
        vector<int> next = dist;                    // read old, write new
        for (auto& f : flights) {
            int u = f[0], v = f[1], w = f[2];
            if (dist[u] != INF && dist[u] + w < next[v])
                next[v] = dist[u] + w;
        }
        dist = next;
    }
    return dist[dst] == INF ? -1 : dist[dst];
}
```

## Output contract
- Write everything to /mnt/project-files/explainers/variants/<your-slug>/.
  - `<slug>.mp4`: 1920x1080 (or 1280x720 if the renderer can't do 1080), H.264, yuv420p, 2 to 5 minutes.
  - `timeline.json`: an array of {start, dur, chapter, text}, one entry per scene, giving the narration line for each scene. It is used later to add an edge-tts voice.
  - `NOTES.md`: in 5 lines or fewer, the tool, its version, the render command, the style you chose, and anything that failed.
- Burn captions into the video. edge-tts and similar voice services are blocked from this sandbox, so leave the audio silent or add simple synthesized music.
- Keep source code in that folder so the learner can re-render it. Delete large temporary frame dumps when you finish.
- Quality bar: this is the whole point. Use smooth eased motion and one persistent visual subject carried across scenes. Every action should visibly produce a result; avoid slideshow cuts. Use a deliberate palette and real typography. Keep text readable and clear of overlaps. Check your render with a contact sheet before finishing:
  `ffmpeg -i x.mp4 -vf "fps=1/8,scale=480:-1,tile=4x6" -frames:v 1 sheet.png`, then look at the sheet.
- Reference videos for the quality bar are in /mnt/user-data/uploads/hearth/*/*.mp4. Sample frames from them; don't copy them. Motion principles: /tmp/claude-0/-home-claude/7314ab58-7dbb-5a9b-b525-5667404839ff/scratchpad/motion-video-kit/business-motion-film/references/motion-grammar.md

## Environment notes
- Chromium: executablePath /opt/pw-browsers/chromium. Never run "playwright install".
- npm and pip work through a proxy. Google Fonts and gstatic fail TLS, so bundle fonts from npm (`@fontsource/*`) or use system fonts.
- Manim CE 0.21 is already installed in a venv at /tmp/claude-0/-home-claude/7314ab58-7dbb-5a9b-b525-5667404839ff/scratchpad/mvenv. LaTeX is not installed, so use Text, not MathTex.
- ffmpeg is installed.
- /mnt/project-files is shared with other agents. Write only inside your own folder.
- Install only the packages your tool needs. If a package can't be installed, say so in NOTES.md and fall back as your prompt says. Don't try other download routes.
- Report honestly. If you render something less than asked, say exactly what and why.
