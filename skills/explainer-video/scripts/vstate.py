#!/usr/bin/env python3
"""vstate.py: the state machine every video skill in this repo runs on.

A video is built in eight phases, always in this order:

    brief -> script -> voice -> visuals -> render -> mix -> qa -> deliver

The state lives in <project>/.video-state.json, so a run that is interrupted (a crash,
a closed laptop, a 2-hour job cap) resumes exactly where it stopped: run `status` and do
the next step it prints. `advance` refuses to move on until the current phase passes its
gate, so nothing reaches "deliver" without passing every check before it.

Commands (run from anywhere; --project defaults to the current directory):
  init     --tool <name> --slug <slug> [--format dsa-5part|general] [--width 1920 --height 1080 --fps 30]
  status   show the phase, what passed, and the exact next step
  check    [phase]           run a phase's gate without advancing
  advance                    run the current gate; if it passes, move to the next phase
  reopen   <phase> --reason "..."   go back (later phases become stale and must pass again)
  attest   <phase> "<what you looked at and what you found>" [--file path]
  pilot    [--lines id,id,... | --seconds 20] [--to pilot]   start a 20 to 30 s pilot project from this film's lines
  approve  pilot|speech "<what the owner said, and where>"   the owner heard the pilot, or the lines nobody could check
  waive    pilot|review-p1|review-p2 "<why this film does not need it>"   (reported to the owner)
  note     "<decision or fact worth keeping>"
  limit    "<what is not possible here>" --tried "<attempt 1 and result>" --tried "<attempt 2 and result>"
  set      key=value [key=value ...]   (config: silent, final, deliver, source, stills, min_minutes, max_minutes,
                             cost_per_min)
  notes-md                   print a NOTES.md skeleton filled from the state (engine, limits, versions)
  report                     print the delivery summary for the final message

Exit codes: 0 ok, 1 gate failed, 2 usage error.
"""
import argparse
import datetime as _dt
import hashlib
import html
import json
import math
import os
import re
import subprocess
import sys
import unicodedata
import urllib.parse

PHASES = ["brief", "script", "voice", "visuals", "render", "mix", "qa", "deliver"]
STATE = ".video-state.json"
# the film contract's version (references/film-contract.md). `init` stamps it on the project, and a check added in a
# later version blocks only the films started under it: an older project gets it as a warning, so an update of these
# scripts never sends a film that already passed back to an earlier phase
CONTRACT = 3
COST_LOG = "cost-log.json"
NATURAL_ENGINES = {"kokoro", "edge-tts", "piper", "elevenlabs", "openai-tts", "azure-tts", "google-tts", "recorded"}
ROBOTIC_ENGINES = {"espeak", "espeak-ng", "say", "sapi", "speechsynthesis", "pyttsx3", "festival", "flite"}
# a caption is the written form of the sentence the voice says: this share of their words (spoken.words) must agree
CAP_AGREE = 0.6
# a caption must not contradict its voice: a dropped "not", "greater" for "less", "at most" for "more than", another
# number (spoken.contradiction). Numbers are compared by value, so 787 and "seven eighty seven" agree

# A film cannot be clicked. Narration written for an interactive page ("Try it with the slider") was reused in a film,
# so the viewer was told to do something they cannot. These match the wording only where it is addressed to the
# viewer: an imperative at the start of a sentence, "you can/could/will ..." with the verb, or the slider itself.
# Only wording that can mean nothing but a screen is caught, so narration passes: "drag slows the ball", "drag each
# point toward its centroid", "press the dough flat", "scroll through the array", "hover your hand over the pan",
# "if you click your fingers", "try it yourself" (the viewer thinks it through) and "type a number into the
# calculator" all pass. Caught: click/tap/hover over/mouse over something; drag, press, hit, select or toggle a
# control (slider, button, checkbox ...); press play/enter; scroll down; type into; "Click Run" (a named button);
# anything the viewer is told they "can" or "will" do to a thing on screen; and any use of a slider.
_UI_ONE = (r"(?:slider|button|handle|knob|toggle|switch|checkbox|check\s+box|dropdown|drop-down|menu|icon|link|tab|"
           r"scrollbar|text\s*box|input\s+field|cursor|mouse|screen)")
_UI = _UI_ONE + r"(?:es|s)?"                                       # ("switches", "text boxes")
# a word after an initialism that names on with it ("the U.S. Army", "the U.K. Parliament")
ORG_NEXT = (r"(?:Army|Navy|Air|Marine|Marines|Census|Senate|Congress|Government|Department|Bureau|Court|Supreme|"
            r"Treasury|Postal|State|States|House|Federal|National|Open|Dollar|Dollars|Embassy|Constitution|Capitol|Mint|"
            r"Coast|Patent|Office|Forces|Military|Steel|Bank|Highway|Route|Interstate|Space|Chamber|President|Attorney|"
            r"Secretary|Ambassador|Senator|Agency|Division|Parliament|Prime|Minister|Ministry|Crown|Royal|Pound|Food|Customs|"
            r"Border|Health|Energy|Labor|Justice|Defense|Postal|Commission|Council|Central|Security|General|Assembly|"
            r"Union|Court|Member|Members)")
_DET = r"(?:the|this|that|these|those|a|an|any|each|every|your|one\s+of\s+the)\s+(?:[\w-]+\s+){0,2}"
_AT = r"(?:on\s+|over\s+)?(?:the|this|that|these|those|it|them|a|an|each|every|any|here|anywhere|there)\b"
_THING = r"(?:node|point|cell|edge|vertex|bar|box|square|circle|dot|card|item|row|column|tile|arrow|leaf|slice)s?\b"
# (a control needs no "the" before it where the instruction ends there or says where: "Click button.", "Drag
# slider right.", "Toggle switch.", "Tap screen to start"; "Check links before you ship" is advice)
_BARE_END = r"(?=\s*(?:[.!?,;:]|$|\s+(?:to|then|left|right|up|down|again|once|twice|now)\b))"
_BARE_UI = rf"{_UI}\b{_BARE_END}"
# (after check, select or hit, a "to" before "the", "a"... says where controls lead: "Check links to the next node"
# describes a list; "Hit buttons to start", "Select tabs to compare" are still a click)
_TO_WHERE = r"(?:the|a|an|its|their|his|her|our|your|my|this|that|these|those|each|every|other|another|next|(?-i:[A-Z])\w*)\b"
# (and "check" before "to" is a click only with what a control does: "Check tabs to compare", "Check buttons to
# enable the feature", "Check checkboxes to agree"; "Check links to make sure they work", "Check links to detect
# cycles", "Check handles to prevent leaks" are advice)
_CLICK_FOR = (r"(?:compare|enable|disable|agree|accept|continue|proceed|start|begin|open|close|toggle|select|choose|pick|"
              r"switch|turn|activate|deactivate|show|hide|reveal|expand|collapse|filter|include|exclude|opt|apply|submit|"
              r"save|subscribe|join|sign|play|pause|view|unlock|add|remove|mark|vote|rate|answer|reply|delete|edit|download|"
              r"upload|send|share|install|export|print|archive|buy|copy|rename)\b"
              r"(?!\s+(?:are|is|was|were|works|stay|stays|appear|appears|shows|looks|have|has|gets)\b|"
              r"\s+(?:in|for|on|when|while|before|after|under|with)\s+(?:dark|light|keyboard|mobile|release|production|"
              r"\w+ing)\b)")
_BARE_UI_CHECK = (rf"(?:{_UI}\b(?=\s*(?:[.!?,;:]|$|\s+(?:then|left|right|up|down|again|once|twice|now)\b))"
                  rf"|(?!links?\b|tabs?\b){_UI_ONE}\b(?=\s+to\b)|{_UI}\b(?=\s+to\s+{_CLICK_FOR}))")
_BARE_UI_SOFT = (rf"(?:{_UI}\b(?=\s*(?:[.!?,;:]|$|\s+(?:then|left|right|up|down|again|once|twice|now)\b))"
                 rf"|(?!links?\b|tabs?\b){_UI_ONE}\b(?=\s+to\b)|{_UI}\b(?=\s+to\s+(?!{_TO_WHERE})[a-z]))")
_ACT = (rf"(?:(?:(?:double|right|left|ctrl|cmd|shift|alt|option)[-\s]?)?(?:click|tap)\s+(?:{_AT}|(?:on\s+)?{_THING}|"
        rf"(?:on\s+)?{_BARE_UI})"
        r"|(?:hover|mouse)\s+(?:over|on)\b"
        rf"|(?:drag|press|toggle|tick|untick|uncheck)\s+(?:on\s+)?(?:{_DET}{_UI}\b|{_BARE_UI})"
        rf"|grab\s+(?:on\s+)?(?:{_DET}{_UI}\b|{_UI_ONE}\b{_BARE_END})"   # ("Grab handles to carry the pot" are a pot's)
        rf"|(?:hit|select)\s+(?:on\s+)?(?:{_DET}{_UI}\b|{_BARE_UI_SOFT})"
        rf"|check\s+(?:on\s+)?(?:{_DET}{_UI}\b|{_BARE_UI_CHECK})"
        r"|press\s+(?:play|pause|enter|return|space(?:bar)?|escape)\b|press\s+any\s+key\s+to\b"
        # (hit names a key only where the instruction ends or goes on: "Hit Enter to continue", "Hit space."; "Hit
        # escape velocity" and "Hit return on investment" are prose)
        r"|hit\s+(?:the\s+)?(?:play|pause|enter|return|space(?:\s?bar)?|escape|esc)\b"
        r"(?=\s*(?:[.!?,;:]|$|\s+(?:key|button|to|and|then|again|once|twice|now)\b))|hit\s+any\s+key\b"
        r"|(?:press|hit)\s+the\s+(?:enter|return|space|escape|esc|tab|backspace|delete|shift|ctrl|alt)\s+(?:key|bar)\b"
        r"|press\s+(?:ctrl|cmd|command|alt|option|shift)\b"
        r"|(?:(?:double|right|left|ctrl|cmd|shift|alt|option)[-\s]?)?(?:click|tap)(?=\s*(?:[.!?]|$|to\b|and\b|here\b))|scroll\s+(?:down|up|back\s+up)\b"
        r"|try\s+(?:clicking|tapping|dragging|scrolling|hovering|toggling|sliding|pressing|swiping|pinching)\b"
        # a touch screen's gestures: "Swipe left to continue", "Pinch to zoom in"
        r"|swipe\s+(?:up|down|left|right|to|through|across|between|away|on|back)\b|swipe(?=\s*(?:[.!?]|$))"
        r"|swipe\s+(?:the|this|that|a|an|it|each|every|any)\b(?:\s+[\w-]+){0,2}\s+(?:away|left|right|up|down|off|aside)\b"
        r"|pinch\s+(?:to|in|out|the)\b|pinch(?=\s*(?:[.!?]|$))"
        r"|type\s+(?:in|into)\b)")
# what the viewer is told they can do: here any object counts ("you can drag the point")
_YOUR_ACT = rf"(?:{_ACT}|drag\s+{_DET}[\w-]+)"
# ("let's" asks the viewer along: "Let's click the button to continue")
_LEAD = (r"(?:(?:now|so|okay|ok|go\s+ahead\s+and|feel\s+free\s+to|just|please|first|then|next|and|here|again|also|"
         r"simply|let['\u2019]s|let\s+us)[,\s]+)*")
_SENT = r"(?:^|(?<=[.!?;:,—–(\"“])\s*|\n\s*)"
_MODAL = r"(?:can|could|should|will|may|might|must|need\s+to|have\s+to|get\s+to|now|just|then|also)"
VIEWER_CLICKS = re.compile(
    rf"{_SENT}{_LEAD}{_ACT}"                                                # Click the node. To see more, click it.
    rf"|\byou(?:'ll|'d|\s+{_MODAL})(?:\s+(?:also|just|then|now|simply))?\s+{_YOUR_ACT}"  # you can drag the point
    rf"|\b(?:as|when|if|once|while)\s+you\s+{_ACT}"                      # as you drag the slider
    r"|\b(?:use|move|drag|slide|grab|adjust|with|using|turn|push|pull|set|change)\s+(?:the|this|that|a|each|your)\s+"
    r"(?:[\w-]+\s+)?slider\b"                                              # with the slider
    # a control nothing else is called: "Use the dropdown to choose", "Open the dropdown", "Tick the checkbox"
    r"|\b(?:use|open|close|expand|choose|pick|select|fill\s+in|type\s+in|tick|untick|check|uncheck|scroll)\s+"
    r"(?:the|this|that|a|each|your)\s+(?:[\w-]+\s+)?(?:dropdown|drop-down|checkbox|check\s+box|text\s*box|input\s+field"
    r"|scrollbar)s?\b"
    r"|\b(?:choose|pick|select)\b[^.!?]{0,40}?\bfrom\s+(?:the|this|that|a)\s+(?:[\w-]+\s+)?(?:dropdown|drop-down)\b"
    # "Type your name into the input field", "Enter a number in the text box"
    # (told to the viewer: "Next, we type 42 into the input box" is the narrator showing it)
    rf"|(?:{_SENT}{_LEAD}|\byou(?:'ll|\s+{_MODAL})?\s+)(?:type|enter|write|paste)\b[^.!?]{{0,40}}?\b(?:in|into)\s+"
    r"(?:the|this|that|a|your)\s+(?:[\w-]+\s+)?"
    r"(?:text\s*box|input\s+field|input\s+box|search\s+box|search\s+bar|form\s+field)\b"
    rf"|{_SENT}{_LEAD}(?:open|use)\s+the\s+(?:[\w-]+\s+)?menu(?=\s*(?:[.!?]|$|\s+(?:to|and|then)\b))",  # "Open the menu."
    re.I)
# a named button, which only a capital letter tells from narration: "Click Run.", "Tap Next", "Press Enter"
# Click and Tap name a button before "and", "to", "then"...; Press, Hit and Select also start prose ("Hit Points and
# Mana drop", "select Kruskal and compare"), so for them only punctuation, the line's end or "button" may follow
_LEAD_CAP = (r"(?:^|[.!?;:,]\s+|\n\s*|\b[Yy]ou(?:'ll|'d|\s+(?:can|could|should|will|may|might|must|need\s+to|have\s+to|"
             r"get\s+to|just|then|now|also))\s+)(?:(?:[Nn]ow|[Tt]hen|[Ss]o|[Jj]ust|[Nn]ext|also|simply|[Ll]et['\u2019]s|[Ll]et\s+us)\s+)?")
NAMED_BUTTON = re.compile(
    _LEAD_CAP + r"(?:[Cc]lick|[Tt]ap)\s+(?:on\s+)?[A-Z][\w-]*(?=\s*(?:[.!?,;:]|$|\s+(?:button|then|and|to|again|now|or)\b))"
    r"|" + _LEAD_CAP + r"(?:[Pp]ress|[Hh]it|[Ss]elect)\s+(?:on\s+)?[A-Z][\w-]*(?=\s*(?:[.!?;:]|$|\s+button\b))"
    # one lower-case word that ends the sentence is a control too: "Click submit.", "Tap next.", "Press enter."
    r"|" + _LEAD_CAP + r"(?:[Cc]lick|[Tt]ap|[Pp]ress)\s+(?:on\s+)?(?:enter|submit|next|play|pause|start|stop|send|save|run|"
    r"go|ok|okay|continue|back|reset|space|escape|delete|done|apply|share|subscribe|here|it|once|twice|cancel|download|"
    r"upload|install|deploy|tab|edit|login|open|close|refresh|retry|confirm|accept|copy|paste)(?=\s*(?:[.!?]|$))")


