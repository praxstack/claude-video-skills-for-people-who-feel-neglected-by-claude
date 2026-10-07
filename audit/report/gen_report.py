#!/usr/bin/env python3
"""gen_report.py: build the audit report page (report.html) from data.json and the before/after crops.

data.json is written by hand from the audit log and the workers' reports; crops/ holds <tool>-before.jpg and
<tool>-after.jpg (made by crops.sh). Run: python3 gen_report.py  -> report.html next to this file.
"""
import base64
import html
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(HERE, "data.json")))
E = html.escape


def img(name):
    p = os.path.join(HERE, "crops", name)
    if not os.path.exists(p):
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(open(p, "rb").read()).decode()


def bar_chart(tools):
    """Failing texts before and after, one row per tool, drawn to one scale."""
    mx = max(t["legib_before"] for t in tools)
    w, rowh, left = 640, 34, 150
    h = rowh * len(tools) + 40
    scale = (w - left - 60) / mx
    out = [f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Failing texts per starter, before and after">']
    for i, t in enumerate(tools):
        y = 20 + i * rowh
        b, a = t["legib_before"], t["legib_after"]
        out.append(f'<text x="{left - 10}" y="{y + 15}" text-anchor="end" class="lab">{E(t["name"])}</text>')
        out.append(f'<rect x="{left}" y="{y}" width="{b * scale:.1f}" height="10" class="bar-before"/>')
        out.append(f'<text x="{left + b * scale + 6:.1f}" y="{y + 9}" class="num">{b}</text>')
        if a is None:
            out.append(f'<text x="{left}" y="{y + 25}" class="num muted">after: not finished</text>')
        else:
            out.append(f'<rect x="{left}" y="{y + 13}" width="{max(a * scale, 2):.1f}" height="10" class="bar-after"/>')
            out.append(f'<text x="{left + max(a * scale, 2) + 6:.1f}" y="{y + 22}" class="num">{a}</text>')
    out.append("</svg>")
    return "\n".join(out)


def grade_pill(g):
    cls = {"pass": "ok", "fixed": "fixed", "open": "open", "unverified": "unv"}.get(g, "unv")
    return f'<span class="pill {cls}">{E(g)}</span>'


def section_tools():
    rows = []
    for t in D["tools"]:
        before, after = img(f'{t["id"]}-before.jpg'), img(f'{t["id"]}-after.jpg')
        pics = ""
        if before and after:
            pics = (f'<figure class="pair"><div><img src="{before}" alt="{E(t["name"])} before the audit"><figcaption>before</figcaption></div>'
                    f'<div><img src="{after}" alt="{E(t["name"])} after the fixes"><figcaption>after</figcaption></div></figure>')
        qa = t.get("qa") or {}
        qa_html = ""
        if qa:
            cells = "".join(f"<div><dt>{E(k)}</dt><dd>{E(str(v))}</dd></div>" for k, v in qa.items())
            qa_html = f'<dl class="qa">{cells}</dl>'
        open_items = "".join(f"<li>{E(x)}</li>" for x in t.get("open", []))
        rows.append(f'''
<article class="tool" id="{E(t["id"])}">
  <header><h3>{E(t["name"])}</h3>{grade_pill(t["grade"])}<span class="phase">{E(t["phase"])}</span></header>
  {pics}
  <p class="legib"><strong>Text check:</strong> {t["legib_before"]} texts broke the 26 px / 4.5:1 rule before{
      f", {t['legib_after']} after (smallest {t['smallest_after']} px, lowest contrast {t['contrast_after']}:1)" if t.get("legib_after") is not None else "; the fix was not finished when this report was written"}.</p>
  <p>{E(t["note"])}</p>
  {qa_html}
  {f"<p class='open-h'>Still open</p><ul class='open-l'>{open_items}</ul>" if open_items else ""}
</article>''')
    return "\n".join(rows)


def table(rows, head):
    th = "".join(f"<th>{E(h)}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tw"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def section_findings():
    rows = []
    for f in D["findings"]:
        rows.append([f'<code>{E(f["id"])}</code>', f'<span class="sev {E(f["severity"])}">{E(f["severity"])}</span>',
                     E(f["title"]), f'{E(f["evidence"])}', grade_pill(f["status"])])
    return table(rows, ["id", "severity", "defect", "evidence", "status"])


def section_security():
    rows = []
    for f in D["security"]:
        rows.append([f'<code>{E(f["id"])}</code>', f'<span class="sev {E(f["severity"])}">{E(f["severity"])}</span>',
                     E(f["title"]), E(f["evidence"]), grade_pill(f["status"])])
    return table(rows, ["id", "risk", "finding", "evidence and fix", "status"])


def lis(items):
    return "".join(f"<li>{x}</li>" for x in items)


page = f'''<title>Video Skills Audit</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
/* layout: one reading column, 72ch, evidence tables and image pairs may run wider inside it */
:root {{
  --bg: #f6f4ef; --fg: #1d1f24; --muted: #5f6572; --line: #d9d4c8; --card: #ffffff;
  --accent: #b4481f; --ok: #2e7d4f; --fixed: #1f5fa8; --open: #b4481f; --unv: #7a6f5c;
  --before: #c96a3f; --after: #2e7d4f;
  --display: "IBM Plex Sans", "Helvetica Neue", Arial, sans-serif;
  --mono: "IBM Plex Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
}}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{
  --bg: #15171c; --fg: #ece8df; --muted: #a39d90; --line: #343843; --card: #1d2026;
  --accent: #e2794a; --ok: #5fbf85; --fixed: #6ea6e8; --open: #e2794a; --unv: #b3a68f;
  --before: #e2794a; --after: #5fbf85; color-scheme: dark; }} }}
:root[data-theme="dark"] {{
  --bg: #15171c; --fg: #ece8df; --muted: #a39d90; --line: #343843; --card: #1d2026;
  --accent: #e2794a; --ok: #5fbf85; --fixed: #6ea6e8; --open: #e2794a; --unv: #b3a68f;
  --before: #e2794a; --after: #5fbf85; color-scheme: dark; }}
body {{ background: var(--bg); color: var(--fg); font-family: var(--display); font-size: 16px; line-height: 1.5; margin: 0; }}
.wrap {{ max-width: 76rem; margin: 0 auto; padding-block: 2rem 4rem; padding-inline: 16px; }}
h1 {{ font-size: clamp(1.8rem, 4vw, 2.6rem); line-height: 1.1; margin: 0 0 .4rem; text-wrap: balance; letter-spacing: -.01em; }}
h2 {{ font-size: 1.35rem; margin: 2.6rem 0 .8rem; padding-top: .8rem; border-top: 1px solid var(--line); text-wrap: balance; }}
h3 {{ font-size: 1.1rem; margin: 0; }}
p {{ max-width: 72ch; }}
.sub {{ color: var(--muted); max-width: 72ch; margin-top: 0; }}
.kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin: 1.4rem 0; }}
.kpi {{ background: var(--card); border: 1px solid var(--line); border-radius: 6px; padding: 12px 14px; }}
.kpi b {{ display: block; font-size: 1.9rem; font-weight: 600; letter-spacing: -.02em; font-variant-numeric: tabular-nums; }}
.kpi span {{ color: var(--muted); font-size: .85rem; }}
.chart {{ background: var(--card); border: 1px solid var(--line); border-radius: 6px; padding: 12px; max-width: 760px; }}
.lab {{ font: 500 13px var(--display); fill: var(--fg); }}
.num {{ font: 12px var(--mono); fill: var(--fg); font-variant-numeric: tabular-nums; }}
.num.muted {{ fill: var(--muted); }}
.bar-before {{ fill: var(--before); }} .bar-after {{ fill: var(--after); }}
.legend {{ display: flex; gap: 18px; font-size: .85rem; color: var(--muted); margin: 6px 0 0; }}
.legend i {{ display: inline-block; width: 12px; height: 10px; margin-right: 6px; vertical-align: middle; }}
.tool {{ background: var(--card); border: 1px solid var(--line); border-radius: 6px; padding: 16px; margin: 14px 0; min-width: 0; }}
.tool header {{ display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-bottom: 8px; }}
.phase {{ color: var(--muted); font-family: var(--mono); font-size: .8rem; }}
.pill {{ font: 500 .75rem var(--mono); text-transform: uppercase; letter-spacing: .06em; padding: 2px 8px; border-radius: 3px; border: 1px solid currentColor; }}
.pill.ok {{ color: var(--ok); }} .pill.fixed {{ color: var(--fixed); }} .pill.open {{ color: var(--open); }} .pill.unv {{ color: var(--unv); }}
.sev {{ font: 500 .75rem var(--mono); text-transform: uppercase; letter-spacing: .05em; }}
.sev.high {{ color: var(--open); }} .sev.medium {{ color: var(--accent); }} .sev.low, .sev.info {{ color: var(--muted); }}
.pair {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 12px; margin: 10px 0; }}
.pair img {{ width: 100%; height: auto; border-radius: 4px; border: 1px solid var(--line); display: block; }}
.pair figcaption {{ font: 500 .75rem var(--mono); text-transform: uppercase; letter-spacing: .06em; color: var(--muted); margin-top: 4px; }}
.legib {{ font-size: .95rem; }}
.qa {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 8px 14px; margin: 10px 0 0; }}
.qa dt {{ font: 500 .72rem var(--mono); text-transform: uppercase; letter-spacing: .05em; color: var(--muted); }}
.qa dd {{ margin: 0; font-variant-numeric: tabular-nums; }}
.open-h {{ font-weight: 600; margin: 12px 0 2px; }}
.open-l {{ margin: 0; padding-left: 1.2rem; }}
.tw {{ overflow-x: auto; }}
table {{ border-collapse: collapse; width: 100%; font-size: .92rem; }}
th, td {{ text-align: left; vertical-align: top; padding: 8px 10px; border-bottom: 1px solid var(--line); }}
th {{ font: 500 .75rem var(--mono); text-transform: uppercase; letter-spacing: .05em; color: var(--muted); }}
code {{ font-family: var(--mono); font-size: .88em; }}
ul {{ padding-left: 1.2rem; }} li {{ margin: 4px 0; max-width: 72ch; }}
.ask {{ background: var(--card); border-left: 4px solid var(--accent); padding: 12px 16px; margin: 1rem 0; }}
.src a {{ color: inherit; }}
a {{ color: var(--fixed); }}
@media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; transition: none !important; }} }}
</style>
<div class="wrap">
<h1>Video Skills Audit</h1>
<p class="sub">{E(D["subtitle"])}</p>

<div class="kpis">
{"".join(f'<div class="kpi"><b>{E(str(k["n"]))}</b><span>{E(k["label"])}</span></div>' for k in D["kpis"])}
</div>

<h2>What was wrong, in one picture</h2>
<p>The skills' own quality bar says no text under 26 px and contrast of at least 4.5:1. Nothing checked it. A new offline check measured every text in each starter's review stills (bars: texts breaking the rule, before the audit and after the templates were re-laid-out).</p>
<div class="chart">{bar_chart(D["tools"])}
<p class="legend"><span><i style="background:var(--before)"></i>before</span><span><i style="background:var(--after)"></i>after</span></p></div>

<h2>Each skill, before and after</h2>
<p>Every starter film was made again from scratch from its template, on this machine, through all eight gates. The crops are the same moment of the same film before and after the fix. Grades: <b>pass</b> all gates and checks pass; <b>fixed</b> a defect was found and the fix verified; <b>open</b> something is still below the bar; <b>unverified</b> I could not check it here.</p>
{section_tools()}

<h2>Pipeline defects found by running it</h2>
{section_findings()}

<h2>Security</h2>
<p>{E(D["security_intro"])}</p>
{section_security()}

<h2>Does Claude pick the right skill?</h2>
<p>{E(D["trigger"])}</p>

<h2>Voice, and what I could not hear</h2>
<ul>{lis(D["voice"])}</ul>

<h2>Against the reference film</h2>
<p>{E(D["reference"])}</p>

<h2>What is still below the bar</h2>
<p>These are the defects left after the audit, each with what it would take. The decision is yours.</p>
<ul>{lis(D["still_open"])}</ul>
<div class="ask"><b>Fix now or in a new session?</b> Reply naming the items to fix in this thread; anything not named stays listed in the repo's audit notes.</div>

<h2>What I did not verify</h2>
<ul>{lis(D["not_verified"])}</ul>

<h2>How skills like these should be judged</h2>
<p>From the research memo (sources in the memo, in the repo at <code>audit/research-memo.md</code>). The parts that changed this audit:</p>
<ul>{lis(D["research"])}</ul>

<h2>Method</h2>
<ul>{lis(D["method"])}</ul>
<p class="src">Fixes: <a href="{E(D["pr"])}">pull request #1</a>. Audit log, calibration pages and before/after measurements are in the repo's <code>audit/</code> folder on that branch.</p>
</div>
'''
open(os.path.join(HERE, "report.html"), "w", encoding="utf-8").write(page)
print("wrote report.html", len(page) // 1024, "KB")
