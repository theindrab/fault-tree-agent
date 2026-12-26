"""The look of the web page: small pieces of HTML. Every number in them comes from the conversation.

Words from a tree or from an operator are data, so all of them go through escape().
"""

from html import escape

from .agent import State
from .chart import Answer, Chart, walk, way_to
from .facts import Fact, answers_from, needs_a_tick, open_ticks

LABELS = {"seen": "Seen by the operator", "heard": "Heard from someone", "guess": "A guess"}
STAGES = {"danger": ("Danger check", "Code"), "read": ("Words into facts", "AI"), "check": ("Were these words said?", "Code")}
HIGH, PITCH = 62, 76  # one box, and one lane, in pixels

STYLE = """<style>
:root { --gold: #d4af37; --pale: #f3e5ab; --soft: #a8a396; --card: #0e0e11; --edge: rgba(255,255,255,.11);
  --red: #ff6b5e; --amber: #f0b849; --green: #6fcf97; --blue: #7fb2f5; }
.stApp { background: radial-gradient(1100px 420px at 85% -140px, rgba(212,175,55,.13), transparent) #060607; }
.block-container { max-width: 1400px; padding-top: 2.2rem; }
.stDownloadButton button[kind=primary] p, .stButton button[kind=primary] p { color: #141006 !important; font-weight: 600; }
.ft { font-size: .95rem; line-height: 1.5; color: #ddd8cc; }
.ft * { box-sizing: border-box; }
.ft ol, .ft ul, .ft dl, .ft dd { margin: 0 !important; padding: 0 !important; list-style: none; }
.ft-hero { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(360px, 100%), 1fr)); gap: 1.4rem 3rem; align-items: center; position: relative; overflow: hidden; padding: 1.7rem 2rem; border: 1px solid var(--edge); border-radius: 20px;
  background: linear-gradient(rgba(212,175,55,.055) 1px, transparent 1px) 0 0 / 28px 28px, linear-gradient(90deg, rgba(212,175,55,.055) 1px, transparent 1px) 0 0 / 28px 28px, #0b0b0d; }
.ft-hero h1 { margin: 0; padding: 0; font: 400 2.45rem/1.1 'Cormorant Garamond', Georgia, serif; color: #fff; }
.ft-hero p { margin: .6rem 0 0; color: var(--soft); }
.ft-who li { display: flex; align-items: baseline; justify-content: space-between; gap: 1rem; margin: 0; padding: .36rem 0; border-top: 1px solid var(--edge); }
.ft-who li:first-child { border-top: 0; }
.ft-tag { flex: none; padding: 1px 9px; border: 1px solid var(--edge); border-radius: 99px; font-size: .78rem; color: var(--soft); white-space: nowrap; }
.ft-tag.on { border-color: var(--c, var(--gold)); color: var(--c, var(--gold)); }
.ft-nums { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 12px; }
.ft-num { padding: .8rem 1.1rem; border: 1px solid var(--edge); border-top: 3px solid var(--c); border-radius: 14px; background: var(--card); }
.ft-num b { display: block; font-size: 1.9rem; line-height: 1.2; font-weight: 600; color: var(--c); font-variant-numeric: tabular-nums; }
.ft-num b small { font-size: 1rem; font-weight: 400; color: var(--soft); }
.ft-num span { color: var(--soft); font-size: .88rem; }
.ft-title { display: flex; flex-wrap: wrap; align-items: baseline; gap: .3rem .8rem; margin: .3rem 0 .9rem; }
.ft-title b { font: 400 1.7rem/1.2 'Cormorant Garamond', Georgia, serif; color: #fff; overflow-wrap: anywhere; }
.ft-h { margin: .2rem 0 .6rem; color: var(--pale); font-weight: 600; }

.ft-scroll { overflow-x: auto; padding-bottom: 4px; }
.ft-tree { position: relative; min-width: 600px; }
.ft-line { position: absolute; border: 0 solid rgba(255,255,255,.34); }
.ft-line.go { border-top-width: 1.5px; }
.ft-line.down { border-left-width: 1.5px; border-bottom-width: 1.5px; border-bottom-left-radius: 8px; }
.ft-line.up { border-left-width: 1.5px; border-top-width: 1.5px; border-top-left-radius: 8px; }
.ft-line::after { content: ""; position: absolute; right: -1px; border: 4px solid transparent; border-right: 0; border-left: 6px solid rgba(255,255,255,.5); }
.ft-line.go::after { display: none; } .ft-line.down::after { bottom: -4.8px; } .ft-line.up::after { top: -4.8px; }
.ft-line.is-taken { border-color: var(--gold); z-index: 1; } .ft-line.is-taken::after { border-left-color: var(--gold); }
.ft-line.is-taken.go { border-top-width: 3px; margin-top: -1px; } .ft-line.is-taken.down { border-left-width: 3px; border-bottom-width: 3px; } .ft-line.is-taken.up { border-left-width: 3px; border-top-width: 3px; }
.ft-line.is-out { opacity: .3; }
.ft-box { position: absolute; display: grid; place-content: center; padding: 3px 7px; overflow: hidden; border: 1px solid rgba(255,255,255,.28); border-radius: 9px; background: #131317; color: #ece7da; font-size: 11px; line-height: 1.22; text-align: center; }
.ft-box.is-cause { border-radius: 22px; border-color: rgba(212,175,55,.6); background: rgba(212,175,55,.10); }
.ft-box.is-mechanic { border-color: var(--blue); border-style: dashed; }
.ft-box.is-taken { border: 2px solid var(--gold); background: #241d08; color: #fff; }
.ft-box.is-gap { border: 2px dashed var(--amber); }
.ft-box.is-now { border: 2px solid var(--pale); background: #3a2f0c; color: #fff; animation: ft-now 1.6s ease-in-out infinite alternate; }
.ft-box.is-out { opacity: .27; }
@keyframes ft-now { from { box-shadow: 0 0 0 0 rgba(243,229,171,.55); } to { box-shadow: 0 0 22px 4px rgba(243,229,171,.38); } }
.ft-way { position: absolute; padding-left: 4px; font-size: 9px; font-weight: 700; line-height: 1; color: var(--soft); }
.ft-way.is-taken { color: var(--gold); } .ft-way.is-out { opacity: .3; }
.ft-legend { display: flex; flex-wrap: wrap; gap: .3rem 1.2rem; margin: .8rem 0 0; font-size: .84rem; color: var(--soft); }
.ft-legend i { display: inline-block; width: 15px; height: 11px; margin-right: .4rem; border: 2px solid rgba(255,255,255,.4); border-radius: 3px; }

.ft-card { margin: 0 0 14px; padding: 1rem 1.1rem; border: 1px solid var(--edge); border-left: 4px solid var(--c); border-radius: 14px; background: var(--card); }
.ft-card h3 { margin: 0; padding: 0; font-size: 1.1rem; line-height: 1.3; font-weight: 600; color: #fff; overflow-wrap: anywhere; }
.ft-chips { display: flex; flex-wrap: wrap; gap: 6px; margin: .5rem 0 .8rem; }
.ft-card li { margin: 0 0 .35rem; overflow-wrap: anywhere; }
.ft-gauge { display: flex; justify-content: space-between; gap: 1rem; font-size: .9rem; color: var(--soft); }
.ft-gauge b { color: var(--c); }
.ft-track { height: 9px; margin: .35rem 0 1rem; overflow: hidden; border-radius: 5px; background: rgba(255,255,255,.09); }
.ft-track i { display: block; height: 100%; border-radius: 5px; background: var(--c); }
.ft-route li { display: grid; grid-template-columns: 74px minmax(0, 1fr); gap: .7rem; padding: .5rem 0; border-top: 1px solid var(--edge); }
.ft-route .ft-tag { justify-self: start; align-self: start; }
.ft-route em { display: block; color: var(--soft); font-style: normal; font-size: .88rem; }
.ft q { color: #fff; font-family: Georgia, serif; }
.ft-steps { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; }
.ft-steps li { margin: 0; padding: .8rem 1rem; border: 1px solid var(--edge); border-radius: 14px; background: var(--card); }
.ft-steps b { display: flex; justify-content: space-between; gap: .6rem; color: var(--pale); font-weight: 600; }
.ft-steps em { font-style: normal; font-weight: 400; color: var(--soft); font-variant-numeric: tabular-nums; white-space: nowrap; }
.ft-steps span { font-size: .87rem; color: var(--soft); }
.ft-safe { display: flex; flex-wrap: wrap; gap: .2rem 1.6rem; padding: .7rem 1.1rem; border: 1px solid rgba(240,184,73,.45); border-radius: 14px; background: rgba(240,184,73,.09); }
.ft-safe b { color: var(--amber); }
.ft-tick { padding: 1rem 1.1rem; border: 1px solid var(--gold); border-radius: 14px; background: #1b1608; }
.ft-tick dl { display: grid; grid-template-columns: max-content minmax(0, 1fr); gap: .3rem 1rem; } .ft-tick dt { color: var(--soft); } .ft-tick dd b { font-size: 1.35rem; line-height: 1; color: var(--gold); }
.ft-tick p { margin: .7rem 0 0; color: var(--soft); font-size: .88rem; }
.ft table { width: 100%; border-collapse: collapse; font-size: .9rem; }
.ft th, .ft td { padding: .5rem .7rem; border-bottom: 1px solid var(--edge); text-align: left; vertical-align: top; }
.ft th { color: var(--pale); font-weight: 600; }
.is-cause { --c: var(--gold); } .is-danger { --c: var(--red); } .is-unknown { --c: var(--amber); } .is-good { --c: var(--green); } .is-check { --c: var(--blue); } .is-read { --c: var(--pale); }
@media (prefers-reduced-motion: reduce) { .ft-box.is-now { animation: none; } }
</style>"""

