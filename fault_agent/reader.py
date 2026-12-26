"""Reads a fault tree from a PDF or a scan.

Code finds the boxes, the lines and the arrowheads, because those have exact answers. The words come from the PDF itself.
A scan has no words inside, so there a vision model reads one small piece at a time. It never has to understand the tree.
"""
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
import pypdfium2
from PIL import Image
from pydantic import ValidationError

from .chart import Chart

DPI = 150
ReadWords = Callable[[Image.Image], str]
Rect = tuple[int, int, int, int]  # left, top, right, bottom, in pixels


@dataclass
class Arrow:
    start: int  # the box it leaves, by its place in the list
    end: int
    at: tuple[int, int]  # where it leaves the box
    label: str = ""


@dataclass
class Reading:
    image: Image.Image
    boxes: list[Rect]
    words: list[str]
    arrows: list[Arrow]
    chart: Chart | None = None
    problems: list[str] = field(default_factory=list)  # anything here means a person must look


def read_tree(path: str | Path, read_words: ReadWords | None = None) -> Reading:
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        with pypdfium2.PdfDocument(path) as pdf:
            if len(pdf) != 1:
                raise ValueError(f"Give one tree per file. This PDF has {len(pdf)} pages.")
            image = pdf[0].render(scale=DPI / 72).to_pil().convert("RGB")
            text, high = pdf[0].get_textpage(), pdf[0].get_height()
            if text.count_chars() > 40:
                k = 72 / DPI
                return _read(image, lambda r: text.get_text_bounded(r[0] * k, high - r[3] * k, r[2] * k, high - r[1] * k))
    elif path.suffix.lower() in {".jpg", ".jpeg", ".png"}:
        image = Image.open(path).convert("RGB")
    else:
        raise ValueError(f"Cannot read {path.suffix or 'this file'}. Use PDF, JPG or PNG.")
    if read_words is None:
        raise ValueError("This is a scan, so its words need a vision model. Use --model local.")
    return _read(image, lambda r: read_words(image.crop(r)))


def load_trees(paths: list[str | Path], read_words: ReadWords | None = None) -> dict[str, Chart]:
    """A tree with a problem is not used at all. Half a tree would lead people the wrong way."""
    charts = {}
    for path in map(Path, paths):
        reading = read_tree(path, read_words)
        if reading.chart is None:
            raise ValueError(f"{path.name} needs a person to look at it:\n  " + "\n  ".join(reading.problems))
        charts[path.stem] = reading.chart
    return charts


def _read(image: Image.Image, words_in: Callable[[Rect], str]) -> Reading:
    grey = np.asarray(image.convert("L"))
    dark = (cv2.GaussianBlur(grey, (3, 3), 0) < np.median(grey) * 0.6).astype(np.uint8)
    boxes = _find_boxes(dark)
    if len(boxes) < 3:
        return Reading(image, boxes, [], [], problems=["No tree was found on this page."])
    arrows, texts, problems = _find_arrows(dark, boxes)
    words = [_clean(words_in((x1 + 5, y1 + 5, x2 - 5, y2 - 5))) for x1, y1, x2, y2 in boxes]
    size = float(np.median([b[3] - b[1] for b in boxes]))
    for word in _join(texts) if arrows else []:
        nearest = min(arrows, key=lambda a: _distance(word, a.at))  # each word belongs to one arrow only
        if _distance(word, nearest.at) < size * 0.42:
            said = re.findall(r"\b(yes|no)\b", words_in((word[0] - 5, word[1] - 5, word[2] + 5, word[3] + 5)).lower())
            nearest.label = said[0] if len(said) == 1 and nearest.label in ("", said[0]) else "?"
    for arrow in arrows:
        arrow.label = arrow.label.strip("?")
    reading = Reading(image, boxes, words, arrows, problems=problems)
    _build(reading, words_in((0, 0, image.width, min(b[1] for b in boxes) - 5)))
    return reading


