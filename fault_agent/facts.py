"""A fact, and the checks it must pass before it may be used."""
from typing import Literal

from pydantic import BaseModel, Field

from .chart import Answer, Chart


class Fact(BaseModel):
    quote: str = Field(description="The operator's exact words, copied and not reworded.")
    kind: Literal["seen", "heard", "guess"] = Field(description="seen: they saw it. heard: someone told them. guess: they are not sure.")
    tried: bool = Field(False, description="True when it says what somebody already did to fix it.")
    step: str | None = Field(None, description="The chart step this answers, if any.")
    answer: Answer | None = Field(None, description="The answer to that step.")


def plain(text: str) -> str:
    return " ".join(text.lower().replace("\u2019", "'").split())


def check_facts(facts: list[Fact], message: str, chart: Chart) -> tuple[list[Fact], list[Fact]]:
    """Split into facts we keep and facts we refuse. A fact must quote words that are really in the message."""
    kept, refused = [], []
    for fact in facts:
        real = plain(fact.quote) and plain(fact.quote) in plain(message)
        known_step = fact.step is None or (fact.step in chart.steps and chart.steps[fact.step].by == "operator")
        (kept if real and known_step else refused).append(fact)
    return kept, refused


def needs_a_tick(fact: Fact) -> bool:
    """The AI turned these words into yes or no, so the operator must confirm it. A plain "yes" or "no" needs no AI."""
    return bool(fact.step) and fact.kind == "seen" and fact.answer in ("yes", "no") and plain(fact.quote).strip(" .!") not in ("yes", "no")


def open_ticks(facts: list[Fact], done: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Answers the AI understood that nobody confirmed or denied yet."""
    closed = {tuple(d) for d in done}
    return [t for t in dict.fromkeys((f.step, f.answer) for f in facts if needs_a_tick(f)) if t not in closed]


def answers_from(facts: list[Fact], asked: list[str], denied: list[tuple[str, str]] = ()) -> dict[str, Answer]:
    """Only what the operator saw may choose an arrow. Asked with no clear answer, or two opposite answers, is unknown.

    denied: answers the AI understood, and the operator said are wrong."""
    seen: dict[str, set] = {}
    denied = {tuple(d) for d in denied}
    for f in facts:
        if (f.step, f.answer) in denied:
            continue
        if f.step and f.kind == "seen" and f.answer in ("yes", "no"):
            seen.setdefault(f.step, set()).add(f.answer)
    answers = {step: found.pop() if len(found) == 1 else "unknown" for step, found in seen.items()}
    return {step: "unknown" for step in [*asked, *(step for step, _ in denied)]} | answers
