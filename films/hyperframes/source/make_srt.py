# Writes captions.srt with the same line splits the video burns in.
import json, os, re
here = os.path.dirname(os.path.abspath(__file__))
TM = json.loads(open(os.path.join(here, "timing.js")).read()[len("window.TIMING = "):-2])
def split(cap):
    if len(cap) <= 76: return [cap]
    mid = len(cap) / 2; best, bd = -1, 1e9
    for m in re.finditer(r"[.:;,?] |… ", cap):
        i = m.start() + 1
        if abs(i - mid) < bd: bd, best = abs(i - mid), i
    if best < 0 or bd > len(cap) * 0.28:
        spaces = [i for i, c in enumerate(cap) if c == " "]
        best = min(spaces, key=lambda i: abs(i - mid)) if spaces else int(mid)   # one long token (a URL): split it
    return [cap[:best].strip(), cap[best:].strip()]
def ts(x):
    h, r = divmod(x, 3600); m, s = divmod(r, 60)
    # the delivered rounding of the fraction, summed to whole ms before splitting, so a ,1000 carries into the seconds
    ms = ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(round((s - int(s)) * 1000))
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
out, k = [], 1
for ln in TM["lines"].values():
    parts = split(ln["cap"]); tot = sum(len(p) for p in parts); t = ln["start"]
    for j, p in enumerate(parts):
        d = (ln["end"] - ln["start"]) * len(p) / tot
        end = ln["end"] + ln.get("pause", 0) if j == len(parts) - 1 else t + d
        out.append(f"{k}\n{ts(t)} --> {ts(end)}\n{p}\n"); k += 1; t += d
open(os.path.join(here, "captions.srt"), "w").write("\n".join(out))
print(k - 1, "captions")