def _find_boxes(dark: np.ndarray) -> list[Rect]:
    """A box is a white (or grey) area with four straight sides and a dark line all around it."""
    contours, tree = cv2.findContours(dark, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for contour, (_, _, _, parent) in zip(contours, tree[0] if tree is not None else []):
        x, y, w, h = cv2.boundingRect(contour)
        if parent < 0 or w < 60 or h < 40 or w > dark.shape[1] * 0.6:
            continue
        (_, (rw, rh), _) = cv2.minAreaRect(contour)
        if cv2.contourArea(contour) > 0.94 * rw * rh:
            boxes.append((x, y, x + w, y + h))
    return sorted(boxes, key=lambda b: (b[1], b[0]))


def _find_arrows(dark: np.ndarray, boxes: list[Rect]) -> tuple[list[Arrow], list[Rect], list[str]]:
    """Wipe out the boxes. What is left are lines and letters. A line touches two boxes, and its thick end is the arrowhead."""
    rest = dark.copy()
    for x1, y1, x2, y2 in boxes:
        rest[max(y1 - 6, 0): y2 + 6, max(x1 - 6, 0): x2 + 6] = 0
    count, labels, stats, _ = cv2.connectedComponentsWithStats(rest, connectivity=8)
    arrows, texts, problems = [], [], []
    for i in range(1, count):
        x, y, w, h, area = stats[i]
        if area < 6:
            continue
        ys, xs = np.nonzero(labels[y: y + h, x: x + w] == i)
        xs, ys = xs + x, ys + y
        touching = {}
        for n, (x1, y1, x2, y2) in enumerate(boxes):
            close = (xs > x1 - 12) & (xs < x2 + 12) & (ys > y1 - 12) & (ys < y2 + 12)
            if close.any():
                wide = (xs > x1 - 24) & (xs < x2 + 24) & (ys > y1 - 24) & (ys < y2 + 24)
                touching[n] = (int(wide.sum()), (int(xs[close].mean()), int(ys[close].mean())))
        if max(w, h) < 40:
            texts.append((x, y, x + w, y + h))
        elif len(touching) == 2:
            (a, (thick_a, at_a)), (b, (thick_b, at_b)) = touching.items()
            if max(thick_a, thick_b) < 1.4 * min(thick_a, thick_b):
                problems.append(f"A line near {at_a} has no clear arrowhead.")
            else:
                arrows.append(Arrow(b, a, at_b) if thick_a > thick_b else Arrow(a, b, at_a))
        elif touching:
            problems.append(f"A line near {next(iter(touching.values()))[1]} touches {len(touching)} boxes, not 2.")
    return arrows, texts, problems


def _join(letters: list[Rect]) -> list[Rect]:
    """Letters on one line with small gaps are one word."""
    words: list[Rect] = []
    for x1, y1, x2, y2 in sorted(letters):
        for i, (a1, b1, a2, b2) in enumerate(words):
            if -2 <= x1 - a2 < 10 and min(y2, b2) - max(y1, b1) > 0.5 * min(y2 - y1, b2 - b1):
                words[i] = (a1, min(b1, y1), max(a2, x2), max(b2, y2))
                break
        else:
            words.append((x1, y1, x2, y2))
    return words


def _build(r: Reading, header: str) -> None:
    """From boxes and arrows to a chart. Every rule that is broken becomes a problem, never a silent guess."""
    names: list[str | None] = []
    for words in r.words:
        jump, numbered = re.fullmatch(r"go to (?:step |box )?(\d+)\.?", words, re.I), re.match(r"(\d+)\s*[.):]\s*(.+)", words)
        names.append(jump[1] if jump else numbered[1] if numbered else None)
        if not names[-1]:
            r.problems.append(f'A box has no number: "{words}"')
    real = {n: re.sub(r"^\d+\s*[.):]\s*", "", w) for n, w in zip(names, r.words) if n and not w.lower().startswith("go to")}
    if len(real) != sum(not w.lower().startswith("go to") for w in r.words):
        r.problems.append("Two boxes have the same number.")
    out: dict[str, dict[str, str]] = {}
    for a in r.arrows:
        start, end = names[a.start], names[a.end]
        if not a.label:
            r.problems.append(f"The arrow from {start} to {end} has no readable yes or no.")
        elif a.label in out.setdefault(start, {}):
            r.problems.append(f"Box {start} has two arrows for {a.label}.")
        else:
            out[start][a.label] = end
    for n, ways in out.items():
        if len(ways) != 2:
            r.problems.append(f"Box {n} has {' and '.join(ways) or 'no'} but not both arrows.")
    lines = [line.strip() for line in header.splitlines() if line.strip()]
    named = lambda key: [m[1].strip() for line in lines if (m := re.match(rf"{key}\s*:\s*(.+)", line, re.I))]
    signs = [s.strip().lower() for line in named("signs") for s in line.split(",") if s.strip()]
    first = sorted(set(real) - {names[a.end] for a in r.arrows})
    if len(first) != 1:
        r.problems.append(f"The tree must have one first box. Found: {', '.join(first) or 'none'}.")
    if not signs or not lines:
        r.problems.append("The page has no title or no signs line.")
    if r.problems:
        return
    mechanic = re.compile(r"^mechanic\s*:\s*", re.I)
    try:
        r.chart = Chart(
            title=lines[0], starts_when=signs, safe_now=named("safety"), start=first[0],
            steps={n: {"ask": mechanic.sub("", real[n]), "if_yes": w["yes"], "if_no": w["no"], "by": "mechanic" if mechanic.match(real[n]) else "operator"} for n, w in out.items()},
            causes={n: t for n, t in real.items() if n not in out},
        )
    except (ValidationError, KeyError) as error:
        r.problems.append(f"The tree is not complete: {error}")


def _distance(rect: Rect, point: tuple[int, int]) -> float:
    dx = max(rect[0] - point[0], 0, point[0] - rect[2])
    dy = max(rect[1] - point[1], 0, point[1] - rect[3])
    return (dx * dx + dy * dy) ** 0.5


def _clean(text: str) -> str:
    return " ".join(text.split())


def words_from_scan(image: Image.Image) -> str:
    """One small piece of a scan, read by the vision model."""
    from . import ollama

    if max(image.size) < 700:
        scale = min(3.0, 700 / max(image.size))
        image = image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)
    schema = {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}
    prompt = "Copy the text in this picture exactly. Keep the line breaks. Add nothing. Reply with JSON."
    return json.loads(ollama.ask(prompt, schema, image))["text"]
