"""The conversation, as a LangGraph graph: safety, pick the tree, understand, confirm, then ask again or hand over.

The graph stops at every question and waits. LangGraph keeps the state, so the operator can answer later.
"""
import operator
import time
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from .chart import Chart, pick_chart, walk
from .facts import Fact, answers_from, check_facts, open_ticks
from .models import Model

# Checked by code before any AI. It may call a person too often ("no smoke"), and that is the safe mistake.
DANGER = ("fire", "smoke", "burning", "spraying", "hissing", "trapped", "hurt", "injured", "brakes", "gas smell")


class State(TypedDict, total=False):
    transcript: Annotated[list[tuple[str, str]], operator.add]  # who said it, and what they said
    facts: Annotated[list[Fact], operator.add]
    refused: Annotated[list[Fact], operator.add]
    asked: Annotated[list[str], operator.add]
    asking: str | None
    confirmed: Annotated[list[tuple[str, str]], operator.add]  # step and answer, with the operator's tick
    denied: Annotated[list[tuple[str, str]], operator.add]  # the operator's cross
    chart: str
    call_person: str  # the reason, when a person must take over
    trace: Annotated[list[tuple[str, float, str]], operator.add]  # what was done, how many seconds it took, and what came out


def _count(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def build(charts: dict[str, Chart], model: Model, check: bool = True):
    """check=False switches the fact check off. Only the evals use it, to measure what the check does."""

    def danger(words: str) -> State:
        found = next((d for d in DANGER if d in words.lower()), None)
        return {"call_person": f"Danger sign: {found}."} if found else {}

    def safety(state: State) -> State:
        started = time.perf_counter()
        found = danger(state["transcript"][-1][1])
        return {**found, "trace": [("danger", time.perf_counter() - started, found.get("call_person", "No danger sign."))]}

    def pick(state: State) -> State:
        name = pick_chart(charts, state["transcript"][-1][1])
        return {"chart": name} if name else {"call_person": "No single chart fits this trouble."}

    def understand(state: State) -> State:
        message, chart = state["transcript"][-1][1], charts[state["chart"]]
        started = time.perf_counter()
        try:
            facts = model.read(message, chart, state.get("asking"))
        except Exception as error:
            return {"call_person": f"The AI model did not work ({type(error).__name__})."}
        read = time.perf_counter()
        kept, refused = check_facts(facts, message, chart) if check else (facts, [])
        answers = sum(f.step is not None and f.answer in ("yes", "no") for f in facts)
        trace = [
            ("read", read - started, f"{_count(len(facts), 'fact')}, {_count(answers, 'answer')} for the tree."),
            ("check", time.perf_counter() - read, f"{len(kept)} kept, {len(refused)} refused."),
        ]
        return {"facts": kept, "refused": refused, "trace": trace}

    def ask(state: State) -> State:
        step = next_step(state)
        question = charts[state["chart"]].steps[step].ask
        reply = interrupt({"kind": "ask", "step": step, "text": question})  # waits here for the operator
        return {"transcript": [("agent", question), ("operator", reply)], "asked": [step], "asking": step}

    def ticks(state: State) -> list[tuple[str, str]]:
        return open_ticks(state.get("facts", []), [*state.get("confirmed", []), *state.get("denied", [])])

    def confirm(state: State) -> State:
        step, answer = ticks(state)[0]
        text = f"I understood: {charts[state['chart']].steps[step].ask} {answer.upper()}. Is that right?"
        reply = interrupt({"kind": "confirm", "step": step, "answer": answer, "text": text})
        right = reply.strip().lower() in ("yes", "y", "ok", "right", "\u2714", "\u2713")
        return {"transcript": [("agent", text), ("operator", reply)], "confirmed" if right else "denied": [(step, answer)], **danger(reply)}

    def next_step(state: State) -> str | None:
        answers = answers_from(state.get("facts", []), state.get("asked", []), state.get("denied", []))
        return walk(charts[state["chart"]], answers).ask_next

    def after_safety(state: State) -> str:
        return END if state.get("call_person") else "understand" if state.get("chart") else "pick"

    def after_facts(state: State) -> str:
        if state.get("call_person"):
            return END
        return "confirm" if ticks(state) else "ask" if next_step(state) else END

    graph = StateGraph(State)
    for node in (safety, pick, understand, confirm, ask):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "safety")
    graph.add_conditional_edges("safety", after_safety, ["pick", "understand", END])
    graph.add_conditional_edges("pick", lambda s: END if s.get("call_person") else "understand", ["understand", END])
    for node in ("understand", "confirm"):
        graph.add_conditional_edges(node, after_facts, ["confirm", "ask", END])
    graph.add_edge("ask", "safety")
    serde = JsonPlusSerializer(allowed_msgpack_modules=[("fault_agent.facts", "Fact")])
    return graph.compile(checkpointer=InMemorySaver(serde=serde))