HERO = """<div class="ft"><div class="ft-hero"><div><h1>Fault-Tree Diagnostic Agent</h1>
<p>Give it a fault tree. An operator says what is wrong in their own words, and the agent asks the right next question. The mechanic gets a handover: what is known, what was tried and what is still missing.</p>
<p>The trees here are made up. Do not use them on a real machine.</p></div>
<ul class="ft-who"><li>Find the boxes and arrows <span class="ft-tag">Code</span></li><li>Look for danger signs <span class="ft-tag">Code</span></li>
<li>Turn words into facts <span class="ft-tag on">AI</span></li><li>Check that the words were really said <span class="ft-tag">Code</span></li>
<li>Follow the arrows, pick the next question <span class="ft-tag">Code</span></li><li>Write the handover <span class="ft-tag">Code</span></li></ul></div></div>"""


def known(state: State) -> dict[str, Answer]:
    """The answers so far. What the AI understood counts only after the operator's tick."""
    facts, denied = state.get("facts", []), state.get("denied", [])
    return answers_from(facts, state.get("asked", []), [*denied, *open_ticks(facts, [*state.get("confirmed", []), *denied])])


def numbers(chart: Chart, state: State) -> str:
    found = walk(chart, known(state))
    boxes = [
        ("cause", len(found.causes), f"of {len(chart.causes)}", "Causes still possible"),
        ("good", len(state.get("facts", [])), "", "Facts with a quote"),
        ("danger", len(state.get("refused", [])), "", "Facts refused"),
        ("read", len(state.get("asked", [])), "", "Questions asked"),
        ("unknown", len(found.gaps), "", "Not known yet"),
    ]
    return f'<div class="ft ft-nums">{"".join(f"""<div class="ft-num is-{k}"><b>{n} <small>{of}</small></b><span>{label}</span></div>""" for k, n, of, label in boxes)}</div>'


