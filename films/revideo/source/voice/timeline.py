# Turns the TL|id|start|dur lines the render logs into timeline.json
# Usage: python3 voice/timeline.py render.log timeline.json
import json, os, re, sys
script = {l["id"]: l for l in json.load(open("script.json"))}
voice = json.load(open("voice/durations.json"))   # each line's measured voice length
seen = {}
# an id is whatever lib.ts logs between the first two bars (script.json ids may hold hyphens)
for m in re.finditer(r"TL\|([^|\s]+)\|([\d.]+)\|([\d.]+)", open(sys.argv[1]).read()):
    seen.setdefault(m[1], (float(m[2]), float(m[3])))
missing = [i for i in script if i not in seen]
if missing:
    sys.exit(f"timeline.py: no TL| line in {sys.argv[1]} for {', '.join(missing)}; the timeline and captions would leave them out")
names = ["Intro", "The problem", "Brute force", "Intuition", "Approaches", "C++ + dry run"]
tl = [{"id": i, "start": round(s, 3), "dur": d, "voice": voice[i], "chapter": script[i]["ch"], "chapter_name": names[script[i]["ch"]],
       "text": script[i]["say"], "caption": script[i].get("cap", script[i]["say"])}
      for i, (s, d) in sorted(seen.items(), key=lambda kv: kv[1][0])]
json.dump(tl, open(sys.argv[2], "w"), indent=1, ensure_ascii=False)
# the captions sidecar beside it, as the delivered captions.srt: each caption until 0.05 s before its line ends
def ts(x):
    ms = round(x * 1000); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
srt = "\n".join(f"{i + 1}\n{ts(l['start'])} --> {ts(l['start'] + l['dur'] - 0.05)}\n{l['caption']}\n" for i, l in enumerate(tl))
open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[2])), "captions.srt"), "w", encoding="utf-8").write(srt)
print(len(tl), "lines, ends at", round(tl[-1]["start"] + tl[-1]["dur"], 2))
