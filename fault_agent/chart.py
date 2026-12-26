"""A fault tree in memory: every box and every arrow. Code follows it, so no branch gets lost."""
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, model_validator

Answer = Literal["yes", "no", "unknown"]


class Step(BaseModel):
    ask: str
    if_yes: str
    if_no: str
    by: Literal["operator", "mechanic"] = "operator"


class Chart(BaseModel):
    title: str
    starts_when: list[str]
    safe_now: list[str]
    start: str
    steps: dict[str, Step]
    causes: dict[str, str]

    @model_validator(mode="after")
    def every_arrow_leads_somewhere(self):
        reached: set[str] = set()

        def visit(name: str, path: tuple[str, ...]) -> None:
            if name in path:
                raise ValueError(f"The tree goes in a circle at {name}.")
            reached.add(name)
            if name in self.steps:
                visit(self.steps[name].if_yes, (*path, name))
                visit(self.steps[name].if_no, (*path, name))
            elif name not in self.causes:
                raise ValueError(f"An arrow points to {name}, which does not exist.")

        visit(self.start, ())
        if lost := (self.steps.keys() | self.causes.keys()) - reached:
            raise ValueError(f"Nothing leads to: {', '.join(sorted(lost))}.")
        return self


@dataclass
class Walk:
    """Where the answers lead."""
    ask_next: str | None = None  # the next step for the operator
    causes: list[str] = field(default_factory=list)  # every cause that still fits
    gaps: list[str] = field(default_factory=list)  # asked, but the operator does not know
    mechanic: list[str] = field(default_factory=list)  # checks only a mechanic may do
    open: set[str] = field(default_factory=set)  # every box that can still be reached


def walk(chart: Chart, answers: dict[str, Answer]) -> Walk:
    """Follow the arrows. Where the answer is not known, follow both, so no cause is ruled out by a guess."""
    out = Walk()
    seen = out.open

    def visit(name: str) -> None:
        if name in seen:
            return
        seen.add(name)
        if name in chart.causes:
            out.causes.append(name)
            return
        step, answer = chart.steps[name], answers.get(name)
        if answer in ("yes", "no"):
            visit(step.if_yes if answer == "yes" else step.if_no)
            return
        if step.by == "mechanic":
            out.mechanic.append(name)
        elif answer == "unknown":
            out.gaps.append(name)
        elif out.ask_next is None:
            out.ask_next = name
        visit(step.if_yes)
        visit(step.if_no)

    visit(chart.start)
    return out


def way_to(chart: Chart, box: str, answers: dict[str, Answer]) -> list[tuple[str, Answer]]:
    """The questions on the way to a box, each with the answer that leads there. The way that fits the answers comes first."""
    ways: list[list[tuple[str, Answer]]] = []

    def visit(name: str, way: list[tuple[str, Answer]]) -> None:
        if name == box:
            ways.append(way)
        elif name in chart.steps:
            visit(chart.steps[name].if_yes, [*way, (name, "yes")])
            visit(chart.steps[name].if_no, [*way, (name, "no")])

    visit(chart.start, [])
    return min(ways, key=lambda way: sum(answers.get(step) in ("yes", "no") and answers[step] != answer for step, answer in way))


def pick_chart(charts: dict[str, Chart], words: str) -> str | None:
    """The one chart that fits. None, or more than one, means a person must decide."""
    words = words.lower()
    fits = [name for name, chart in charts.items() if any(w in words for w in chart.starts_when)]
    return fits[0] if len(fits) == 1 else None