def _places(chart: Chart) -> tuple[dict, list, int, int]:
    """Where each box goes: a column for each question, a lane for each end. A box with two ways in is drawn once, then as "Go to"."""
    spots, arrows, seen, lanes, deep = {}, [], set(), 0, 0

    def place(name: str, depth: int, key: str) -> float:
        nonlocal lanes, deep
        deep = max(deep, depth + 1)
        again = name in seen
        seen.add(name)
        if again or name in chart.causes:
            lane = float(lanes)
            lanes += 1
        else:
            step = chart.steps[name]
            ends = [(answer, to, place(to, depth + 1, f"{key}{answer}")) for answer, to in (("yes", step.if_yes), ("no", step.if_no))]
            arrows.extend((key, f"{key}{answer}", name, answer) for answer, _, _ in ends)
            lane = sum(e[2] for e in ends) / 2
        spots[key] = (name, depth, lane, again)
        return lane

    place(chart.start, 0, "")
    return spots, arrows, lanes, deep


def tree(chart: Chart, answers: dict[str, Answer], now: str | None = None) -> str:
    """The fault tree, coloured by what is known. now: the box the agent is asking about."""
    spots, arrows, lanes, deep = _places(chart)
    is_open, high = walk(chart, answers).open, lanes * PITCH
    gap = 4.2
    wide = (100 - gap * (deep - 1)) / deep
    left = lambda depth: depth * (wide + gap)
    middle = lambda lane: lane * PITCH + PITCH / 2
    live = {}  # the arrows that can still be followed
    lines, words = [], []
    for start, end, name, answer in arrows:
        _, depth, lane, _ = spots[start]
        live[end] = name in is_open and answers.get(name) in (None, "unknown", answer)
        state = "is-out" if not live[end] else "is-taken" if answers.get(name) == answer else ""
        x, y = left(depth) + wide, middle(lane) + (-HIGH / 4 if answer == "yes" else HIGH / 4)
        to = middle(spots[end][2])
        turn = x + gap * 0.6
        way, top = ("down", y) if to > y else ("up", to)
        lines.append(f'<i class="ft-line go {state}" style="left:{x:.2f}%;width:{turn - x:.2f}%;top:{y:.0f}px"></i>')
        size = f"left:{turn:.2f}%;width:{x + gap - turn:.2f}%;top:{top:.0f}px;height:{abs(to - y):.0f}px"
        lines.append(f'<i class="ft-line {way} {state}" style="{size}"></i>')
        words.append(f'<span class="ft-way {state}" style="left:{x:.2f}%;top:{y - 11:.0f}px">{answer.upper()}</span>')
    boxes = []
    for key, (name, depth, lane, again) in spots.items():
        step = chart.steps.get(name)
        text = f"Go to {name}" if again else f"{name}. {step.ask if step else chart.causes[name]}"
        kinds = [] if step else ["is-cause"]
        if step and step.by == "mechanic":
            kinds.append("is-mechanic")
            text = f"\U0001f527 {text}"  # a wrench
        if not (live[key] if again else name in is_open):  # a box is open when any way leads to it, also a "Go to"
            kinds.append("is-out")
        elif name == now:
            kinds.append("is-now")
        elif answers.get(name) in ("yes", "no"):
            kinds.append("is-taken")
        elif answers.get(name) == "unknown":
            kinds.append("is-gap")
        place = f"left:{left(depth):.2f}%;top:{middle(lane) - HIGH / 2:.0f}px;width:{wide:.2f}%;height:{HIGH}px"
        boxes.append(f'<div class="ft-box {" ".join(kinds)}" style="{place}" title="{escape(text, quote=True)}">{escape(text)}</div>')
    colours = [
        ("border-color:var(--pale);background:#3a2f0c", "Asking now"),
        ("border-color:var(--gold);background:#241d08", "Answered"),
        ("border:2px dashed var(--amber)", "Not known"),
        ("border:2px dashed var(--blue)", "\U0001f527 Only for a mechanic"),
        ("border-color:rgba(212,175,55,.6);border-radius:7px;background:rgba(212,175,55,.1)", "Possible cause"),
        ("opacity:.35", "Ruled out"),
    ]
    legend = "".join(f'<span><i style="{style}"></i>{label}</span>' for style, label in colours)
    return f'<div class="ft"><div class="ft-scroll"><div class="ft-tree" style="height:{high}px">{"".join(lines)}{"".join(words)}{"".join(boxes)}</div></div><div class="ft-legend">{legend}</div></div>'


