"""Scores how well a model reads real speech. python evals/spoken.py --set test --model local"""
import argparse
import time
from pathlib import Path

import yaml

from fault_agent.facts import answers_from, check_facts, plain
from fault_agent.models import MODELS, Local
from fault_agent.reader import load_trees

HERE = Path(__file__).parent
CHARTS = load_trees([HERE.parent / "trees" / f"{t}.pdf" for t in ("slow-arms", "wont-start")])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", choices=("dev", "test"), default="dev")
    parser.add_argument("--model", default="local", help="offline, local, gemini, or the name of an Ollama model")
    args = parser.parse_args()
    model = MODELS[args.model]() if args.model in MODELS else Local(args.model)
    n = dict.fromkeys(("answers", "right", "missed", "wrong", "stayed open", "open", "labels", "labels right", "tried", "tried right", "refused", "failed"), 0)
    started = time.time()
    cases = yaml.safe_load((HERE / "spoken.yaml").read_text(encoding="utf-8"))[args.set]
    for case in cases:
        chart, asking, notes = CHARTS[case["tree"]], case.get("asking"), []
        try:
            facts, refused = check_facts(model.read(case["says"], chart, asking), case["says"], chart)
        except Exception as error:
            facts, refused = [], []
            n["failed"] += 1
            notes.append(f"failed: {type(error).__name__}: {error}"[:150])
        n["refused"] += len(refused)
        got = {s: a for s, a in answers_from(facts, []).items() if a != "unknown"}
        for step, want in case["means"].items():
            n["answers"] += 1
            kind = "missed" if step not in got else "right" if got[step] == want else "wrong"
            n[kind] += 1
            if kind != "right":
                notes.append(f"{kind} {step}")
        extra = got.keys() - case["means"].keys()  # an answer nobody gave can send the mechanic the wrong way
        n["wrong"] += len(extra)
        notes += [f"wrong {s}={got[s]}, nobody said so" for s in extra]
        if not case["means"]:
            n["open"] += 1
            n["stayed open"] += not extra
        for words, label in case.get("label", {}).items():
            n["labels"] += 1
            good = any(plain(words) in plain(f.quote) and f.kind == label for f in facts)
            n["labels right"] += good
            notes += [] if good else [f"not kept as {label}: {words}"]
        if words := case.get("tried"):
            n["tried"] += 1
            good = any(plain(words) in plain(f.quote) and f.tried for f in facts)
            n["tried right"] += good
            notes += [] if good else [f"not kept as tried: {words}"]
        if notes:
            print(f'"{case["says"]}"\n    ' + "; ".join(notes))
    print(f"\n{getattr(model, 'name', args.model)}, {args.set} set, {len(cases)} messages, {time.time() - started:.0f} s")
    print(f"Answers understood: {n['right']} of {n['answers']} (missed {n['missed']})")
    print(f"Wrong answers: {n['wrong']}")
    print(f"Unclear messages left open: {n['stayed open']} of {n['open']}")
    print(f"Heard and guess labels: {n['labels right']} of {n['labels']}. Already tried: {n['tried right']} of {n['tried']}")
    print(f"Facts refused because the words were not said: {n['refused']}. Model failures: {n['failed']}")


if __name__ == "__main__":
    main()
