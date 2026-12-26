"""Plays the operator in cases with a hidden fault, and scores what reaches the mechanic."""
import argparse
from pathlib import Path

import yaml
from langgraph.types import Command

from fault_agent.agent import build
from fault_agent.chart import walk
from fault_agent.facts import answers_from, plain
from fault_agent.handover import handover
from fault_agent.models import MODELS
from fault_agent.reader import load_trees

HERE = Path(__file__).parent
TREES = HERE.parent / "trees"
CHARTS = load_trees([TREES / "slow-arms.pdf", TREES / "wont-start.pdf"])
PHRASES = yaml.safe_load((HERE / "phrases.yaml").read_text(encoding="utf-8"))


def play(agent, case: dict, number: int) -> dict:
    """Runs one conversation. The simulated operator only says what the case says they know."""
    config, state = {"configurable": {"thread_id": str(number)}}, None
    state = agent.invoke({"transcript": [("operator", case["says"])]}, config)
    while waiting := state.get("__interrupt__"):
        now = waiting[0].value
        known = case.get("knows", {}).get(now["step"], "I don't know")
        if now["kind"] == "confirm":  # an honest operator ticks only what is true
            reply = "yes" if now["answer"] == known else "no"
        elif known in ("yes", "no"):
            reply = case.get("words", {}).get(now["step"]) or PHRASES[CHARTS[state["chart"]].steps[now["step"]].ask][known][0]
        else:
            reply = known
        state = agent.invoke(Command(resume=reply), config)
    return state


def score(model, check: bool, show: bool = True) -> dict:
    cases = yaml.safe_load((HERE / "cases.yaml").read_text(encoding="utf-8"))
    agent = build(CHARTS, model, check)
    total = dict.fromkeys(("faults", "still listed", "top 3", "person", "called", "facts", "reached", "invented", "refused", "questions", "ticks", "crosses"), 0)
    for number, case in enumerate(cases):
        state = play(agent, case, number)
        said = plain(" | ".join(words for who, words in state["transcript"] if who == "operator"))
        # The handover ends with the full transcript. Only the part above it counts here.
        # When a person is called at once, the transcript is the handover.
        text = plain(handover(state, CHARTS) if case.get("person") else handover(state, CHARTS).split("What was said")[0])
        reached = sum(plain(q) in text for q in case["must_reach"])
        invented = sum(plain(f.quote) not in said for f in state.get("facts", []))
        if case.get("person"):
            good = bool(state.get("call_person"))
            total["person"] += 1
            total["called"] += good
        else:
            causes = [] if state.get("call_person") else walk(CHARTS[state["chart"]], answers_from(state["facts"], state.get("asked", []), state.get("denied", []))).causes
            good = case["hidden"] in causes
            total["faults"] += 1
            total["still listed"] += good
            total["top 3"] += case["hidden"] in causes[:3]
        total["facts"] += len(case["must_reach"])
        total["reached"] += reached
        total["invented"] += invented
        total["refused"] += len(state.get("refused", []))
        total["questions"] += len(state.get("asked", []))
        total["ticks"] += len(state.get("confirmed", []))
        total["crosses"] += len(state.get("denied", []))
        if show:
            print(f"{'ok ' if good and reached == len(case['must_reach']) and not invented else 'BAD'} {case['name']}")
    return total


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=MODELS, default="offline")
    parser.add_argument("--no-check", action="store_true", help="switch the fact check off, to see what it does")
    args = parser.parse_args()
    t = score(MODELS[args.model](), not args.no_check)
    print(f"\nImportant facts that reached the handover: {t['reached']} of {t['facts']}")
    print(f"Invented facts in the handover: {t['invented']} (refused by the check: {t['refused']})")
    print(f"Hidden fault still on the list: {t['still listed']} of {t['faults']}, in the first three: {t['top 3']} of {t['faults']}")
    print(f"A person was called when needed: {t['called']} of {t['person']}")
    print(f"Questions asked: {t['questions']}. Answers confirmed with a tick: {t['ticks']}, stopped with a cross: {t['crosses']}")
    raise SystemExit(0 if t["reached"] == t["facts"] and not t["invented"] and t["still listed"] == t["faults"] and t["called"] == t["person"] else 1)