def height(chart: Chart) -> int:
    return _places(chart)[2] * PITCH


def safety(chart: Chart) -> str:
    return f'<div class="ft ft-safe"><b>First, stay safe</b>{"".join(f"<span>{escape(s)}</span>" for s in chart.safe_now)}</div>'


def tick(chart: Chart, state: State, waiting: dict) -> str:
    """What the AI understood, beside the words it came from. The operator says if that is right."""
    pair = (waiting["step"], waiting["answer"])
    words = next(_quote(f) for f in state["facts"] if (f.step, f.answer) == pair and needs_a_tick(f))
    return (
        f'<div class="ft ft-tick"><dl><dt>You said</dt><dd>{words}</dd><dt>The question</dt><dd>{escape(chart.steps[pair[0]].ask)}</dd>'
        f"<dt>I understood</dt><dd><b>{escape(pair[1]).upper()}</b></dd></dl><p>Is that right? Nothing is used before you say so.</p></div>"
    )


def last_turn(chart: Chart, state: State) -> str:
    """What was done with the last message, with the real time of each part."""
    trace = [tuple(t) for t in state.get("trace", [])]
    if not trace:
        return ""
    start = max(i for i, t in enumerate(trace) if t[0] == "danger")
    items = [(*STAGES[name], seconds, note) for name, seconds, note in trace[start:]]
    if not state.get("call_person"):
        found = walk(chart, known(state))
        left = f"{len(found.causes)} of {len(chart.causes)} causes still possible."
        items.append(("Follow the arrows", "Code", None, left if found.ask_next else f"{left} Nothing left to ask."))
    cells = "".join(
        f"<li><b>{i}. {title}<em>{_time(seconds)}</em></b><span>{by}. {escape(note)}</span></li>"
        for i, (title, by, seconds, note) in enumerate(items, 1)
    )
    return f'<div class="ft"><div class="ft-h">What happened with the last message</div><ol class="ft-steps">{cells}</ol></div>'