# the same asked in the other languages Kokoro speaks: the viewer told to click, tap, drag or use a slider
# ("Haz clic en el botón", "Cliquez sur", "Trascina il punto", "ボタンをクリックして", "点击按钮", "बटन पर क्लिक करें")
FOREIGN_CLICKS = {
    # (only a form that is told to the viewer, or a verb on a control: "El algoritmo selecciona el mínimo" and "O
    # usuário toca na tela" describe; "Toque final" is a noun)
    "es": r"\b(?:haz|hagan?|den?)\s+(?:clic|click|doble\s+clic)\b|\b(?:pulsa|pulse|presiona|presione|toca|toque|arrastra|"
          r"arrastre|desliza|deslice|selecciona|seleccione|usa|use|mueve|mueva)\s+(?:en\s+|sobre\s+)?(?:el|la|este|esta|"
          r"ese|esa)\s+(?:control\s+deslizante|deslizador|slider|bot[oó]n|enlace|icono|casilla|men[uú])\b|"
          r"\b(?:pulsa|pulse|toca|toque|haz\s+clic)\s+aqu[ií]\b",
    # (a click needs "sur" or "ici" after it, any other verb a control: "Sélectionnez les données" and "Déplacez le
    # pivot" are the lesson's own steps, "Appuyez-vous sur cette idée" is "rely on")
    "fr": r"\b(?:cliquez|appuyez|touchez)\s+(?:sur|ici)\b|"
          r"\b(?:cliquez|appuyez|touchez|glissez|faites\s+glisser|s[ée]lectionnez|d[ée]placez|clique|appuie|touche|"
          r"fais\s+glisser|utilise|utilisez|bouge|bougez)\s+(?:sur\s+)?(?:le|la|ce|cette|l['’])\s*"
          r"(?:curseur|bouton|lien|ic[oô]ne|case|menu|slider)\b",
    "it": r"\b(?:fai|fate)\s+clic\b|\b(?:cliccate|premete|toccate|trascinate|selezionate)\b|"
          r"\b(?:clicca|premi|tocca|trascina|seleziona|usa|sposta)\s+(?:su\s+)?(?:il|lo|la|questo|questa)\s+"
          r"(?:cursore|pulsante|bottone|link|icona|casella|men[uù]|slider)\b|\b(?:clicca|tocca|premi)\s+qui\b",
    "pt": r"\b(?:cliquem|toquem|arrastem|pressionem)\b|\b(?:clique|clica|toque|toca|arraste|arrasta|pressione|pressiona|"
          r"selecione|seleciona|use|usa|mova|move)\s+(?:em\s+|no\s+|na\s+)?(?:o\s+|a\s+|este\s+|esta\s+)?"
          r"(?:controle\s+deslizante|cursor|bot[aã]o|link|[ií]cone|caixa|menu|slider)\b|\b(?:clique|toque)\s+aqui\b",
    "ja": r"(?:クリック|タップ|ドラッグ|スワイプ|押)して(?:ください|みて)|スライダーを(?:動かして|ドラッグして)",
    "zh": r"(?:请|請)(?:点击|點擊|单击|單擊|点一下|拖动|拖動|拖拽)|(?:点击|點擊|单击|單擊|拖动|拖動)(?:这里|這裡|此处|此處|"
          r"按钮|按鈕|下方|下面|屏幕|滑块|滑塊)",
    "hi": r"(?:क्लिक|टैप|ड्रैग)\s+(?:करें|करो|कीजिए)|स्लाइडर\s+को\s+(?:खिसकाएं|खिसकाओ|हिलाएं)",
}


FOREIGN_SUBJECT = re.compile(r"\b(?:usuari[oa]s?|lector(?:es)?|cliente?s?|jugador(?:es)?|utilisat(?:eur|rice)s?|usagers?|"
                             r"lecteurs?|joueurs?|usu[aá]ri[oa]s?|utilizador(?:es)?|jogador(?:es)?|utent[ei]|giocator[ei]|"
                             r"él|ella|elle|ele|ela|lui|lei)\b|用户|用戶|使用者|玩家|客户|顾客|当|當|ユーザー|利用者", re.I)


def viewer_clicks(text, lang=None):
    """The phrase in `text` that asks the viewer to interact (click, drag, use the slider ...), or None. A film in
    another language is read for that language's phrases too."""
    m = VIEWER_CLICKS.search(str(text or "")) or NAMED_BUTTON.search(str(text or ""))
    code = str(lang or "").lower().split("-")[0]
    if not m and code in FOREIGN_CLICKS:
        # (a click someone else makes is described, not asked: "Cuando el usuario pulsa el botón", "当用户点击按钮时")
        for c in re.finditer(FOREIGN_CLICKS[code], str(text or ""), re.I):
            clause = re.split(r"[.!?;:,，。；：！？]", str(text)[:c.start()])[-1]
            if not FOREIGN_SUBJECT.search(clause):
                m = c
                break
    return m.group(0).strip(" \n\"“(.!?;:,") if m else None

SCRIPTS = os.path.dirname(os.path.abspath(__file__))  # hints print runnable paths
_HINTS = {
    "brief": "Write brief.md (sections: Topic, Audience, One idea, Picture first, Format, Persistent subject, Style, "
             "Facts, Output). For code topics, compile and run the solution and paste the real outputs under Facts.",
    "script": "Write script.json (see references/script-format.md). `cap` is what is shown, `say` is what is spoken "
              "(the same sentence), `show` is what moves. "
              "For DSA: five chapters, think pauses on every intuition question. The gate also runs the research tools "
              "(references/research-tools.md): arithmetic on screen, no term before its naming chapter, cited numbers.",
    "voice": "python3 {S}/voice.py --project . --emit <timing file your source reads>  then  "
             "python3 {S}/speechcheck.py --project .   (Kokoro by default; never ship silent, never fall back to a "
             "robotic voice without a recorded limit; every line is listened to before the picture is built)",
    "visuals": "Build the scenes in source/ from the template, render stills for every chapter, LOOK at them, fix, "
               "check text size and contrast with python3 {S}/legibility.py --project . (fix every red box), "
               "then: python3 {S}/vstate.py attest visuals \"<what you checked and fixed>\"  Before the full render the film also "
               "needs review-p1.md and review-p2.md (references/reviewer-checklist.md) and the owner's yes to a pilot "
               "(vstate.py pilot, then approve pilot; or waive, with the reason)",
    "render": "Render the full silent video to the `silent` path (segmented and resumable; see the skill's render step).",
    "mix": "python3 {S}/music.py --project .  then  python3 {S}/mix.py --project .",
    "qa": "python3 {S}/qa.py --project .  then open qa/contact-sheet.png and the qa/stills, and "
          "python3 {S}/vstate.py attest qa \"<what you saw>\"",
    "deliver": "python3 {S}/package.py --project .  (copies the MP4, captions, timeline, NOTES.md, the reviews and cost "
               "log, source and voice-swap script into the deliver folder), then python3 {S}/vstate.py advance",
}
SKILL_DIR = os.path.dirname(SCRIPTS)
# a skill can override hints with tool-specific commands in <skill>/tool.json: {"hints": {"render": "..."}}
try:
    with open(os.path.join(SKILL_DIR, "tool.json"), encoding="utf-8") as _f:
        _HINTS.update(json.load(_f).get("hints", {}))
except (OSError, ValueError):
    pass
HINTS = {k: v.replace("{S}", SCRIPTS).replace("{SKILL}", SKILL_DIR) for k, v in _HINTS.items()}


# ----------------------------------------------------------------------------- helpers
def now():
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


def sha(path, n=16):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:n]


def mtime(path):
    return os.path.getmtime(path) if os.path.exists(path) else 0


def iso_to_ts(s):
    try:
        return _dt.datetime.fromisoformat(s).timestamp()
    except Exception:
        return 0


def ffprobe(path):
    try:
        out = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries",
             "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,sample_rate",
             "-of", "json", path], stderr=subprocess.STDOUT)
        return json.loads(out)
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


def video_facts(path):
    p = ffprobe(path)
    if "error" in p:
        return None
    v = next((s for s in p.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in p.get("streams", []) if s.get("codec_type") == "audio"), None)
    fps = None
    if v and v.get("r_frame_rate") and "/" in v["r_frame_rate"]:
        n, d = v["r_frame_rate"].split("/")
        fps = round(float(n) / float(d), 3) if float(d) else None
    return {
        "duration": float(p.get("format", {}).get("duration", 0) or 0),
        "vcodec": v and v.get("codec_name"), "width": v and v.get("width"), "height": v and v.get("height"),
        "fps": fps, "pix_fmt": v and v.get("pix_fmt"),
        "acodec": a and a.get("codec_name"), "sample_rate": a and a.get("sample_rate"),
    }


QA_HARD_CHECKS = ("format", "duration", "loudness", "voice-sync", "black", "flicker", "moving-text",
                  "captions-on-screen")
QA_CONTRACT_3 = ("chapter-entry", "chapter-card", "mix-speech")


class Gate:
    """Collects pass/fail/warn results for one phase."""

    def __init__(self, phase):
        self.phase, self.items = phase, []

    def ok(self, cond, msg, fix=""):
        self.items.append(("PASS" if cond else "FAIL", msg, "" if cond else fix))
        return cond

    def warn(self, cond, msg, fix=""):
        if not cond:
            self.items.append(("WARN", msg, fix))
        return cond

    def rule(self, enforced, cond, msg, fix=""):
        """A check a contract version added: it blocks a film made under that version and warns on an older one."""
        if enforced or cond:
            return self.ok(cond, msg, fix)
        return self.warn(cond, f"{msg} [a warning here: this project predates the check]", fix)

    @property
    def passed(self):
        return all(s != "FAIL" for s, _, _ in self.items)

    def show(self):
        for s, m, f in self.items:
            mark = {"PASS": "  ok ", "FAIL": "  XX ", "WARN": "  !! "}[s]
            print(f"{mark}{m}" + (f"\n        fix: {f}" if f else ""))


# ----------------------------------------------------------------------------- state io
class Project:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.path = os.path.join(self.root, STATE)
        self.s = None

    def p(self, *parts):
        return os.path.join(self.root, *parts)

    def load(self):
        if not os.path.exists(self.path):
            sys.exit(f"no {STATE} in {self.root}. Start with: vstate.py init --tool <tool> --slug <slug>")
        with open(self.path) as f:
            self.s = json.load(f)
        return self.s

    def save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.s, f, indent=1, ensure_ascii=False)
        os.replace(tmp, self.path)

    def cfg(self, key):
        c = self.s["config"]
        defaults = {
            "silent": "build/silent.mp4", "final": f"out/{self.s['slug']}.mp4", "deliver": "deliver",
            "source": "source", "stills": "stills",
        }
        return c.get(key, defaults.get(key))

    def log(self, kind, text, **extra):
        self.s.setdefault("log", []).append(dict(at=now(), kind=kind, text=text, **extra))


def enforced(pr, since=CONTRACT):
    """Whether the project was started under contract version `since` or later."""
    v = pr.s.get("contract")
    return isinstance(v, int) and not isinstance(v, bool) and v >= since


# ----------------------------------------------------------------------------- gates
def md_sections(text, depth=3):
    """(heading, body) for each '#', '##' or '###' heading (down to `depth` #s; a deeper one is body text). A heading needs a space after its #s, and lines inside
    a ``` or ~~~ fence are body text, so `#include <vector>` or a `# comment` in a code block is not a heading.
    As in CommonMark, a fence is indented at most 3 spaces, and only a bare run of the opening character at least as
    long as the opening fence closes it."""
    out, fence, head, body = [], None, None, []
    for line in text.splitlines():
        m = re.match(r" {0,3}(`{3,}|~{3,})(.*)$", line)  # indented 4 or more, it is content, not a fence
        if m:
            run, rest = m.group(1), m.group(2)
            if fence is None:
                fence = run
            elif run[0] == fence[0] and len(run) >= len(fence) and not rest.strip():
                fence = None
        h = None if (fence or m) else re.match(r"#{1,%d}[ \t]+(.+)$" % depth, line)
        if h:
            if head is not None:
                out.append((head, "\n".join(body)))
            head, body = h.group(1), []
        elif head is not None:
            body.append(line)
    if head is not None:
        out.append((head, "\n".join(body)))
    return out


def gate_brief(pr):
    g = Gate("brief")
    path = pr.p("brief.md")
    if not g.ok(os.path.exists(path), "brief.md exists", "write brief.md in the project folder"):
        return g
    text = open(path, encoding="utf-8").read()
    secs = md_sections(text)
    heads = {h.strip().lower(): i for i, (h, _) in enumerate(secs)}
    sections = [body for _, body in secs]
    need = ["topic", "audience", "one idea", "picture first", "format", "persistent subject", "style", "facts", "output"]
    what = {"one idea": "the single sentence the film teaches", "picture first": "the everyday picture, analogy or "
            "concrete example shown before any technical term, and the terms it introduces after"}
    for n in need:
        hit = next((h for h in heads if h.startswith(n)), None)
        if g.ok(hit is not None, f"brief has a '{n.title()}' section",
                f"add a '## {n[0].upper() + n[1:]}' heading" + (f": {what[n]}" if n in what else "")):
            body = sections[heads[hit]].strip() if heads[hit] < len(sections) else ""
            if g.ok(len(body) >= 12, f"'{n.title()}' section is filled in", "write real content under it"
                    + (f" ({what[n]})" if n in what else "")) and n == "one idea":
                listed = re.search(r"^\s*(?:[-*+]|\d+[.)])\s", body, re.M)
                # a sentence ends at . ! ? before the next word, whatever its case or a code mark ("FIFO. stacks are
                # LIFO.", "`Stacks` push"), not after an abbreviation (vs., e.g., i.e., Dr., 9 a.m.)
                flat = re.sub(r"\b(?:vs|e\.g|i\.e|etc|cf|Dr|Mr|Ms|Mrs|St|approx|no|a\.m|p\.m|et al|fig|eq)\.", "_",
                              " ".join(body.split()), flags=re.I)
                # ("U.S.", "e.g." written any way; before a word that starts sentences it may end one too: "made in
                # the U.S. Then it ships"; "the U.S. Census Bureau" goes on)
                flat = re.sub(r"\b(?:[A-Za-z]\.){2,}(?=\s+(?:The|It|Its|This|That|These|Those|Then|We|You|They|He|She|"
                              r"There|Here|So|But|And|Now|In|On|At|If|When|Each|Every|Our|Your|Their|A|An)\b)", "_.", flat)
                # (and before a name that goes on with a verb: "designed in the U.S. Taiwan builds them"; not
                # "the U.S. Army is", whose next word is part of the name)
                # (after "the": a person's initials, "C.A.R. Hoare showed", are never a place)
                # (a name that goes on with "and" goes on only into another capital: "the U.S. Food and Drug
                # Administration"; "the U.S. Apple and Google design" ends at U.S.; a capital's "D.C." needs no "the")
                flat = re.sub(r"(?:(?<=\b[Tt]he\s)(?:[A-Za-z]\.){2,}|\bD\.C\.)(?=\s+(?!" + ORG_NEXT + r"\b)[A-Z][a-z]+\s+(?!(?:and|of|for|&)\s+[A-Z][a-z]*\s+[A-Z])[a-z])", "_.", flat)
                flat = re.sub(r"\b(?:[A-Za-z]\.){2,}", "_", flat)
                # (and the short forms of units and titles: "3.5 pct. in a year"; an ellipsis before a small letter
                # goes on: "Wait... the stack grows down")
                flat = re.sub(r"\b(?:pct|approx|avg|est|vol|ch|sec|hr|hrs|yr|yrs|mo|wk|dept|govt|inc|ltd|co|corp|jr|sr|"
                              r"min|max|ca|op|pp|al)\.(?=\s+[a-z])", "_", flat)
                flat = re.sub(r"(?:\.\.\.|…)(?=\s+[a-z])", "_", flat)
                said = [x for x in re.split(r"(?<=[.!?])\s+(?=[^\W_]|[\"“‘'(`*])", flat) if x.strip()]
                g.ok(not listed and len(said) <= 2, "'One idea' is one idea (one or two sentences, not a list)"
                     + (f" ({len(said)} sentences)" if not listed and len(said) > 2 else " (a list)" if listed else ""),
                     "a film teaches one thing: write it as the one sentence a viewer should be able to repeat after "
                     "watching; the rest belongs in Facts or in another film")
    tid = pr.cfg("theme") or "original"
    if tid != "original":
        try:
            theme_expect(pr)
            known = True
        except SystemExit:
            known = False
        g.ok(known, f"theme '{tid}' is in the registry",
             f"python3 {SCRIPTS}/theme.py list  then  python3 {SCRIPTS}/vstate.py set theme=<id>  (or theme=original)")
    if pr.s.get("format") == "dsa-5part":
        facts = ""
        hit = next((h for h in heads if h.startswith("facts")), None)
        if hit is not None and heads[hit] < len(sections):
            facts = sections[heads[hit]]
        g.ok(re.search(r"verif|compiled|ran |output", facts, re.I) is not None,
             "Facts section records verified outputs (code compiled and run)",
             "compile and run the solution on every example; paste the real outputs under Facts")
    return g


