"""Scores how well fault trees are read: every box and every arrow, compared with trees/truth.

python evals/reading.py                          the PDFs, no AI
python evals/reading.py --kind scan              the scans, a vision model reads the words
python evals/reading.py --kind scan --whole      the simple way: give the whole page to the model and ask for the tree
"""
import argparse
import json
import re
import time
from pathlib import Path

import yaml
from PIL import Image

from fault_agent import ollama
from fault_agent.reader import read_tree, words_from_scan

TREES = Path(__file__).parent.parent / "trees"
WHOLE = {
    "type": "object", "required": ["boxes", "arrows"], "properties": {
        "boxes": {"type": "array", "items": {"type": "object", "required": ["number", "text"], "properties": {"number": {"type": "string"}, "text": {"type": "string"}}}},
        "arrows": {"type": "array", "items": {"type": "object", "required": ["from", "answer", "to"], "properties": {
            "from": {"type": "string"}, "answer": {"type": "string", "enum": ["yes", "no"]}, "to": {"type": "string"}}}},
    },
}
PROMPT = """This page is a fault tree. Every box has a number. Arrows marked YES or NO lead from one box to the next.
List every box with its number and text, and every arrow: the number of the box it leaves, yes or no, and the number of the box it reaches.
A box that says "Go to 9" stands for box 9. Reply with JSON."""


def plain(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower().replace("mechanic:", ""))


def parts(chart: dict) -> tuple[set, set]:
    boxes = {(n, plain(s["ask"])) for n, s in chart["steps"].items()} | {(n, plain(t)) for n, t in chart["causes"].items()}
    return boxes, {(n, a, s[f"if_{a}"]) for n, s in chart["steps"].items() for a in ("yes", "no")}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--kind", choices=("pdf", "scan"), default="pdf")
    parser.add_argument("--whole", action="store_true")
    parser.add_argument("--model")
    parser.add_argument("--only", help="one tree")
    args = parser.parse_args()
    total, started = [0] * 6, time.time()
    for file in sorted((TREES / "truth").glob("*.yaml")):
        if args.only and file.stem != args.only:
            continue
        want_boxes, want_arrows = parts(yaml.safe_load(file.read_text(encoding="utf-8")))
        page, note = TREES / (f"{file.stem}.pdf" if args.kind == "pdf" else f"{file.stem}-scan.jpg"), ""
        if args.whole:
            image = Image.open(page).convert("RGB") if args.kind == "scan" else read_tree(page).image
            image.thumbnail((1600, 1600))
            try:
                got = json.loads(ollama.ask(PROMPT, WHOLE, image, args.model))
                digits = lambda t: re.sub(r"\D", "", t)
                boxes = {(digits(b["number"]), plain(re.sub(r"^\d+\.", "", b["text"]))) for b in got["boxes"] if "go to" not in b["text"].lower()}
                arrows = {(digits(a["from"]), a["answer"], digits(a["to"])) for a in got["arrows"]}
            except (ValueError, OSError) as error:
                boxes, arrows, note = set(), set(), f"failed: {type(error).__name__}"
        else:
            reading = read_tree(page, words_from_scan)
            boxes, arrows = parts(reading.chart.model_dump()) if reading.chart else (set(), set())
            note = "; ".join(reading.problems)
        row = [len(boxes & want_boxes), len(want_boxes), len(arrows & want_arrows), len(want_arrows), len(arrows - want_arrows), not note]
        total = [a + b for a, b in zip(total, row)]
        print(f"{file.stem:<14} boxes {row[0]}/{row[1]}, arrows {row[2]}/{row[3]}, wrong arrows {row[4]}  {note}")
        for number, text in sorted(boxes - want_boxes):
            print(f"    read box {number} as: {text}")
    print(f"\nBoxes: {total[0]} of {total[1]}. Arrows: {total[2]} of {total[3]}. Wrong arrows: {total[4]}. {time.time() - started:.0f} s")
    return 0 if total[0] == total[1] and total[2] == total[3] and not total[4] else 1


if __name__ == "__main__":
    raise SystemExit(main())