def _time(seconds: float | None) -> str:
    return (
        ""
        if seconds is None
        else f"{seconds:.1f} s"
        if seconds >= 0.1
        else f"{seconds * 1000:.0f} ms"
        if seconds >= 0.001
        else "under 1 ms"
    )


def _card(kind: str, title: str, inside: str, chips: tuple[str, ...] = ()) -> str:
    row = "".join(f'<span class="ft-tag{" on" if i == 0 else ""}">{escape(c)}</span>' for i, c in enumerate(chips))
    return f'<div class="ft ft-card is-{kind}"><h3>{escape(title)}</h3><div class="ft-chips">{row}</div>{inside}</div>'


def _list(items: list[str]) -> str:
    return f"<ul>{''.join(f'<li>{i}</li>' for i in items)}</ul>"


def _quote(fact: Fact) -> str:
    return f"<q>{escape(fact.quote)}</q>"


def _proof(state: State, step: str, answer: str) -> str:
    fact = next((f for f in state.get("facts", []) if (f.step, f.answer, f.kind) == (step, answer, "seen")), None)
    return f"The operator: {_quote(fact)}" if fact else ""


def causes(chart: Chart, state: State) -> str:
    """One card for each cause that still fits, with the way through the tree that leads to it."""
    answers, cards = known(state), []
    for cause in walk(chart, answers).causes:
        way, rows, done = way_to(chart, cause, answers), [], 0
        for step, answer in way:
            box = chart.steps[step]
            if answers.get(step) == answer:
                done += 1
                tag, note = f'<span class="ft-tag on">{answer.upper()}</span>', _proof(state, step, answer)
            elif box.by == "mechanic":
                tag, note = (
                    '<span class="ft-tag on" style="--c:var(--blue)">Check</span>',
                    f"For the mechanic. {answer.capitalize()} would point to this cause.",
                )
            else:
                tag, note = (
                    '<span class="ft-tag on" style="--c:var(--amber)">Open</span>',
                    f"Not known. {answer.capitalize()} would point to this cause.",
                )
            rows.append(f"<li>{tag}<div>{escape(box.ask)}<em>{note}</em></div></li>")
        share = f'<div class="ft-gauge"><span><b>{done} of {len(way)}</b> checks on the way are known</span></div><div class="ft-track"><i style="width:{100 * done / len(way):.0f}%"></i></div>'
        cards.append(
            _card(
                "cause",
                chart.causes[cause],
                f'{share}<ol class="ft-route">{"".join(rows)}</ol>',
                ("Likely cause", "Not confirmed", f"Box {cause}"),
            )
        )
    return "".join(cards)


