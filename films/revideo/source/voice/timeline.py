# Turns the TL|id|start|dur lines the render logs into timeline.json
# Usage: python3 voice/timeline.py render.log timeline.json
import json, re, sys
script = {l["id"]: l for l in json.load(open("script.json"))}
seen = {}
for m in re.finditer(r"TL\|(\w+)\|([\d.]+)\|([\d.]+)", open(sys.argv[1]).read()):
    seen.setdefault(m[1], (float(m[2]), float(m[3])))
names = ["Intro", "The problem", "Brute force", "Intuition", "Approaches", "C++ + dry run"]
tl = [{"id": i, "start": round(s, 3), "dur": d, "chapter": script[i]["ch"], "chapter_name": names[script[i]["ch"]],
       "text": script[i]["say"], "caption": script[i].get("cap", script[i]["say"])}
      for i, (s, d) in sorted(seen.items(), key=lambda kv: kv[1][0])]
json.dump(tl, open(sys.argv[2], "w"), indent=1, ensure_ascii=False)
print(len(tl), "lines, ends at", round(tl[-1]["start"] + tl[-1]["dur"], 2))