def load_script(pr):
    path = pr.p("script.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def estimate_seconds(sc):
    """Rough film length of a script before it is voiced (seconds)."""
    lines = sc.get("lines") or []
    chapters = (sc.get("meta") or {}).get("chapters", [])
    words = sum(len(str(ln.get("say", "")).split()) for ln in lines)
    # Kokoro speaks about 2.9 to 3.3 words/s at speed 1.0; each line adds lead + pad (0.6 s), each chapter 0.8 s.
    # Checked against three films (62 s, 210 s, 237 s) within about 6%, and the 71 s demo voiced with pauses at
    # 72.9 s (3% over; 65.6 s, 7% under, without the two terms below). qa.py checks the real length.
    # voice.py also leaves sentence_pause between the sentences of a line and holds a chapter's first line for
    # chapter_lead (instead of the usual 0.25 s lead) while the chapter card plays.
    meta = sc.get("meta") or {}
    speed = float(meta.get("speed", 1.0) or 1.0)
    sys.path.insert(0, SCRIPTS)
    import voice as _voice  # noqa: E402  (voice.py ships next to this file; stdlib-only at import)
    pause = float(meta.get("sentence_pause", 0.3))
    breaks = sum(max(0, len(_voice.sentences(str(ln.get("say", "")))) - 1) for ln in lines)
    base_lead = float(meta.get("lead", 0.25))
    held = sum(1 for prev, ln in zip(lines, lines[1:])
               if ln.get("chapter", 0) != prev.get("chapter", 0) and "lead" not in ln)
    est = (words / (3.0 * speed) + 0.6 * len(lines) + sum(float(ln.get("think", 0) or 0) for ln in lines)
           + 0.8 * max(0, len(chapters) - 1) + 0.4
           + pause * breaks + max(0.0, float(meta.get("chapter_lead", 1.0)) - base_lead) * held)
    return est


def excuse(ln, key, strict=True):
    """A line's written reason to skip one check ("cap_ok": "<why>"); true, 1, a blank string or one made of
    invisible characters or a lone letter is no reason (before contract 3, any text was: strict=False)."""
    v = ln.get(key)
    if not strict:
        return v.strip() if isinstance(v, str) else ""
    return v.strip() if isinstance(v, str) and len({c for c in v if c.isalnum()}) >= 2 else ""


def brief_text(pr):
    try:
        with open(pr.p("brief.md"), encoding="utf-8-sig", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def brief_section(text, name):
    """The section's text with its own sub-headings ("### Dates" under "## Facts")."""
    return next((body for d in (2, 3) for h, body in md_sections(text, d) if h.strip().lower().startswith(name)), "")


def research_checks(pr, g, sc):
    """The research tools (references/research-tools.md) on the script, so they run before every voice, still and render:
    `advance` and `status` run this gate again whenever a later phase is reached."""
    sys.path.insert(0, SCRIPTS)
    import factsheet  # noqa: E402  (these three ship next to this file; stdlib only)
    import intuition_lint  # noqa: E402
    import numcheck  # noqa: E402
    on, brief = enforced(pr), brief_text(pr)
    some = lambda xs, n=4: (f" ({'; '.join(xs[:n])}" + (f"; and {len(xs) - n} more" if len(xs) > n else "") + ")") if xs else ""  # noqa: E731

    num = numcheck.run(sc)
    g.rule(on, not num["wrong"], f"the arithmetic on screen is right ({num['checked']} equations checked)"
           + some([f"{w['line']}: {w['left']} is {w['computes']}, the caption writes {w['written']}" for w in num["wrong"]]),
           "correct the caption (and `say`). Only where it is wrong on purpose: \"math_ok\": \"<why>\" (numcheck.py)")

    if pr.s.get("pilot"):   # a cut of a script whose own gate reads its terms and numbers against the whole film
        return

    # a five-part coding film decodes the problem's own words first (C2), so quoted words of its picture are not taken
    # for terms to hold back; a Terms section or meta.name_chapter says which are
    meta = sc.get("meta") or {}
    terms = intuition_lint.terms_from_brief(brief)
    named = bool(intuition_lint.section(brief.lstrip("\ufeff"), "Terms")) or meta.get("name_chapter") is not None
    try:
        res = intuition_lint.lint(sc, terms)
    except ValueError as e:
        g.rule(on, False, f"the naming chapter can be found ({e})", "set meta.name_chapter to the chapter that names the terms")
    else:
        early = not res["fail"]
        (g.rule if named or pr.s.get("format") != "dsa-5part" else lambda _, *a: g.warn(*a))(
               on, early, f"no term is used before the chapter that names it ({len(terms)} terms, chapter {res['name_chapter']})"
               + some([f"{f['line']}: '{f['term']}'" for f in res["fail"]]),
               "show the idea working first and name it after (C36): reword the early lines, list the real terms under "
               "'## Terms' in brief.md, or set meta.name_chapter. Only for a line that must: \"term_ok\": \"<why>\" (intuition_lint.py)")
        g.warn(not res["warn"], "; ".join(res["warn"]), "see references/research-tools.md, intuition_lint")

    sheet, broken = {}, []
    if os.path.lexists(pr.p("factsheet.json")):
        try:
            with open(pr.p("factsheet.json"), encoding="utf-8-sig") as f:
                sheet = json.load(f)
            if not isinstance(sheet, dict):
                raise ValueError("not a JSON object")
        except (OSError, ValueError, RecursionError) as e:
            sheet, broken = {}, [f"factsheet.json cannot be read: {e}"]
    facts = brief_section(brief, "facts")
    known, loose = [], []
    caps = {factsheet.line_id(ln): ln.get("cap") for ln in sc.get("lines", []) if isinstance(ln, dict) and isinstance(ln.get("cap"), str)}
    for lid, missing in factsheet.uncited(sc, sheet):
        for n in missing:
            (known if factsheet.states(facts, n, caps.get(lid)) else loose).append(f"{lid}: {n}")
    broken = broken or factsheet.sheet_problems(sc, sheet, pr.root)
    fix = ("cite it in factsheet.json (factsheet.py fetch, then check); a number the film computed belongs in the brief's "
           "Facts; for the film's own example: \"fact_ok\": \"<why>\" (factsheet.py)")
    g.rule(on, not loose, "every real-world number on screen is cited or in the brief's Facts" + some(loose), fix)
    g.warn(not known, "numbers taken from the brief's Facts with no source" + some(known), fix)
    g.rule(on, not broken, "the fact sheet's sources and quotes hold" + some(broken), "factsheet.py check script.json names each problem")


def cost_log_sync(pr):
    """Keep the figures vstate.py knows in cost-log.json: length, gate retries, full renders. Every other field is the
    maker's (null until known, so nothing reads as a pass that nobody recorded). A file it cannot read is left alone."""
    if not enforced(pr):
        return
    path = pr.p(COST_LOG)
    d = {"film": pr.s["slug"], "contract": pr.s["contract"], "film_length_s": None, "full_renders": 0, "pilot_renders": None,
         "reviewer_passes": None, "gate_retries": {}, "redos_before_full_render": {}, "redos_after_owner": None,
         "findings": {"pass1": [], "pass2": []}, "session_cost_usd": None, "wall_clock_min": None}
    old = None
    if os.path.lexists(path):
        try:
            with open(path, encoding="utf-8-sig") as f:
                old = json.load(f)
        except (OSError, ValueError, RecursionError):
            return
        if not isinstance(old, dict) or os.path.islink(path):
            return
        d.update(old)
    d["contract"] = pr.s["contract"]
    if pr.s.get("pilot"):
        d["pilot"] = True   # filmcost.py does not count it as a film: its cost is part of the film's
    try:
        with open(pr.p("timing.json"), encoding="utf-8") as f:
            d["film_length_s"] = round(float(json.load(f)["total"]), 2)
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        pass
    tries = {}
    for x in pr.s.get("log", []):
        if x.get("kind") == "gate-failed":
            tries[x["text"]] = tries.get(x["text"], 0) + 1
    d["gate_retries"] = tries
    seen, n = len(pr.s.get("renders", [])), d.get("full_renders")
    d["full_renders"] = max(seen, n) if isinstance(n, (int, float)) and not isinstance(n, bool) else seen if n is None else n
    if d != old:
        text = json.dumps(d, indent=1, ensure_ascii=False)
        try:
            text.encode("utf-8")
        except UnicodeEncodeError:   # half of an emoji in a note: written as its escape
            text = json.dumps(d, indent=1)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        os.replace(tmp, path)


def cost_reading(pr, g):
    """filmcost.py's reading of the film so far, before the full render is paid for."""
    sys.path.insert(0, SCRIPTS)
    import filmcost  # noqa: E402  (ships next to this file; stdlib only)
    path = pr.p(COST_LOG)
    if not os.path.exists(path):
        g.rule(enforced(pr), False, f"{COST_LOG} is there", "vstate.py advance writes it again; fill in what only you know")
        return
    try:
        row = filmcost.film_row(path, filmcost.DEFAULT_PRICES)
    except (OSError, ValueError, OverflowError, RecursionError) as e:
        g.rule(enforced(pr), False, f"{COST_LOG} can be read ({e})", "fix the JSON, or delete it and run vstate.py advance")
        return
    cost, per = row["cost_usd"], row["per_min"]
    g.ok(True, f"{COST_LOG} reads: " + ("no cost recorded yet (filmcost.py --set-cost)" if cost is None
                                       else f"${cost:.2f} so far" + (f", ${per:.2f} per film-minute" if per is not None else "")))
    try:
        target = float(pr.cfg("cost_per_min") or 0.75)
    except (TypeError, ValueError):
        target = 0.75
    g.warn(per is None or per <= target, f"the film already costs ${per or 0:.2f} per film-minute, over the ${target:.2f} target",
           "stop and hand off if the budget is spent (film-runbook.md, step 0), or vstate.py set cost_per_min=<usd>")


# (direction words stay: "moves from A to B" is not "moves from B to A", "flows into" is not "flows from")
SHOW_FILLER = {"a", "an", "the", "this", "that", "these", "those", "its", "their", "through", "across", "along", "over",
               "of", "then", "and", "again"}


def teaching_lines(g, lines, lang=None, on=True, pilot=False):
    """The script gate's checks of what a viewer reads, hears and sees on each line (course films, Oct 2026):
    the caption is the written form of what is said, nothing asks the viewer to click, and each line names the visible
    event its animation performs, never the same one twice in a row or all film long."""
    import difflib
    sys.path.insert(0, SCRIPTS)
    from spoken import tokens, contradiction  # noqa: E402  (ships next to this file; stdlib only)
    words = lambda s: [w for w, _ in tokens(s, lang)]  # noqa: E731
    text = lambda ln, k: ln.get(k) if isinstance(ln.get(k), str) else ""  # noqa: E731
    off, flip = [], []
    for ln in lines:
        cap, say = text(ln, "cap"), text(ln, "say")
        if not cap.strip() or not say.strip() or excuse(ln, "cap_ok", on):
            continue
        r = difflib.SequenceMatcher(a=words(cap), b=words(say), autojunk=False).ratio()
        if r < CAP_AGREE:
            off.append(f"{ln.get('id')} ({r:.2f}): \"{cap[:48]}\" vs \"{say[:48]}\"")
        elif (c := contradiction(cap, say, lang)):
            flip.append(f"{ln.get('id')}: caption has {' '.join(c[0]) or 'nothing'} where the voice says "
                        f"{' '.join(c[1]) or 'nothing'}")
    g.ok(not off, "every caption is the written form of what the voice says" + (f" ({' | '.join(off[:4])})" if off else ""),
         f"make `cap` the written form of the same sentence (symbols welcome, no extra or missing ideas: a formula on "
         f"screen the voice does not say fails), or `say` the spoken form of the caption; at least {CAP_AGREE:g} of their "
         "words must agree. Only for a line where they rightly differ: \"cap_ok\": \"<why>\"")
    g.ok(not flip, "every caption keeps the voice's numbers, negations, signs and comparisons" + (f" ({' | '.join(flip[:4])})" if flip else ""),
         "a caption that drops a 'not', swaps greater for less or shows another number says the opposite of the voice: "
         "make both say the same thing. Only where they rightly differ: \"cap_ok\": \"<why>\"")
    clicks = []
    for ln in lines:
        if excuse(ln, "ui_ok", on):
            continue
        for k in ("say", "cap"):
            hit = viewer_clicks(text(ln, k), lang)
            if hit:
                clicks.append(f"{ln.get('id')}.{k}: \"{hit}\"")
    g.ok(not clicks, "nothing asks the viewer to click, drag, scroll or use a slider" + (f" ({', '.join(clicks[:5])})" if clicks else ""),
         "a film cannot be clicked: say what the film itself does instead (\"watch the curve as k grows\", not \"try it "
         "with the slider\"). Only for a walkthrough where the viewer does the steps in their own app: \"ui_ok\": \"<why>\"")
    norm = lambda s: " ".join(words(s)) if isinstance(s, str) else ""  # noqa: E731
    blank = [str(ln.get("id")) for ln in lines if not norm(ln.get("show"))]
    # the motion itself, without its articles and path words: "the cursor walks through cells" is "cursor walks cells"
    # (a capital letter is a name: the "A" in "from A to B" is not the article)
    # (a lone capital is a name, "node A", but not as the first word: "A cursor walks cells" is "a cursor ...")
    shows = [" ".join(words(" ".join(w for i, w in enumerate(re.findall(r"[^\W_]+", ln["show"]))
                                     if w.lower() not in SHOW_FILLER or (len(w) == 1 and w.isupper() and i > 0))))
             if isinstance(ln.get("show"), str) else "" for ln in lines]
    g.ok(not blank, "every line says what moves (`show`)" + (f" (missing: {', '.join(blank[:6])})" if blank else ""),
         "give each line \"show\": one short phrase naming the visible event its animation performs, matching what is "
         "said, e.g. \"a cursor walks cells 1 to 6 while a counter ticks to 6\" or \"pair boxes rise out of the array, "
         "each showing its sum\"")
    twice = [f"{a.get('id')}/{b.get('id')}" for a, b, s, t in zip(lines, lines[1:], shows, shows[1:]) if s and s == t]
    if pilot:
        twice = []   # its lines were not neighbours in the film, and the film's own script passed
    g.ok(not twice, "no two lines in a row show the same motion" + (f" ({', '.join(twice[:5])})" if twice else ""),
         "each line's `show` is what is new on screen in that line: the same motion repeated reads as a loop and stops "
         "telling the viewer what changed")
    if len(lines) >= 6 and not pilot:
        counts = {}
        for s in shows:
            if s:
                counts[s] = counts.get(s, 0) + 1
        over = [f"\"{s[:40]}\" x{n}" for s, n in counts.items() if n > len(lines) / 3]
        g.ok(not over, "no one motion fills more than a third of the film" + (f" ({', '.join(over[:3])})" if over else ""),
             "the same motion repeated all film reads as a loop and stops telling the viewer what changed: give each "
             "event its own movement (counting ticks, combining merges, splitting splits, comparing sits side by side)")
    back = []
    for i, ln in enumerate(lines):
        first = next((j for j in range(i) if shows[j] and shows[j] == shows[i] and lines[j].get("chapter") == ln.get("chapter")), None)
        if first is not None and first != i - 1:   # (a line's own neighbour is named above)
            back.append(f"{lines[first].get('id')}/{ln.get('id')}")
    g.rule(on, not back, "no motion comes back within a chapter" + (f" ({', '.join(back[:5])})" if back else ""),
           "give the later line the event that is new in it (C21)")
    long_ = [str(ln.get("id")) for ln in lines if isinstance(ln.get("show"), str) and len(ln["show"].split()) > 30]
    g.warn(not long_, f"`show` is one short phrase (over 30 words: {', '.join(long_[:5])})",
           "name the one visible event; the scene code holds the details")


# a spoken sentence is 6 to 19 words (C11, calibrated on the approved English films). A label that opens a line counts
# with the sentence it opens: one word ("Question."), or a kind of step and its number ("Question two.")
SENTENCE_WORDS = (6, 19)
LABEL = re.compile(r"\S+|(?:question|step|round|part|case|example|approach|rule|level|pass|option|way|trick|clue|idea)\s+"
                   r"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten)\W*", re.I)


def sentence_lengths(say):
    """(words, sentence) for each spoken sentence of a line, a label counted with the sentence it opens."""
    import voice
    out, label = [], ""
    parts = voice.sentences(str(say))
    for i, s in enumerate(parts):
        if not label and i < len(parts) - 1 and LABEL.fullmatch(s):
            label = s + " "
            continue
        out.append((len(re.findall(r"[^\s\u2014\u2013-]\S*", label + s)), label + s))
        label = ""
    return out


def line_form(g, lines, lang=None, on=True):
    """How each line is written: sentence length (C11) and caption punctuation (C19)."""
    sys.path.insert(0, SCRIPTS)
    text = lambda ln, k: ln.get(k) if isinstance(ln.get(k), str) else ""  # noqa: E731
    code = str(lang or "en").lower().split("-")[0]
    lo, hi = SENTENCE_WORDS
    if code == "en":   # words are counted for English only: other languages have no approved film to set the numbers from
        off = [f"{ln.get('id')}: {n} in \"{s[:44]}\"" for ln in lines if not excuse(ln, "len_ok")
               for n, s in sentence_lengths(text(ln, "say")) if not lo <= n <= hi]
        g.rule(on, not off, f"every spoken sentence is {lo} to {hi} words" + (f" ({'; '.join(off[:4])}" + (f"; and {len(off) - 4} more" if len(off) > 4 else "") + ")" if off else ""),
               "join a short sentence to its neighbour or finish the thought, and split a long one (take the rhythm from the "
               "kai-paper example). Only for a line that must: \"len_ok\": \"<why>\"")
    odd = []
    for ln in lines:
        cap = text(ln, "cap").strip()
        if not cap or excuse(ln, "punct_ok"):
            continue
        # a space before ? or ! is right in French and in code ("a > b ? a : b")
        if re.search(r"\s[,.](?=\s|$)" if code == "fr" or " : " in cap else r"\s[,.?!](?=\s|$)", cap):
            odd.append(f"{ln.get('id')}: a space before punctuation")
        elif code not in ("ja", "zh") and not re.search(r"[.?!:\u2026\u0964\u061f](?:[\"'\u201d\u201c\u2019\u00bb\u00ab)\]*]|\s\u00bb)*$", cap):
            odd.append(f"{ln.get('id')}: no full stop or question mark at the end")
    g.rule(on, not odd, "caption punctuation is clean" + (f" ({'; '.join(odd[:4])})" if odd else ""),
           "write captions as sentences (C19). Only where the mark would be wrong: \"punct_ok\": \"<why>\"")


# what `say` may hold: letters and marks of any script, spaces and the punctuation a voice reads as a pause. A digit
# or a symbol is written as the word the voice should say ("seven", "plus", "O of n"): text-to-speech engines read
# them each their own way ("0.5" as "zero. five", ">" dropped), and guessing what a writer meant by one never ended
SAY_PUNCT = set(" ,.'\u2019\u2018\"\u201c\u201d\u201e\u201a\u2039\u203a?!:;\u2014\u2013-()\u00bf\u00a1\u00ab\u00bb"
                "\u300c\u300d\u300e\u300f\u3001\u3002\u3008\u3009\u300a\u300b\uff08\uff09"
                "\uff0c\uff01\uff1f\uff1a\uff1b\u30fb\u0964\u0965\u060c\u061f\u2026")   # (\u2026: Kokoro pauses on it as on a comma)
# the dot inside a name ("Jean\u00b7Paul", "\u8ba9\u00b7\u96c5\u514b"), which the voice reads as a space; "a\u00b7b" is a product
NAME_DOT = re.compile(r"(?<=[^\W\d_]{2})\u00b7(?=[^\W\d_]{2})|(?<=[\u4e00-\u9fff])\u00b7(?=[\u4e00-\u9fff])")


def not_plain(say):
    """What in `say` is not a plain spoken word, as a short note for the gate ("" when it is all words): a digit, a
    symbol, a bracket right after a word ("f(x)": write "f of x"), or a hyphen that does not join words ("a - b",
    "--") or joins single letters only ("n-k", "a-b-c": write "n minus k", or an em dash). Letters and marks of any
    script count ("बार-बार", "c'est-à-dire", "a-t-il" and "well-known" are words), and so does any kind of space."""
    import unicodedata
    word = lambda c: unicodedata.category(c)[0] in "LM"  # noqa: E731
    say = NAME_DOT.sub(" ", say)
    odd = sorted({c for c in say if not (word(c) or c in SAY_PUNCT or unicodedata.category(c) == "Zs")})
    call = re.search(r"[^\W\d_]\(", say)   # a bracket right after a word is code: "parse()", "f(x)"
    if call:
        odd.append(repr(say[max(0, call.start() - 5):call.end() + 3].strip()))
    edge = "".join(SAY_PUNCT - {"-"})
    for tok in say.split():
        if "-" not in tok:
            continue
        parts = [p.replace("'", "").replace("\u2019", "") for p in tok.strip(edge).split("-")]
        if not all(p and all(word(c) for c in p) for p in parts) or all(sum(map(word, p)) == 1 for p in parts):
            odd.append(repr(tok))
            break
    return " ".join(repr(c) if len(c) == 1 else c for c in odd)


def gate_script(pr):
    g = Gate("script")
    path = pr.p("script.json")
    if not g.ok(os.path.exists(path), "script.json exists", "write script.json (references/script-format.md)"):
        return g
    try:
        sc = load_script(pr)
    except Exception as e:  # noqa: BLE001
        g.ok(False, f"script.json parses ({e})", "fix the JSON")
        return g
    # valid JSON of another shape (a list, a string, "meta": null) would stop the gate with a traceback below
    if not g.ok(isinstance(sc, dict), "script.json is an object with meta and lines" + ("" if isinstance(sc, dict) else f" (not {type(sc).__name__})"),
                '{"meta": {"title": ..., "chapters": [...]}, "lines": [...]} (references/script-format.md)'):
        return g
    meta, lines = sc.get("meta", {}), sc.get("lines", [])
    if not g.ok(isinstance(meta, dict) and isinstance(lines, list), "meta is an object and lines a list"
                + ("" if isinstance(meta, dict) and isinstance(lines, list) else f" (meta: {type(meta).__name__}, lines: {type(lines).__name__})"),
                '"meta": {...}, "lines": [{...}, ...]'):
        return g
    g.ok(bool(meta.get("title")), "meta.title is set")
    chapters = meta.get("chapters", [])
    g.ok(isinstance(chapters, list) and len(chapters) >= 1, "meta.chapters lists chapter names (index = chapter number)")
    # a name is shown on the chapter card and names its review stills: a number, a list or an object breaks those later
    odd = [c for c in chapters if not isinstance(c, str) or not c.strip()] if isinstance(chapters, list) else []
    g.ok(not odd, "every chapter name is text" + (f" (not: {', '.join(repr(c) for c in odd[:4])})" if odd else ""),
         'name each chapter with a short text, e.g. "The trap"')
    g.ok(len(lines) >= 3, f"script has lines ({len(lines)})")
    sys.path.insert(0, SCRIPTS)
    from spoken import voice_lang  # noqa: E402  (ships next to this file; stdlib only)
    # the film's language: meta.lang, else the voice's own ("es-ES-ElviraNeural" narrates Spanish), as voice.py takes it
    film_lang = meta.get("lang") or voice_lang(meta.get("voice"))
    ids, bad_ids, missing, hostile = set(), [], [], []
    for ln in lines:
        if not isinstance(ln, dict):
            bad_ids.append(str(ln)[:20])
            continue
        i = ln.get("id", "")
        # the same rule voice.py applies (ID_RE), so a script that passes here also voices
        if not isinstance(i, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}", i) or i.lower() in ids:
            bad_ids.append(str(i) or "<empty>")
        i = str(i)
        ids.add(i.lower())  # it names a clip file, and macOS and Windows disks ignore case
        for k in ("chapter", "cap", "say"):
            if k not in ln or ln[k] in ("", None):
                missing.append(f"{i}.{k}")
        # the caption is drawn and the line is spoken: a list, an object or blank text would reach the voice and
        # the page as is
        for k in ("cap", "say"):
            if ln.get(k) not in ("", None) and (not isinstance(ln[k], str) or not ln[k].strip()):
                missing.append(f"{i}.{k} must be text, not {ln[k]!r}")
        bad = not_plain(str(ln.get("say", "")))
        if bad:
            hostile.append(f"{i}: {bad}")
        ch = ln.get("chapter")
        if ch not in ("", None) and (not isinstance(ch, int) or isinstance(ch, bool)):
            missing.append(f"{i}.chapter must be a whole number, not {ch!r}")
        elif isinstance(ch, int) and chapters and not (0 <= ch < len(chapters)):
            missing.append(f"{i}.chapter out of range")
    g.ok(not bad_ids, "line ids are unique and simple" + (f" (bad: {bad_ids[:5]})" if bad_ids else ""))
    g.ok(not missing, "every line has chapter, cap and say" + (f" (missing: {missing[:6]})" if missing else ""))
    g.ok(not hostile, "`say` is plain spoken words" + (f" ({hostile[:6]})" if hostile else ""),
         "write `say` as the voice should say it: digits and symbols as words ('7' as 'seven', '0.5' as 'zero point "
         "five', '+' as 'plus', 'O(n)' as 'O of n', 'n-k' as 'n minus k', '1s' as 'ones' or 'one second'); `cap` keeps "
         "the written form")
    teaching_lines(g, [ln for ln in lines if isinstance(ln, dict)], film_lang, enforced(pr), bool(pr.s.get("pilot")))
    line_form(g, [ln for ln in lines if isinstance(ln, dict)], film_lang, enforced(pr))
    # effect cues are placed by music.py, after the render: a misspelt kind or a text offset would stop it there
    def secs(v):  # what music.py's float() takes, and a finite time
        try:
            return not isinstance(v, bool) and math.isfinite(float(v))
        except (TypeError, ValueError):
            return False
    cues = []
    for ln in lines:
        sfx = ln.get("sfx") if isinstance(ln, dict) else None
        if sfx is None:
            continue
        for cue in sfx if isinstance(sfx, list) else [sfx]:
            if not isinstance(sfx, list) or not isinstance(cue, dict):
                cues.append(f"{ln.get('id')}.sfx {cue!r} (give a list of cues)")
            elif cue.get("kind") not in SFX_KINDS:
                cues.append(f"{ln.get('id')}.sfx kind {cue.get('kind')!r}")
            elif "at" in cue and not secs(cue["at"]) and not (cue["at"] == "end" and "on" not in cue):
                cues.append(f"{ln.get('id')}.sfx at {cue['at']!r}")
            elif "on" in cue and not (isinstance(cue["on"], str) and cue["on"].strip()
                                      and cue["on"].lower() in str(ln.get("say") or "").lower()):
                cues.append(f"{ln.get('id')}.sfx on {cue['on']!r} (not in its say text)")
    g.ok(not cues, "sound-effect cues are ones music.py makes" + (f" (not: {', '.join(cues[:4])})" if cues else ""),
         f'"sfx": [{{"kind": "pop", "at": 0.5}}], kind one of {", ".join(SFX_KINDS)}; at is seconds after the voice starts '
         f'or "end" (the voice ends), or "on": a phrase from that line\'s say (lands when the voice reaches it)')
    mood = meta.get("music")
    known = mood in (None, "") or mood in MUSIC_MOODS
    g.ok(known, "meta.music is a mood music.py makes" + ("" if known else f" (not {mood!r})"),
         f"set meta.music to one of {', '.join(MUSIC_MOODS)}")
    # a chapter is one run of lines: one that comes back after another (0, 1, 0) plays its card twice and gives two
    # chapters the same name, so their review stills would overwrite each other
    runs = []
    for ln in lines:
        ch = ln.get("chapter") if isinstance(ln, dict) else None
        if isinstance(ch, int) and not isinstance(ch, bool) and (not runs or runs[-1] != ch):
            runs.append(ch)
    back = sorted({c for i, c in enumerate(runs) if c in runs[:i]})
    g.ok(not back, "each chapter is one run of lines" + (f" (chapter {', '.join(map(str, back))} comes back after another)" if back else ""),
         "keep a chapter's lines together, or give the later part its own chapter name in meta.chapters")
    # the length estimate and the DSA think check below read these as numbers: a text there would stop the gate with a
    # traceback instead of saying what to fix (the same rule voice.py applies: seconds, a number of 0 or more)
    lines = [ln for ln in lines if isinstance(ln, dict)]

    def num(v):
        try:
            return not isinstance(v, bool) and 0 <= float(v) < float("inf")
        except (TypeError, ValueError):
            return False
    sp = meta.get("speed")
    odd = [] if sp in (None, "") or num(sp) and float(sp) > 0 else [f"meta.speed {sp!r}"]
    odd += [f"meta.{k} {meta[k]!r}" for k in ("sentence_pause", "lead", "chapter_lead") if k in meta and not num(meta[k])]
    odd += [f"{ln.get('id')}.think {ln['think']!r}" for ln in lines if ln.get("think") not in (None, "") and not num(ln["think"])]
    if not g.ok(not odd, "speed, pauses and leads are numbers" + (f" (not: {', '.join(odd[:4])})" if odd else ""),
                'write them as numbers: "speed": 0.95 (above 0); think, lead, chapter_lead, sentence_pause in seconds (0 or more)'):
        return g
    est = estimate_seconds({**sc, "lines": lines})
    lo, hi = float(pr.s["config"].get("min_minutes", 1.0)), float(pr.s["config"].get("max_minutes", 9.0))
    g.warn(lo * 60 <= est <= hi * 60, f"estimated length {est / 60:.1f} min (about ±10%) is outside {lo}-{hi} min",
           "trim or expand the script, or `vstate.py set min_minutes=.. max_minutes=..` if the brief says so; "
           "the voice phase gives the real length")
    if pr.s.get("format") == "dsa-5part":
        by = {}
        for ln in lines:
            by.setdefault(ln.get("chapter"), []).append(ln)
        names = [str(c).lower() for c in chapters]
        want = {1: "problem", 2: "brute", 3: "intuition", 4: "approach", 5: "code"}
        for n, key in want.items():
            g.ok(n < len(names) and key in names[n] or (n < len(names) and key == "code" and
                 ("c++" in names[n] or "dry" in names[n])),
                 f"chapter {n} is the '{key}' chapter (meta.chapters[{n}] = {names[n] if n < len(names) else '-'})",
                 "dsa-5part order: 0 intro, 1 Problem, 2 Brute force, 3 Intuition, 4 Approaches, 5 Code + dry run")
            g.ok(len(by.get(n, [])) >= 1, f"chapter {n} has lines ({len(by.get(n, []))})")
        g.ok(len(by.get(1, [])) >= 4, "problem chapter decodes inputs, output and examples (>= 4 lines)",
             "one line per input, one for the output, one per example, before any approach")
        qs = [ln for ln in by.get(3, []) if float(ln.get("think", 0) or 0) >= 2.0]
        g.ok(len(qs) >= 2, f"intuition chapter has >= 2 questions with a think pause >= 2 s ({len(qs)})",
             "add think: 2.5 to each question line so the viewer can try first")
        cx = [ln for ln in by.get(2, []) + by.get(4, []) if "O(" in str(ln.get("cap", ""))]
        g.ok(len(cx) >= 3, f"brute force + approaches state time/space as O(...) in captions ({len(cx)})")
        g.ok(any(re.search(r"dry run|dry-run", str(ln.get("cap", "")) + str(ln.get("say", "")), re.I)
                 for ln in by.get(5, [])), "code chapter includes a dry run")
    research_checks(pr, g, {**sc, "lines": lines})
    # voice.py writes meta's frame into timing (1920x1080 at 30 when left out); render and QA check the project's
    c = pr.s.get("config", {})
    off = []
    for k, d in (("width", 1920), ("height", 1080), ("fps", 30)):
        v = meta.get(k, d)  # as voice.py reads it: a key that is present is used as written, even 0 or false
        # a JSON number, as written: voice.py copies it into the scene's timing, and "1920" in quotes reaches the
        # page (and the browser's viewport) as text; a frame side is a whole, even number (H.264 4:2:0 needs it)
        x = float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
        if x is None or not 0 < x < float("inf"):
            off.append(f"{k} {v!r} is not a number above 0 (no quotes)")
        elif k != "fps" and (not x.is_integer() or x % 2):
            off.append(f"{k} {v!r} is not a whole, even number of pixels")
        elif c.get(k) is not None and x != float(c[k]):
            off.append(f"{k} {v} vs {c[k]}")
    g.ok(not off, "meta width, height and fps match the project's frame" + (f" ({', '.join(off)})" if off else ""),
         "set meta.width, meta.height and meta.fps to the frame `vstate.py status` shows")
    # a script generated from script.template.json (motion-video data clips) must match the template and the data now
    fill = os.path.join(SCRIPTS, "motion_fill.py")
    if os.path.exists(pr.p("script.template.json")) and os.path.exists(fill):
        r = subprocess.run([sys.executable, fill, "--project", pr.root, "--check"], capture_output=True, text=True)
        g.ok(r.returncode == 0, "script.json matches script.template.json and the data it reads",
             f"edit script.template.json (not script.json), then: python3 {fill} --project .  and re-voice"
             + (f" ({(r.stdout + r.stderr).strip().splitlines()[-1]})" if (r.stdout + r.stderr).strip() else ""))
    return g


def key_engine(path):
    """The engine a clip's .wav.key records, or "" when the key is missing or unreadable."""
    try:
        return str(json.load(open(path)).get("engine", "")).lower()
    except (OSError, ValueError, AttributeError):
        return ""


def gate_voice(pr):
    g = Gate("voice")
    tpath = pr.p("timing.json")
    if not g.ok(os.path.exists(tpath), "timing.json exists", HINTS["voice"]):
        return g
    t = json.load(open(tpath))
    sc_hash = sha(pr.p("script.json")) if os.path.exists(pr.p("script.json")) else None
    g.ok(t.get("script_hash") == sc_hash, "timing.json was built from the current script.json",
         "the script changed after voicing: run voice.py again")
    # every clip's own record of the engine that voiced it, not just timing.json's summary: a robotic clip reused
    # from an earlier --allow-robotic run must not pass as the natural engine that voiced the rest
    found = [key_engine(pr.p("voice", "lines", f"{ln.get('id')}.wav.key")) for ln in t.get("lines", [])]
    used = {e for e in found if e}
    if not found or not all(found):  # a clip without a readable record of its own
        if t.get("engines"):  # timing.json lists every engine of the run: they count too
            used |= {str(e).lower() for e in t["engines"] if e}
        elif any(found):  # an older timing.json names one engine, not all of them: fail closed
            used.add("unrecorded")
        elif t.get("engine"):  # no clip kept a record (voiced before they did): the summary is all there is
            used.add(str(t["engine"]).lower())
    used = sorted(used) or [""]
    g.ok(len(used) == 1, "one engine voiced every line" + (f" (found {', '.join(used)})" if len(used) > 1 else ""),
         "delete voice/lines and run voice.py again, so one voice reads the whole film")
    engine = used[0] if len(used) == 1 else ", ".join(used)
    robotic = any(e in ROBOTIC_ENGINES for e in used)
    limit_ok = any(L.get("kind") == "voice" and len(L.get("tried", [])) >= 2 for L in pr.s.get("limits", []))
    if robotic:
        g.ok(limit_ok and pr.s["config"].get("allow_robotic") == "yes",
             f"voice engine '{engine}' is robotic",
             "try kokoro, edge-tts and piper first; only with all three failing record "
             "`vstate.py limit ... --tried ... --tried ...` and `vstate.py set allow_robotic=yes`")
    else:
        g.ok(all(e in NATURAL_ENGINES for e in used), f"voice engine is a natural neural voice ({engine or 'unknown'})")
    lines = t.get("lines", [])
    sc_ids = [ln["id"] for ln in load_script(pr).get("lines", [])] if sc_hash else []
    g.ok([ln["id"] for ln in lines] == sc_ids, f"timing covers every script line in order ({len(lines)})")
    miss = [ln["id"] for ln in lines if not os.path.exists(pr.p("voice", "lines", f"{ln['id']}.wav"))]
    g.ok(not miss, "a voice clip exists for every line" + (f" (missing {miss[:5]})" if miss else ""))
    short = [ln["id"] for ln in lines if float(ln.get("voiceDur", 0)) < 0.25]
    g.ok(not short, "no empty voice clips" + (f" ({short[:5]})" if short else ""))
    g.ok(os.path.exists(pr.p("voice", "narration.wav")), "voice/narration.wav exists")
    try:
        nj = json.load(open(pr.p("voice", "narration.json"), encoding="utf-8"))
        made, made_nar, made_t = nj["clips"], nj.get("narration"), nj.get("timing")
        if not isinstance(made, dict):  # a list or a string is a broken record: made again by voice.py
            made = made_nar = made_t = None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        made = made_nar = made_t = None
    old = [ln["id"] for ln in lines if made is None or not os.path.exists(pr.p("voice", "lines", f"{ln['id']}.wav"))
           or made.get(ln["id"]) != sha(pr.p("voice", "lines", f"{ln['id']}.wav"))]
    g.ok(not old, "voice/narration.wav was made from the current clips" + (f" (not: {', '.join(old[:5])})" if old else ""),
         "run voice.py again (with --only-timing it reuses the clips and only rebuilds the narration)")
    nar_now = os.path.exists(pr.p("voice", "narration.wav")) and sha(pr.p("voice", "narration.wav"))
    g.ok(made_nar is not None and made_nar == nar_now, "voice/narration.wav is the one voice.py made from them",
         "run voice.py again (with --only-timing it reuses the clips and only rebuilds the narration)")
    g.ok(made_t is not None and made_t == t.get("hash"), "voice/narration.wav was laid out by the current timing.json",
         "run voice.py again (with --only-timing it reuses the clips and only rebuilds the narration)")
    g.ok(float(t.get("total", 0)) > 5, f"total length {float(t.get('total', 0)):.1f} s")
    speech_heard(pr, g)
    return g


def speech_heard(pr, g):
    """The voice gate's ears: speechcheck.py transcribed every current clip and each says what its line says.
    Nobody in the pipeline can hear, so without this a misread number ("0.5" as "zero five") reached the viewer."""
    sys.path.insert(0, SCRIPTS)
    import speechcheck as _sc  # noqa: E402  (ships next to this file; heavy imports happen only when it runs)
    from spoken import spoken as _spoken  # noqa: E402
    hint = f"python3 {SCRIPTS}/speechcheck.py --project .   (fix each FAIL line's `say`, re-voice, check again)"
    # only the environment waives it (faster-whisper cannot be installed here, after two tries): a limit recorded
    # with --not-env is a choice not to listen, and the clips must still be heard
    if any(L.get("kind") == "speech" and L.get("env", True) is not False and len(L.get("tried") or []) >= 2
           for L in pr.s.get("limits", [])):
        g.warn(False, "the voice was not listened to (a speech limit is recorded); a misread number can reach the viewer")
        return
    path = pr.p("voice", "speech-check.json")
    try:
        rep = json.load(open(path, encoding="utf-8"))
        rows = {r["id"]: r for r in rep.get("lines", [])}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        g.ok(False, "every line was listened to (voice/speech-check.json)", hint)
        return
    stale, bad = [], []
    sc = load_script(pr)
    lang = _sc.film_lang(pr.root, sc)
    for ln in sc.get("lines", []):
        if not isinstance(ln, dict):
            continue
        clip, r = pr.p("voice", "lines", f"{ln.get('id')}.wav"), rows.get(ln.get("id"))
        if r is None or not os.path.exists(clip) or r.get("clip") != _sc.sha_file(clip) \
                or r.get("expected") != _spoken(ln.get("say", ""), lang):
            stale.append(str(ln.get("id")))
        elif not _sc.line_ok(r, ln, lang)[0]:  # judged here from the evidence, not the report's own verdict
            bad.append(f"{ln['id']}: {'; '.join(r.get('number_errors') or r.get('diff') or [])[:90]}")
    g.ok(not stale, "every current clip was listened to" + (f" (not yet: {', '.join(stale[:5])})" if stale else ""), hint)
    g.ok(not bad, "every line says what the script says" + (f" ({' | '.join(bad[:3])})" if bad else ""), hint)


def timing_hash(pr):
    tpath = pr.p("timing.json")
    return json.load(open(tpath)).get("hash") if os.path.exists(tpath) else None


def theme_expect(pr):
    """(theme id, 'theme-id: <id>  sha: <fingerprint>' line the emitted theme file must carry), or (None, None)
    when the film keeps its kit's own palette ('original', the default)."""
    tid = pr.cfg("theme") or "original"
    if tid == "original":
        return None, None
    sys.path.insert(0, SCRIPTS)
    import theme as _theme  # noqa: E402  (theme.py ships next to this file)
    t = _theme.resolve(tid)
    return tid, f"theme-id: {tid}  sha: {_theme.fingerprint(t)}"


def find_theme_file(pr, line):
    src = pr.p(pr.cfg("source"))
    for dp, dn, fn in os.walk(src):
        dn[:] = [d for d in dn if d not in ("node_modules", ".git", "media", "build", "dist", "out", "__pycache__", ".venv", "venv", ".cache")]
        for f in fn:
            if f.startswith("theme"):
                fp = os.path.join(dp, f)
                try:
                    if line in open(fp, encoding="utf-8", errors="ignore").read(200_000):
                        return fp
                except OSError:
                    pass
    return None


def find_timing_consumer(pr, h):
    src = pr.p(pr.cfg("source"))
    for dp, dn, fn in os.walk(src):
        dn[:] = [d for d in dn if d not in ("node_modules", ".git", "media", "build", "dist", "out", "__pycache__", ".venv", "venv", ".cache")]
        for f in fn:
            if f.startswith("timing"):
                fp = os.path.join(dp, f)
                try:
                    if h and h in open(fp, encoding="utf-8", errors="ignore").read(4_000_000):
                        return fp
                except OSError:
                    pass
    return None


SOURCE_SKIP_DIRS = ("node_modules", ".git", "media", "build", "dist", "out", "__pycache__", ".venv", "venv", ".cache",
                    "segments", ".parcel-cache", ".vite", "output", "renders", ".hyperframes", "snapshots")
SOURCE_SKIP_EXT = (".mp4", ".mov", ".webm", ".pyc")


SCENE_TEXT = (".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".html", ".htm", ".css", ".json", ".py", ".vue", ".svelte")
VIDEO_EXT = (".mp4", ".mov", ".webm")
# the contact sheets the kits write next to their stills (stills.py's sheet.png, an overview stills-sheet.jpg): only
# these names, since a chapter still is named after its chapter and "Balance sheet" makes ch2-balance-sheet.jpg
SHEET_NAMES = re.compile(r"(contact-|stills-)?sheet\.(png|jpe?g)", re.I)


def is_sheet(path):
    return SHEET_NAMES.fullmatch(os.path.basename(path)) is not None


def still_images(stills):
    """The review stills in a stills folder: its images, contact sheets left out (gate_visuals and legibility.py)."""
    names = sorted(os.listdir(stills)) if os.path.isdir(stills) else []
    return [os.path.join(stills, n) for n in names if n.lower().endswith((".png", ".jpg", ".jpeg")) and not is_sheet(n)]


def files_hash(paths):
    """Content hash of a set of files by name and bytes (a still set: legibility.py records it, gate_visuals checks it)."""
    h = hashlib.sha256()
    for p in sorted(paths, key=os.path.basename):
        h.update(os.path.basename(p).encode() + b"\0" + sha(p).encode() + b"\0")
    return h.hexdigest()[:16]


# a JavaScript string's escapes: \x20, \u0020, \u{20}, and \<char> for the character itself (\' \" \\ \/)
JS_ESCAPE = re.compile(r"\\(?:x([0-9A-Fa-f]{2})|u\{([0-9A-Fa-f]{1,6})\}|u([0-9A-Fa-f]{4})|([^xu0-9bfnrtv\r\n]))")


def js_char(m):
    h = m.group(1) or m.group(2) or m.group(3)
    try:
        return chr(int(h, 16)) if h else m.group(4)
    except (ValueError, OverflowError):  # a code point past U+10FFFF
        return m.group(0)


def js_unescape(text):
    """A JavaScript string's text with its escapes decoded as the browser reads them: a surrogate pair written as two
    escapes (\\uD83D\\uDE00) is one character, as in JavaScript."""
    t = JS_ESCAPE.sub(js_char, text)
    return t.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "surrogatepass")


def name_folds(path):
    """Whether the folder holding path finds the file by its name in other case too (Windows, and macOS by default),
    so a page that asks for clip.mp4 is served Clip.MP4."""
    d, n = os.path.split(path)
    other = n.swapcase()
    try:
        return other != n and os.path.samefile(path, os.path.join(d, other))
    except OSError:
        return False


def scene_videos(src, skip=SOURCE_SKIP_DIRS):
    """The videos under the scene source that its own code or markup names (a clip it plays). They are part of the
    scene: they count in its identity and ship with the package. Any other video there is a render or a preview."""
    vids, code = [], []
    for dp, dn, fn in os.walk(src):
        dn[:] = [d for d in dn if d not in skip]
        for n in fn:
            if n.lower().endswith(VIDEO_EXT):
                vids.append(os.path.normpath(os.path.join(dp, n)))
            elif n.lower().endswith(SCENE_TEXT):  # scene.HTML serves and renders like scene.html
                code.append(os.path.join(dp, n))
    named = set()
    want = {os.path.basename(v).encode() for v in vids}
    folds = {v for v in vids if name_folds(v)}   # matched whatever the case the page writes the name in
    keep = 10 * max(map(len, want), default=0)  # a name written in %20, &#x20; or \u{20} escapes is up to 10x as long
    for f in code if vids else []:  # read in pieces, so a big generated bundle is searched too without loading it whole
        tail = b""
        with open(f, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                buf = tail + chunk
                forms = [buf]
                # the browser reads "my&#32;clip.mp4" in markup and "my\x20clip.mp4" in a script as "my clip.mp4", and
                # the file server decodes a request for "my%20clip.mp4" to the same: match the name in each form a page
                # can write it (a name put together at run time, "my" + " clip.mp4", is out of reach of a text search)
                if b"&" in buf:
                    forms.append(html.unescape(buf.decode("utf-8", "replace")).encode("utf-8", "replace"))
                if b"\\" in buf:
                    forms.append(js_unescape(buf.decode("utf-8", "replace")).encode("utf-8", "replace"))
                forms += [urllib.parse.unquote_to_bytes(x) for x in forms if b"%" in x]
                named |= {v for v in vids if any(os.path.basename(v).encode() in x for x in forms)}
                if folds - named:
                    low = [x.decode("utf-8", "replace").casefold() for x in forms]
                    named |= {v for v in folds if any(os.path.basename(v).casefold() in x for x in low)}
                tail = buf[-keep:]
        if len(named) == len(vids):
            break
    return named


def source_files(pr):
    """Every file of the scene source that can change what the film looks like (no caches, no renders; a video only
    when the scene plays it)."""
    src = pr.p(pr.cfg("source"))
    clips = scene_videos(src)
    out = []
    for dp, dn, fn in os.walk(src):
        dn[:] = sorted(d for d in dn if d not in SOURCE_SKIP_DIRS)
        for f in sorted(fn):
            if not f.lower().endswith(SOURCE_SKIP_EXT) or os.path.normpath(os.path.join(dp, f)) in clips:
                out.append(os.path.join(dp, f))
    return out


def source_hash(pr):
    """Content hash of the scene source: the identity the stills, the render and QA are tied to. An edit to any
    scene file changes it, whatever the file's mtime says."""
    h = hashlib.sha256()
    src = pr.p(pr.cfg("source"))
    for fp in source_files(pr):
        h.update(os.path.relpath(fp, src).encode())
        h.update(b"\0")
        try:
            with open(fp, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
        except OSError:
            pass
        h.update(b"\0")
    return h.hexdigest()[:16]


def source_newest(pr):
    return max([mtime(f) for f in source_files(pr)], default=0)


def artifact_identity(pr, name, path):
    """Pin an artifact (the silent render, the final video) to the scene source it was made from. The first time
    a given file is seen its source hash is recorded; from then on the same file with a different source hash
    means the scene source was edited after it was made. Returns (ok, detail)."""
    cur = source_hash(pr)
    ids = pr.s.setdefault("artifacts", {})
    fsha = sha(path)
    rec = ids.get(name)
    if rec is None or rec.get("sha") != fsha:
        ids[name] = {"sha": fsha, "source_hash": cur, "at": now()}
        if name == "silent" and fsha not in pr.s.setdefault("renders", []):   # full renders made, for cost-log.json
            pr.s["renders"].append(fsha)
        pr.save()
        return True, "made from the current scene source (recorded)"
    if rec.get("source_hash") != cur:
        return False, f"the scene source changed after this file was made (source {rec.get('source_hash')} -> {cur})"
    return True, "made from the current scene source"


def approval(pr, step):
    """The owner's latest yes to a step (`approve`), or the latest reason it was waived, or None."""
    a = [x for x in pr.s.get("approvals", []) if x.get("step") == step]
    return a[-1] if a else None


# a reviewer's verdict (reviewer-checklist.md), on one line: "Verdict: pass" (more may follow after a comma or the like) or
# "Verdict: blocking: 2". Only a file with no such line is read for a line that is just "pass" or "blocking: 2"
VERDICTS = (re.compile(r"^(?:[^\n]{0,30}[^\w\n]|_*)verdict[^\w\n]+(?:pass(?=[\W_]*?$|[^\S\n]*[,.;:(*\u2013\u2014-])(?:[^\n]*?\bblocking[ \t]*[:=][^\w\n]*(\d+))?|blocking[^\w\n]*(\d+|none)(?![^\W_]))", re.I | re.M),
            re.compile(r"^[^\w\n]*(?:pass|blocking[^\w\n]*(\d+|none))[^\w\n]*$", re.I | re.M))


def verdict(text):
    """How many blocking findings a review names (0 for a pass), or None when it gives no verdict."""
    m = VERDICTS[0].search(text) or VERDICTS[1].search(text)
    return None if m is None else int(next((x for x in m.groups() if x and x.isdecimal()), 0))


def before_full_render(pr, g):
    """What the runbook wants before the render is paid for: both reviewer passes, and a pilot the owner heard."""
    if pr.s.get("pilot"):
        return
    on = enforced(pr)
    for step, what in (("review-p1", "the script"), ("review-p2", "the stills")):
        a = approval(pr, step)
        if a and a.get("waived"):
            g.warn(False, f"{step} was waived: {a['text']}")
            continue
        try:
            with open(pr.p(step + ".md"), encoding="utf-8-sig", errors="replace") as f:
                blocking = verdict(f.read())
        except OSError:
            blocking = None
        g.rule(on, blocking is not None, f"an independent reviewer read {what} ({step}.md with its verdict)",
               "references/reviewer-checklist.md: a fresh reviewer writes it, with 'pass' or 'blocking: <count>' at the top; "
               f"or vstate.py waive {step} \"<why>\"")
        g.warn(not blocking, f"{step}.md lists blocking findings",
               "fix each one, or answer it with evidence, before the full render")
    a = approval(pr, "pilot")
    if a and a.get("waived"):
        g.warn(False, f"the pilot was waived: {a['text']}")
    else:
        g.rule(on, a is not None, "the owner heard a pilot and said keep",
               "vstate.py pilot makes one from this film's lines; send it, then vstate.py approve pilot \"<what they said, and "
               "where>\". Where the owner has said the course needs none: vstate.py waive pilot \"<their words>\"")
        new = sorted(set(film_sounds(pr)) - set(a["heard"])) if a and "heard" in a else []
        g.rule(on, not new, "the owner heard every voice and sound the film uses" + (f" (new since the yes: {', '.join(new)})" if new else ""),
               "send a pilot or the clip with the new sound, then vstate.py approve pilot again")


def latest_attest(pr, phase):
    a = [x for x in pr.s.get("attest", []) if x["phase"] == phase]
    return a[-1] if a else None


def layout_reading(pr, g):
    """The hand-drawn kit's layout lint (layout_lint.js ships with that skill only): C22, C23, C25, C26."""
    if not os.path.isfile(os.path.join(SCRIPTS, "layout_lint.js")):
        return
    on, path, rep = enforced(pr), pr.p("layout.json"), None
    try:
        with open(path, encoding="utf-8") as f:
            rep = json.load(f)
        if not rep["frames"] > 0:
            raise ValueError("no frames")
        found = [f"{x['rule']}: \"{x['text']}\" {x['from']}-{x['to']} s" for x in rep["found"]]
    except (OSError, ValueError, KeyError, TypeError):
        rep, found = None, []
    fix = (f"node {SCRIPTS}/capture.mjs --page source/index.html --layout layout.json  then move or resize what it names "
           "(references/handdrawn-guide.md)")
    fresh = rep is not None and mtime(path) >= max(source_newest(pr), mtime(pr.p("timing.json")), mtime(pr.p("script.json")))   # (`punch`)
    if g.rule(on, fresh, "the layout lint ran on the current scenes (layout.json)", fix):
        g.rule(on, not found, "no text is cut off or crossed by a line, no half of the frame stays empty, and the punchline "
               "is the largest text" + (f" ({'; '.join(found[:4])}" + (f"; and {len(found) - 4} more" if len(found) > 4 else "") + ")" if found else ""), fix)
        try:
            named = any(isinstance(ln, dict) and ln.get("punch") for ln in load_script(pr).get("lines", []))
        except (OSError, ValueError, SystemExit):
            named = True
        g.warn(named or bool(pr.s.get("pilot")), "no line names the film's punchline",
               "add \"punch\": \"<its words on screen>\" to that line in script.json, so its size is checked (C26)")


def gate_visuals(pr):
    g = Gate("visuals")
    src = pr.p(pr.cfg("source"))
    if not g.ok(os.path.isdir(src), f"source folder exists ({pr.cfg('source')})", "copy the skill's assets/template there"):
        return g
    h = timing_hash(pr)
    cons = find_timing_consumer(pr, h)
    g.ok(cons is not None, "the scene code reads the current timing (timing file with this hash in source/)",
         "run voice.py with --emit pointing into source/ so scenes are timed to the real voice")
    try:
        tid, line = theme_expect(pr)
    except SystemExit:
        tid, line = pr.cfg("theme"), None
        g.ok(False, f"theme '{tid}' is in the registry", f"python3 {SCRIPTS}/theme.py list")
    if line:
        g.ok(find_theme_file(pr, line) is not None,
             f"the scene code reads the current '{tid}' theme (a theme* file in source/ carrying '{line}')",
             f"python3 {SCRIPTS}/theme.py emit {tid} --format <your kit's format> --out <the theme file your kit reads>  "
             "(see the skill's Themes section)")
    stills = pr.p(pr.cfg("stills"))
    imgs = [os.path.join(stills, f) for f in os.listdir(stills)] if os.path.isdir(stills) else []
    imgs = [f for f in imgs if f.lower().endswith((".png", ".jpg", ".jpeg"))]
    nch = len(load_script(pr).get("meta", {}).get("chapters", [])) if os.path.exists(pr.p("script.json")) else 1
    shots = still_images(stills)  # a contact sheet is not a still of its own
    g.ok(len(shots) >= max(3, nch), f"review stills rendered ({len(shots)} in {pr.cfg('stills')}/, need >= {max(3, nch)})",
         "render at least one still per chapter (plus the busiest moments) into the stills folder")
    newest = max([mtime(f) for f in imgs], default=0)
    # every still, not just the newest: one re-shot still would otherwise vouch for the rest (contact sheets aside)
    oldest = min([mtime(f) for f in shots], default=0)
    g.ok(oldest >= mtime(pr.p("timing.json")), "every still is newer than timing.json",
         "re-render all the stills after re-voicing (and remove stills no longer shot)")
    g.ok(oldest >= source_newest(pr), "every still is newer than every scene source file",
         "a scene file changed after the stills were shot: re-shoot all the stills (and remove stills no longer shot), "
         "run legibility.py and attest again")
    leg = None
    try:
        with open(os.path.join(stills, "legibility.json"), encoding="utf-8") as f:
            leg = json.load(f)
    except (OSError, ValueError):
        pass
    if leg is not None and "source_hash" in leg:
        # by content: a scene edit or a re-shot still after the check counts whatever its mtime (cp -p keeps the old one)
        fresh = leg.get("source_hash") == source_hash(pr) and leg.get("stills_hash") == files_hash(shots)
    else:  # a report from before legibility.py recorded what it checked
        fresh = leg is not None and leg.get("newest_still", 0) + 1 >= max([mtime(f) for f in shots], default=0) \
            and leg.get("images", 0) >= len(shots)
    state = ("not run" if leg is None else "made for other stills or an earlier scene source" if not fresh
             else f"{leg.get('fails')} texts failing")
    g.ok(fresh and leg.get("fails", 1) == 0, f"every text in the stills is at least 26 px with 4.5:1 contrast (legibility: {state})",
         f"python3 {SCRIPTS}/legibility.py --project .  then open {pr.cfg('stills')}/legibility/ and enlarge or brighten "
         "every red box (dimmed context must stay readable), re-shoot the stills and run it again")
    rules = (leg or {}).get("rules", {})
    strict = (rules.get("min_px", 0) >= 26 and rules.get("min_contrast", 0) >= 4.5
              and rules.get("min_contrast_large", rules.get("min_contrast", 0)) >= 4.5 and rules.get("tolerance", 1) == 0)
    g.ok(leg is None or strict, "legibility.py ran with the written rules (26 px, 4.5:1 for every text, no tolerance)",
         "run legibility.py with its default rules; lower thresholds do not count")
    layout_reading(pr, g)
    a = latest_attest(pr, "visuals")
    g.ok(a is not None and iso_to_ts(a["at"]) + 1 >= newest and len(a["text"]) >= 40,
         "you looked at the newest stills and wrote down what you checked (attest visuals)",
         "open every still, fix overlaps/clipped text/ligatures/empty frames, then "
         "vstate.py attest visuals \"<what you checked and fixed>\"")
    g.ok(a is None or a.get("source_hash") in (None, source_hash(pr)) and iso_to_ts(a.get("at", "")) >= source_newest(pr),
         "your review of the stills is for the current scene source",
         "a scene file changed after you attested: re-shoot the stills, run legibility.py and attest visuals again")
    before_full_render(pr, g)
    cost_reading(pr, g)
    return g


def gate_render(pr):
    g = Gate("render")
    path = pr.p(pr.cfg("silent"))
    if not g.ok(os.path.exists(path), f"silent render exists ({pr.cfg('silent')})", HINTS["render"]):
        return g
    vf = video_facts(path)
    if not g.ok(vf is not None, "ffprobe can read the render"):
        return g
    c = pr.s["config"]
    g.ok(vf["vcodec"] == "h264", f"video codec is h264 ({vf['vcodec']})")
    g.ok((vf["width"], vf["height"]) == (c["width"], c["height"]),
         f"resolution {vf['width']}x{vf['height']} matches {c['width']}x{c['height']}")
    g.ok(vf["fps"] and abs(vf["fps"] - c["fps"]) < 0.01, f"frame rate {vf['fps']} matches {c['fps']}")
    t = json.load(open(pr.p("timing.json")))
    tol = max(1.0, 0.01 * t["total"])
    g.ok(abs(vf["duration"] - t["total"]) <= tol,
         f"duration {vf['duration']:.2f} s matches the voice timing {t['total']:.2f} s (+/- {tol:.1f})",
         "the scenes are not following timing.json; fix the scene durations, do not stretch the audio")
    g.ok(mtime(path) >= mtime(pr.p("timing.json")), "render is newer than timing.json")
    g.ok(mtime(path) >= source_newest(pr), "render is newer than every scene source file",
         "a scene file changed after this render: render again")
    # a render's file is pinned the first time this gate sees it, which can be after an edit made while it ran
    # (renderers load the page once), so the source must also still be the one whose stills were reviewed
    a = latest_attest(pr, "visuals")
    reviewed = a.get("source_hash") if a else None
    g.ok(reviewed in (None, source_hash(pr)), "the scene source is the one whose stills you reviewed",
         "a scene file changed after attest visuals (perhaps while rendering): vstate.py reopen visuals, re-shoot "
         "the stills, attest, then render again")
    ok, why = artifact_identity(pr, "silent", path)
    g.ok(ok, f"render is {why}", "the scene source was edited after this render: render again (then mix and QA again)")
    man = pr.p("build", "segments", "manifest.json")
    if os.path.exists(man):
        m = json.load(open(man))
        todo = [s for s in m.get("segments", []) if not s.get("done")]
        g.ok(not todo, f"all render segments finished ({len(m.get('segments', [])) - len(todo)}/{len(m.get('segments', []))})",
             "re-run the render command; finished segments are skipped")
    return g


MIX_INPUTS = ("voice/narration.wav", "audio/music.wav", "audio/sfx.wav", "audio/bed.m4a")
MUSIC_MOODS = ("calm", "piano", "pulse", "none")  # music.py's beds (script-format.md: meta.music)
SFX_KINDS = ("whoosh", "pop", "chime", "tick", "click", "thud", "rise")  # music.py's effects (script-format.md: sfx)


def mix_inputs(root, final):
    """What mix.py recorded the final was mixed from ({file: content hash}, audio/mix.json), or None when there is
    no record for this final (mixed before the record existed, or by hand)."""
    try:
        rec = json.load(open(os.path.join(root, "audio", "mix.json")))
    except (OSError, ValueError):
        return None
    used = rec.get("inputs") if isinstance(rec, dict) else None
    if not isinstance(used, dict) or not os.path.isfile(final) or rec.get("final_sha") != sha(final):
        return None
    return used


def mix_changed(root, final):
    """The files that changed since `final` was mixed from them. mix.py records the content hash of each (the audio
    and the silent render) next to the final's (audio/mix.json); with that record for this final, a file counts as
    changed when its bytes differ, whatever its time. A final mixed before the record existed (or by hand) falls back
    to: an audio file newer than the final."""
    used = mix_inputs(root, final)
    if used is not None:
        now = lambda f: sha(os.path.join(root, f)) if os.path.isfile(os.path.join(root, f)) else None  # noqa: E731
        return [f for f in used if used[f] != now(f)]   # the audio, and the silent render the picture came from
    return [f for f in MIX_INPUTS if os.path.exists(os.path.join(root, f))
            and os.path.getmtime(os.path.join(root, f)) > os.path.getmtime(final)]


def mix_videos(used):
    """The videos a mix record names as the final's picture (every input but the audio files): one from mix.py
    today, none from a mix.py that recorded only the audio."""
    return [f for f in used if f not in MIX_INPUTS]


def gate_mix(pr):
    g = Gate("mix")
    path = pr.p(pr.cfg("final"))
    if not g.ok(os.path.exists(path), f"final video exists ({pr.cfg('final')})", HINTS["mix"]):
        return g
    vf = video_facts(path)
    g.ok(vf is not None and vf["acodec"] == "aac", "final has an AAC audio track (voice baked in)")
    g.ok(vf is not None and vf["pix_fmt"] == "yuv420p", f"pixel format yuv420p ({vf and vf['pix_fmt']})",
         "re-encode with -pix_fmt yuv420p (mix.py does this automatically)")
    g.ok(mtime(path) >= mtime(pr.p(pr.cfg("silent"))), "final is newer than the silent render")
    g.ok(os.path.exists(pr.p("audio", "bed.m4a")), "audio/bed.m4a (music + effects, no voice) exists for voice swaps")
    # mix.py writes the bed, then the final, from these: one changed since (a new music mood, a new voice, a replaced
    # bed) means the final still has the old sound, or the bed shipped for voice swaps no longer matches it
    newer = mix_changed(pr.root, path)
    g.ok(not newer, "final is newer than its audio (narration, music, effects, bed)" + (f"; changed since: {', '.join(newer)}" if newer else ""),
         "the audio changed after the mix: run mix.py again, then qa.py")
    return g


# "Allow: flash" on a line of its own in brief.md: the brief asks for what the check would fail. A plain line and not a
# search of the brief's prose, where "never cut to black" and "how flash memory wears out" say other things
ALLOW = {"flicker": ("flash", "flicker"), "black": ("black",), "captions-on-screen": ("no captions",)}


def allowed(pr):
    lines = re.findall(r"^[^\S\n]*(?:[-*][^\S\n]+)?[`*]*allow\**[^\S\n]*:\**([^\n]*)", brief_text(pr), re.I | re.M)
    return {" ".join(x.split()).strip(" .*`").lower() for ln in lines for x in re.split(r",|\band\b", re.sub(r"\([^)]*\)", "", ln))}


def ocr_letters(ch):
    """Latin and Chinese letters, all the caption reader's model knows."""
    return unicodedata.name(ch, "").startswith(("LATIN", "CJK", "FULLWIDTH LATIN"))


def waiver_applies(pr, name):
    """Whether a hard check may be waived for this film (C37): captions it does not draw or the OCR cannot read, and a
    flash or a black stretch its brief allows. Any other failure is fixed, or the check is."""
    if allowed(pr) & set(ALLOW.get(name, ())):
        return True
    if name != "captions-on-screen":
        return False
    try:
        sc = load_script(pr)
    except (OSError, ValueError):
        sc = {}
    letters = [ch for ln in sc.get("lines") or [] if isinstance(ln, dict) for ch in str(ln.get("cap") or "") if ch.isalpha()]
    if letters and sum(map(ocr_letters, letters)) < len(letters) / 2:
        return True
    sys.path.insert(0, SCRIPTS)
    try:
        import qa as _qa  # noqa: E402  (ships next to this file)
    except ImportError:   # numpy sits in the pipeline's own environment: nothing here can tell, so the reason stands
        return True
    return bool(_qa.captions_off(pr.root, pr.cfg("source")) or _qa.ocr_unread(pr.root))


def gate_qa(pr):
    g = Gate("qa")
    rp = pr.p("qa", "report.json")
    if not g.ok(os.path.exists(rp), "qa/report.json exists", HINTS["qa"]):
        return g
    r = json.load(open(rp))
    final = pr.p(pr.cfg("final"))
    g.ok(os.path.exists(final) and r.get("video_sha") == sha(final), "the QA report is for the current final video",
         "the video changed after QA: run qa.py again")
    names = {c["name"] for c in r.get("checks", [])}
    # review-images: the contact sheet and stills were written (qa.py checks it; a report from before that lacks it)
    # (a check added in contract 3 is owed by the films started under it)
    missing = [n for n in QA_HARD_CHECKS + ("review-images",) + (QA_CONTRACT_3 if enforced(pr) else ()) if n not in names]
    g.ok(not missing, "the QA report holds every hard check" + (f" (missing: {', '.join(missing)})" if missing else ""),
         "run qa.py in full (no --skip-flicker); a report without a check cannot pass the gate")
    for c in r.get("checks", []):
        if c["level"] == "fail":
            # a skipped check cannot be waived, and a waiver needs a reason (older qa.py wrote "waived" without one)
            skipped = c.get("skipped") or str(c.get("detail", "")).startswith("skipped")
            waived = None if skipped else str(c.get("waived") or "").strip()
            waived = waived if waived and waived != "waived" else None
            g.ok(c["ok"] or waived, f"qa: {c['name']}: {c['detail']}" + (" (waived: " + waived + ")" if waived else ""),
                 "a skipped check cannot be waived, and a waiver needs its reason" if c.get("waived") and not waived else "")
            if waived and not c["ok"]:
                g.rule(enforced(pr), waiver_applies(pr, c["name"]), f"the waiver on {c['name']} is for a check that cannot apply to this film",
                       "fix what it found, or fix the check (C37). Waivers are for captions the film does not draw or the "
                       "OCR cannot read, and for a flash or black stretch the brief asks for: write that in brief.md on a line "
                       "of its own, \"Allow: flash\", \"Allow: black\" or \"Allow: no captions\"")
        elif not c["ok"]:
            g.warn(False, f"qa: {c['name']}: {c['detail']}")
    a = latest_attest(pr, "qa")
    g.ok(a is not None and iso_to_ts(a["at"]) + 1 >= mtime(rp) and len(a["text"]) >= 60,
         "you viewed the contact sheet and stills and wrote down what you saw (attest qa)",
         "open qa/contact-sheet.png and qa/stills/*, then vstate.py attest qa \"<what you saw, what you fixed>\"")
    return g


def gate_deliver(pr):
    g = Gate("deliver")
    d = pr.p(pr.cfg("deliver"))
    if not g.ok(os.path.isdir(d), f"deliver folder exists ({pr.cfg('deliver')})", HINTS["deliver"]):
        return g
    slug = pr.s["slug"]
    need = [f"{slug}.mp4", "captions.srt", "timeline.json", "NOTES.md", "contact-sheet.png", "edge_voice_swap.py", "bed.m4a",
            "voice/narration.wav"]   # the narration source/'s preview and editor play
    for f in need:
        g.ok(os.path.exists(os.path.join(d, f)), f"deliver/{f}")
    g.ok(os.path.isdir(os.path.join(d, "source")), "deliver/source/ (re-renderable project)")
    nm = [p for p in ("node_modules", "media", ".venv") if os.path.isdir(os.path.join(d, "source", p))]
    g.ok(not nm, "deliver/source has no dependency or cache folders" + (f" ({nm})" if nm else ""))
    rp = pr.p("qa", "report.json")
    mp4 = os.path.join(d, f"{slug}.mp4")
    if os.path.exists(rp) and os.path.exists(mp4):
        g.ok(json.load(open(rp)).get("video_sha") == sha(mp4), "delivered MP4 is the exact file that passed QA")
    notes = os.path.join(d, "NOTES.md")
    if os.path.exists(notes):
        txt = open(notes, encoding="utf-8").read().lower()
        t = json.load(open(pr.p("timing.json")))
        g.ok(str(t.get("engine", "")).lower() in txt, "NOTES.md names the voice engine")
        g.ok("limit" in txt, "NOTES.md states the environment limits (or says there were none)")
        v = pr.s.get("contract", CONTRACT)
        g.rule(enforced(pr), re.search(rf"\bcontract\W+(?:version\W+|v)?{v}\b", txt) is not None, f"NOTES.md records the film contract version ({v})",
               f"add a line: Contract: {v}")
    record(pr, g, d)
    return g


def risky_lines(sc):
    """The lines a voice can misread: a digit, a symbol or code ("O(n)", "n-k") in the caption."""
    return [str(ln.get("id")) for ln in sc.get("lines", []) if isinstance(ln, dict)
            and re.search(r"[^\W_]*[\d_][^\W_]*|\w\(|\b[^\W\d_]-[^\W\d_]\b|[^\w\s.,'\u2019\"\u201c\u201d?!:;()\u2014\u2013\u2026-]", str(ln.get("cap") or ""))]


def record(pr, g, d):
    """The film's record beside it: how it was made, reviewed and paid for."""
    on = enforced(pr)
    g.rule(on, os.path.exists(os.path.join(d, "captions.vtt")), "deliver/captions.vtt", HINTS["deliver"])
    for step in ("review-p1", "review-p2"):
        a = approval(pr, step)
        if not (a and a.get("waived")):
            g.rule(on, os.path.exists(os.path.join(d, step + ".md")), f"deliver/{step}.md", f"put {step}.md in the project folder, then run package.py")
    log = {}
    try:
        with open(os.path.join(d, COST_LOG), encoding="utf-8-sig") as f:
            log = json.load(f)
    except (OSError, ValueError, RecursionError):
        pass
    log = log if isinstance(log, dict) else {}
    g.rule(on, bool(log), f"deliver/{COST_LOG} can be read", HINTS["deliver"])
    if log:
        g.rule(on, log.get("contract") == pr.s.get("contract"), f"{COST_LOG} names the contract the film was made under",
               "vstate.py advance writes it; then run package.py again")
        empty = [k for k in ("reviewer_passes", "redos_after_owner", "session_cost_usd") if log.get(k) is None]
        g.warn(not empty, f"{COST_LOG} is not filled in yet: {', '.join(empty)}", "fill in what you know (film-runbook.md, step 9)")
    if any(L.get("kind") == "speech" and L.get("env", True) is not False for L in pr.s.get("limits", [])):
        # no speech recognition could run, so nobody has checked how the numbers and code words are read (C15)
        a, nar = approval(pr, "speech"), pr.p("voice", "narration.wav")
        heard = bool(a) and os.path.isfile(nar) and a.get("narration") == sha(nar)
        ids = risky_lines(load_script(pr))
        g.rule(on, heard or not ids, "the owner listened to the lines no transcript could check" + ("" if heard or not ids else f" ({', '.join(ids[:12])}"
               + (f" and {len(ids) - 12} more" if len(ids) > 12 else "") + ")"),
               "send those clips (voice/lines/<id>.wav), then vstate.py approve speech \"<what they said, and where>\"")


GATES = dict(brief=gate_brief, script=gate_script, voice=gate_voice, visuals=gate_visuals,
             render=gate_render, mix=gate_mix, qa=gate_qa, deliver=gate_deliver)


# ----------------------------------------------------------------------------- commands
PILOT_DONE = ("the pilot passed QA. Send it to the owner with one question (keep or change?), then record the answer in the "
              "film's own project: vstate.py approve pilot \"<what they said, and where>\"")


def cmd_init(pr, a):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", a.slug):  # it names files: out/<slug>.mp4, deliver/<slug>.mp4
        sys.exit(f"--slug {a.slug!r}: use letters, digits, '.', '_' and '-' (no '/' or spaces), e.g. cheapest-flights")
    if os.path.exists(pr.path) and not a.force:
        sys.exit(f"{STATE} already exists; use `status` to resume (or --force to start over)")
    os.makedirs(pr.root, exist_ok=True)
    pr.s = {
        "version": 1, "tool": a.tool, "slug": a.slug, "format": a.format, "created": now(), "phase": "brief",
        "phases": {p: {"status": "todo"} for p in PHASES},
        "config": {"width": a.width, "height": a.height, "fps": a.fps},
        "attest": [], "limits": [], "notes": [], "log": [], "contract": CONTRACT,
    }
    if a.format == "dsa-5part":
        pr.s["config"].update(min_minutes=2.0, max_minutes=8.0)
    pr.save()
    cost_log_sync(pr)
    print(f"initialised {pr.path}\nphase: brief\nnext:  {HINTS['brief']}")


def revalidate(pr):
    """Re-run the gates of every phase already marked done. The first one that no longer passes (a script edited
    after voicing, a video changed after QA) sends the project back to that phase, so a stale phase can never be
    skipped by advancing. Returns that phase, or None."""
    cur = pr.s["phase"]
    upto = PHASES.index(cur) if cur in PHASES else len(PHASES)
    for p in PHASES[:upto]:
        if pr.s["phases"][p]["status"] != "done":
            continue
        g = GATES[p](pr)
        if g.passed:
            continue
        fails = [m for st, m, _ in g.items if st == "FAIL"]
        for q in PHASES[PHASES.index(p):]:
            if pr.s["phases"][q]["status"] == "done":
                pr.s["phases"][q]["status"] = "stale"
        pr.s["phase"] = p
        pr.log("stale", p, fails=fails)
        pr.save()
        print(f"STALE: '{p}' passed earlier but no longer does: {'; '.join(fails[:3])}\n"
              f"phase is back to {p}; later phases must pass again.")
        return p
    return None


def cmd_status(pr, a):
    s = pr.load()
    revalidate(pr)
    print(f"{s['slug']}  ({s['tool']}, {s['format']}, {s['config']['width']}x{s['config']['height']}@{s['config']['fps']})")
    for p in PHASES:
        st = s["phases"][p]["status"]
        mark = {"done": "[x]", "todo": "[ ]", "stale": "[~]"}.get(st, "[?]")
        cur = "  <- current" if p == s["phase"] else ""
        print(f"  {mark} {p}{cur}")
    if s["phase"] == "complete":
        print("\n" + (PILOT_DONE if s.get("pilot") else "all phases passed; the video is delivered."))
        return
    for L in s.get("limits", []):
        print(f"  limit: {L['what']}  (tried: {'; '.join(L['tried'])})")
    print(f"\nnext: {HINTS[s['phase']]}")


def run_gate(pr, phase):
    g = GATES[phase](pr)
    print(f"gate: {phase}")
    g.show()
    print("PASSED" if g.passed else "NOT PASSED")
    return g


def cmd_check(pr, a):
    pr.load()
    phase = a.phase or pr.s["phase"]
    if phase == "complete":
        print("complete")
        return 0
    return 0 if run_gate(pr, phase).passed else 1


def cmd_advance(pr, a):
    pr.load()
    cost_log_sync(pr)
    try:
        return advance(pr)
    finally:
        cost_log_sync(pr)


def advance(pr):
    if revalidate(pr):
        print(f"next: {HINTS[pr.s['phase']]}")
        return 1
    phase = pr.s["phase"]
    if phase == "complete":
        print("already complete")
        return 0
    g = run_gate(pr, phase)
    if not g.passed:
        pr.log("gate-failed", phase, fails=[m for s, m, _ in g.items if s == "FAIL"])
        pr.save()
        return 1
    pr.s["phases"][phase] = {"status": "done", "at": now(), "warnings": [m for s, m, _ in g.items if s == "WARN"]}
    nxt = PHASES[PHASES.index(phase) + 1] if phase != PHASES[-1] and not (pr.s.get("pilot") and phase == "qa") else "complete"
    pr.s["phase"] = nxt
    pr.log("advance", f"{phase} -> {nxt}")
    pr.save()
    print(f"\n{phase} done. phase is now: {nxt}")
    if nxt != "complete":
        print(f"next: {HINTS[nxt]}")
    elif pr.s.get("pilot"):
        print(PILOT_DONE)
    return 0


def cmd_reopen(pr, a):
    pr.load()
    if a.phase not in PHASES:
        sys.exit(f"unknown phase {a.phase}")
    i = PHASES.index(a.phase)
    for p in PHASES[i:]:
        if pr.s["phases"][p]["status"] == "done":
            pr.s["phases"][p]["status"] = "stale"
    pr.s["phase"] = a.phase
    pr.log("reopen", a.reason or "", phase=a.phase)
    pr.save()
    print(f"phase is now {a.phase}; later phases must pass again.")


def cmd_attest(pr, a):
    pr.load()
    if a.phase not in PHASES:
        sys.exit(f"unknown phase {a.phase}")
    if len(a.text.strip()) < 20:
        sys.exit("say what you looked at and what you found (at least a sentence)")
    entry = {"phase": a.phase, "at": now(), "text": a.text.strip()}
    if os.path.isdir(pr.p(pr.cfg("source"))):
        entry["source_hash"] = source_hash(pr)  # the review is for this scene source; an edit after it voids it
    if a.file:
        entry["files"] = a.file
    pr.s.setdefault("attest", []).append(entry)
    pr.save()
    print("recorded")


def film_sounds(pr):
    """The voices and sound effects the script asks for: what a pilot lets the owner hear (C16)."""
    try:
        sc = load_script(pr)
        lines = [ln for ln in sc["lines"] if isinstance(ln, dict)]
        voices = {str((sc.get("meta") or {}).get("voice") or "")} | {str(ln["voice"]) for ln in lines if ln.get("voice")}
        return sorted({f"voice {v}" for v in voices if v} | {f"sound {c['kind']}" for ln in lines for c in ln.get("sfx") or [] if isinstance(c, dict) and c.get("kind")})
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def cmd_approve(pr, a):
    pr.load()
    if len(a.text.strip()) < 12:
        sys.exit("write what the owner said and where they said it")
    entry = {"step": a.step, "at": now(), "text": a.text.strip(), "waived": a.cmd == "waive"}
    nar = pr.p("voice", "narration.wav")
    if a.step == "speech":
        if not os.path.isfile(nar):
            sys.exit("voice the film first: the approval is for the current narration")
        entry["narration"] = sha(nar)
    if a.step == "pilot" and a.cmd == "approve":
        entry["heard"] = film_sounds(pr)
    pr.s.setdefault("approvals", []).append(entry)
    pr.save()
    print("recorded; it will appear in the final report")


PILOT_MAX = 45   # seconds: the pilot's own max_minutes


def pilot_lines(sc, seconds):
    """The film's opening lines until they fill `seconds`, plus the first line of each sound the opening does not use
    (C16: the owner hears every new sound before the full render)."""
    lines, got = sc["lines"], []
    kinds = lambda ln: {c.get("kind") for c in ln.get("sfx") or [] if isinstance(c, dict)}  # noqa: E731
    long = lambda ls: estimate_seconds({**sc, "lines": ls, "meta": {**sc.get("meta", {}), "chapters": []}})  # noqa: E731
    for ln in lines:
        got.append(ln)
        if len(got) >= 3 and long(got) >= seconds:
            break
    heard = set().union(*map(kinds, got))
    for ln in lines[len(got):]:
        if kinds(ln) - heard and long(got + [ln]) <= PILOT_MAX:   # `pilot` names the sounds that do not fit
            heard |= kinds(ln)
            got.append(ln)
    return [ln["id"] for ln in got]


def cmd_pilot(pr, a):
    """A small project of its own, cut from the film's script: its timing and QA cover exactly the pilot."""
    pr.load()
    if pr.s.get("pilot"):
        sys.exit("this project is a pilot already")
    g = gate_script(pr)
    if not g.passed:
        g.show()
        sys.exit("the film's own script gate must pass before a pilot is cut from it")
    sc = load_script(pr)
    ids = [x.strip() for x in a.lines.split(",") if x.strip()] if a.lines else pilot_lines(sc, a.seconds)
    known = [ln["id"] for ln in sc["lines"]]
    if [i for i in ids if i not in known] or len(set(ids)) < 3:
        sys.exit(f"--lines names at least 3 lines of script.json: {', '.join(known)}")
    lines = [dict(ln) for ln in sc["lines"] if ln["id"] in ids]
    used = sorted({ln["chapter"] for ln in lines})
    for ln in lines:
        ln["chapter"] = used.index(ln["chapter"])
    meta = {k: v for k, v in sc["meta"].items() if k != "name_chapter"}
    meta.update(format="general", chapters=[sc["meta"]["chapters"][c] for c in used])
    root = os.path.abspath(os.path.join(pr.root, a.to))
    if os.path.lexists(root) and (not os.path.isdir(root) or os.listdir(root)):
        sys.exit(f"{root} is not empty; name another folder with --to")
    os.makedirs(root, exist_ok=True)
    new = Project(root)
    keep = {k: v for k, v in pr.s["config"].items() if k not in ("silent", "final", "deliver", "source", "stills")}
    new.s = {
        "version": 1, "tool": pr.s["tool"], "slug": pr.s["slug"] + "-pilot", "format": "general", "created": now(),
        "phase": "brief", "phases": {p: {"status": "todo"} for p in PHASES},
        "config": {**keep, "min_minutes": 0.25, "max_minutes": 0.75}, "attest": [], "limits": list(pr.s.get("limits", [])),
        "notes": [], "log": [], "pilot": True,
        **({"contract": pr.s["contract"]} if "contract" in pr.s else {}),   # an older film's pilot is held to its rules
    }
    with open(new.p("script.json"), "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "lines": lines}, f, indent=1, ensure_ascii=False)
    with open(new.p("brief.md"), "w", encoding="utf-8") as f:
        f.write(brief_text(pr))
    new.save()
    cost_log_sync(new)
    kinds = lambda ls: {c["kind"] for ln in ls for c in ln.get("sfx") or []}  # noqa: E731
    print(f"pilot project: {root}\nlines: {', '.join(ln['id'] for ln in lines)}  (about {estimate_seconds({'meta': meta, 'lines': lines}):.0f} s)")
    if kinds(sc["lines"]) - kinds(lines):
        print(f"not heard in it: {', '.join(sorted(kinds(sc['lines']) - kinds(lines)))} (add a line that uses each, with --lines)")
    print(f"next: copy the scenes these lines need into {new.p('source')}, then take it through QA: "
          f"python3 {SCRIPTS}/vstate.py --project {root} status")


def cmd_note(pr, a):
    pr.load()
    pr.s.setdefault("notes", []).append({"at": now(), "text": a.text})
    pr.save()
    print("noted")


def cmd_limit(pr, a):
    pr.load()
    if len(a.tried or []) < 2:
        sys.exit("a limit needs at least two --tried entries: name each alternative you tried and what happened. "
                 "Nothing is 'impossible' until the alternatives have been tried.")
    pr.s.setdefault("limits", []).append({"at": now(), "what": a.what, "tried": a.tried, "kind": a.kind,
                                          "env": not a.not_env})
    pr.save()
    print("limit recorded; it will appear in NOTES.md and the final report")


def cmd_set(pr, a):
    pr.load()
    for kv in a.kv:
        if "=" not in kv:
            sys.exit(f"expected key=value, got {kv}")
        k, v = kv.split("=", 1)
        if k in ("width", "height"):
            v = int(v)
        elif k == "fps":
            v = float(v) if "." in v else int(v)
        elif re.fullmatch(r"-?\d+(\.\d+)?", v):  # numbers stay numbers (min_minutes=0.5)
            v = float(v) if "." in v else int(v)
        pr.s["config"][k] = v
    pr.save()
    print(json.dumps(pr.s["config"], indent=1))


def cmd_notes_md(pr, a):
    s = pr.load()
    t = json.load(open(pr.p("timing.json"))) if os.path.exists(pr.p("timing.json")) else {}
    lim = s.get("limits", [])
    lines = [
        f"# {s['slug']}: how this video was made",
        "",
        f"- **Tool:** {s['tool']} (versions: fill in)",
        f"- **Voice:** {t.get('engine', '?')} `{t.get('voice', '?')}` at speed {t.get('speed', '?')}, baked into the MP4.",
        f"- **Length:** {float(t.get('total', 0)) / 60:.1f} min, {s['config']['width']}x{s['config']['height']} at {s['config']['fps']} fps.",
        f"- **Style:** theme `{s['config'].get('theme') or 'original'}` (palette, type, persistent subject: fill in)",
        f"- **Contract:** {s.get('contract', 'made before versions were recorded')}",
        "- **Re-render:** (exact commands, in order)",
        "- **Swap the voice:** `python edge_voice_swap.py en-IN-NeerjaNeural` on a laptop (needs `pip install edge-tts` and ffmpeg).",
        "- **Limits:** " + ("; ".join(f"{L['what']} (tried: {', '.join(L['tried'])})" for L in lim) if lim
                            else "none hit; nothing was cut."),
    ]
    print("\n".join(lines))


def cmd_report(pr, a):
    s = pr.load()
    revalidate(pr)
    final = pr.p(pr.cfg("deliver"), f"{s['slug']}.mp4")
    if not os.path.exists(final):
        final = pr.p(pr.cfg("final"))
    vf = video_facts(final) if os.path.exists(final) else None
    t = json.load(open(pr.p("timing.json"))) if os.path.exists(pr.p("timing.json")) else {}
    print(f"phase: {s['phase']}")
    if vf:
        print(f"video: {final}\n  {vf['duration'] / 60:.2f} min, {vf['width']}x{vf['height']} @ {vf['fps']} fps, "
              f"{vf['vcodec']}/{vf['acodec']}")
    print(f"voice: {t.get('engine')} {t.get('voice')}")
    for L in s.get("limits", []):
        print(f"limit: {L['what']} (tried: {'; '.join(L['tried'])})")
    for step in ("review-p1", "review-p2", "pilot", "speech"):
        x = approval(pr, step)
        if x:
            print(f"{step} {'waived' if x.get('waived') else 'approved by the owner'}: {x['text']}")
    for p in PHASES:
        w = s["phases"][p].get("warnings")
        if w:
            print(f"warnings at {p}: " + " | ".join(w))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default=".")
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init")
    i.add_argument("--tool", required=True)
    i.add_argument("--slug", required=True)
    i.add_argument("--format", default="dsa-5part", choices=["dsa-5part", "general"])
    i.add_argument("--width", type=int, default=1920)
    i.add_argument("--height", type=int, default=1080)
    i.add_argument("--fps", type=int, default=30)
    i.add_argument("--force", action="store_true")
    sub.add_parser("status")
    c = sub.add_parser("check")
    c.add_argument("phase", nargs="?")
    sub.add_parser("advance")
    r = sub.add_parser("reopen")
    r.add_argument("phase")
    r.add_argument("--reason", default="")
    at = sub.add_parser("attest")
    at.add_argument("phase")
    at.add_argument("text")
    at.add_argument("--file", action="append")
    pi = sub.add_parser("pilot")
    pi.add_argument("--lines", help="line ids, comma separated; without it, the opening plus a line for each other sound")
    pi.add_argument("--seconds", type=float, default=20)
    pi.add_argument("--to", default="pilot", help="folder for the pilot project (inside this one unless absolute)")
    ay = sub.add_parser("approve")
    ay.add_argument("step", choices=["pilot", "speech"])
    ay.add_argument("text")
    wv = sub.add_parser("waive")
    wv.add_argument("step", choices=["pilot", "review-p1", "review-p2"])
    wv.add_argument("text")
    n = sub.add_parser("note")
    n.add_argument("text")
    lm = sub.add_parser("limit")
    lm.add_argument("what")
    lm.add_argument("--tried", action="append")
    lm.add_argument("--kind", default="other", help="voice | speech | captions | render | font | network | other")
    lm.add_argument("--not-env", action="store_true", help="the limit is a choice, not the environment")
    st = sub.add_parser("set")
    st.add_argument("kv", nargs="+")
    sub.add_parser("notes-md")
    sub.add_parser("report")
    a = ap.parse_args()
    pr = Project(a.project)
    fn = {"init": cmd_init, "status": cmd_status, "check": cmd_check, "advance": cmd_advance, "reopen": cmd_reopen,
          "attest": cmd_attest, "approve": cmd_approve, "waive": cmd_approve, "pilot": cmd_pilot, "note": cmd_note, "limit": cmd_limit, "set": cmd_set, "notes-md": cmd_notes_md,
          "report": cmd_report}[a.cmd]
    sys.exit(fn(pr, a) or 0)


if __name__ == "__main__":
    main()