def ruled_out(chart: Chart, state: State) -> str:
    """Every cause that no longer fits, and the answer that ruled it out."""
    answers, rows = known(state), []
    still = walk(chart, answers).causes
    for cause, text in chart.causes.items():
        if cause in still:
            continue
        step, needed = next((s, a) for s, a in way_to(chart, cause, answers) if answers.get(s) in ("yes", "no") and answers[s] != a)
        said = "no" if needed == "yes" else "yes"
        rows.append(
            f"<tr><td>{escape(text)}</td><td>{escape(chart.steps[step].ask)} <b>{said.upper()}</b><br>{_proof(state, step, said)}</td></tr>"
        )
    if not rows:
        return ""
    return f'<div class="ft"><div class="ft-h">Ruled out ({len(rows)})</div><div class="ft-scroll"><table><thead><tr><th>Cause</th><th>Because</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div></div>'


def for_the_mechanic(chart: Chart, state: State) -> str:
    """The rest of the handover: the next check, the open questions, and what the operator said."""
    found, facts, out = walk(chart, known(state)), state.get("facts", []), []
    checks = [escape(chart.steps[s].ask) for s in found.mechanic] or ["Confirm the cause before replacing any part."]
    out.append(_card("check", "Next check", _list(checks), ("For the mechanic", "From the tree")))
    if found.gaps:
        out.append(
            _card(
                "unknown", "Not known yet", _list([escape(chart.steps[s].ask) for s in found.gaps]), ("Knowledge gap", "Rules nothing out")
            )
        )
    if tried := [_quote(f) for f in facts if f.tried]:
        out.append(_card("read", "Already tried", _list(tried), ("In the operator's words",)))
    told = [f"{_quote(f)} <span class='ft-tag'>{LABELS[f.kind]}</span>" for f in facts if not f.tried and f.step is None]
    if told:
        out.append(_card("good", "Also said", _list(told), ("In the operator's words",)))
    return "".join(out)


def call(state: State) -> str:
    inside = "<p>Stop, and keep away from the machine until they come. The agent asks nothing more, and gives no likely cause.</p>"
    return _card("danger", "Call a person now", inside, (state["call_person"],))


def logs(chart: Chart, state: State) -> tuple[str, str]:
    """The transcript, and the facts taken from it. Side by side, so every fact can be checked against the words."""
    said = "".join(
        f"<tr><td>{'Agent' if who == 'agent' else 'Operator'}</td><td>{escape(words)}</td></tr>" for who, words in state["transcript"]
    )
    ticks, crosses = ({tuple(t) for t in state.get(k, [])} for k in ("confirmed", "denied"))
    rows = []
    for facts, kept in ((state.get("facts", []), True), (state.get("refused", []), False)):
        for f in facts:
            pair = (f.step, f.answer)
            kind, result = (
                ("danger", "Refused: nobody said this") if not kept
                else ("danger", "Crossed out by the operator") if pair in crosses and needs_a_tick(f)
                else ("good", "Ticked by the operator") if pair in ticks and needs_a_tick(f)
                else ("unknown", "Waiting for a tick") if needs_a_tick(f)
                else ("good", "Kept")
            )  # fmt: skip
            means = f"Box {escape(f.step)}: {escape(str(f.answer)).upper()}" if f.step else "Already tried" if f.tried else "-"
            rows.append(
                f'<tr><td>{_quote(f)}</td><td>{LABELS[f.kind]}</td><td>{means}</td><td><span class="ft-tag on is-{kind}">{result}</span></td></tr>'
            )
    table = lambda title, note, head, body: (
        f'<div class="ft"><div class="ft-h">{title}</div><p>{note}</p><div class="ft-scroll"><table><thead><tr>{"".join(f"<th>{h}</th>" for h in head)}</tr></thead><tbody>{body}</tbody></table></div></div>'
    )
    return (
        table("The transcript", "What was said, word for word.", ("Who", "Words"), said),
        table("The extraction", "What the agent took from it.", ("Exact words", "Label", "Means", "Result"), "".join(rows)),
    )
