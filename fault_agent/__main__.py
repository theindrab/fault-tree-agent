"""python -m fault_agent trees/slow-arms.pdf "The arms are slow since this morning"
python -m fault_agent read trees/slow-arms.pdf          only read the tree and show it
"""
import argparse
import sys
from pathlib import Path

from langgraph.types import Command

from .agent import build
from .handover import handover
from .models import MODELS
from .reader import load_trees, words_from_scan


def main() -> int:
    parser = argparse.ArgumentParser(prog="fault_agent", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tree", help="a fault tree as PDF, JPG or PNG, or a folder with several. Or: read")
    parser.add_argument("trouble", nargs="?", help="what is wrong, in your own words")
    parser.add_argument("--model", choices=MODELS, default="local", help="local is a free open-source model on this computer")
    args = parser.parse_args()
    only_read = args.tree == "read"
    path = Path(args.trouble if only_read else args.tree)
    try:
        charts = load_trees(sorted(path.glob("*.pdf")) if path.is_dir() else [path], words_from_scan)
        if only_read:
            for chart in charts.values():
                print(chart.title)
                for n, s in chart.steps.items():
                    print(f"  {n}. {'MECHANIC: ' if s.by == 'mechanic' else ''}{s.ask}  YES -> {s.if_yes}  NO -> {s.if_no}")
                print(*(f"  {n}. = {text}" for n, text in chart.causes.items()), sep="\n")
            return 0
        model = MODELS[args.model]()
    except (KeyError, ImportError, ValueError, OSError) as error:
        print(f"Could not start: {error}", file=sys.stderr)
        return 2
    agent, config = build(charts, model), {"configurable": {"thread_id": "1"}}
    state = agent.invoke({"transcript": [("operator", args.trouble or input("What is wrong? "))]}, config)
    shown = False
    while waiting := state.get("__interrupt__"):
        if not shown:
            print("\nFirst, stay safe:", *(f"  - {s}" for s in charts[state["chart"]].safe_now), sep="\n")
            shown = True
        now = waiting[0].value
        state = agent.invoke(Command(resume=input(f"\n{now['text']}{' (yes/no)' if now['kind'] == 'confirm' else ''}\n> ")), config)
    print("\n" + handover(state, charts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
