"""The handover for the mechanic. Written by code from the checked facts, so it cannot add anything."""
from .agent import State
from .chart import Chart, walk
from .facts import Fact, answers_from


def handover(state: State, charts: dict[str, Chart]) -> str:
    facts = state.get("facts", [])
    chart = charts.get(state.get("chart", ""))
    lines = []
    if why := state.get("call_person"):
        lines += ["CALL A PERSON NOW", f"  {why} Stop, and keep away from the machine until they come.", ""]
    if chart:
        lines += [f"HANDOVER: {chart.title}", ""]
    lines += _part("What happened", [_fact(f, chart) for f in _once(facts) if not f.tried and f.answer != "unknown"])
    lines += _part("Already tried", [_fact(f, chart) for f in _once(facts) if f.tried])
    if chart and not why:
        found = walk(chart, answers_from(facts, state.get("asked", []), state.get("denied", [])))
        lines += _part("Likely causes (not confirmed)", [chart.causes[c] for c in found.causes])
        lines += _part("Not known yet", [chart.steps[s].ask for s in found.gaps])
        lines += _part("Next check, for the mechanic", [chart.steps[s].ask for s in found.mechanic] or ["Confirm the cause above before replacing any part."])
    lines += _part("What was said", [f"{who}: {words}" for who, words in state["transcript"]])
    return "\n".join(lines).rstrip()


def _fact(fact: Fact, chart: Chart | None) -> str:
    # A bare "no" means nothing to the mechanic, so a short answer brings its question along.
    question = f"{chart.steps[fact.step].ask} " if chart and fact.step and len(fact.quote.split()) < 3 else ""
    return f'[{fact.kind}] {question}"{fact.quote}"'


def _once(facts: list[Fact]) -> list[Fact]:
    return list({(f.quote, f.step if len(f.quote.split()) < 3 else None): f for f in facts}.values())


def _part(title: str, items: list[str]) -> list[str]:
    return [title, *(f"  - {i}" for i in items), ""] if items else []
