"""Draws simulated fault trees: a clean PDF of each, and a crooked, noisy "scan" of it. Made up, not for real machines.

Each tree is written once below. The same text gives the drawing and the right answer in trees/truth, so a reader can be scored.
A step is (question, yes, no). A cause is a plain text. M: marks a check for the mechanic. An int means "go to that box".
"""
import sys
from pathlib import Path

import numpy as np
import pypdfium2
import yaml
from PIL import Image, ImageFilter
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

HERE = Path(__file__).parent
MM = 72 / 25.4

TREES = {
    "slow-arms": dict(
        title="Loader arms are slow or weak", signs="slow, weak, sluggish, lifting",
        safety=["Lower the arms to the ground and stop the engine.", "Do not open any cap or hose. The oil can be hot and under pressure."],
        tree=("Look at the oil window on the tank. Is the oil below the mark?",
              ("Is there fresh oil under the machine?", "A hose or a fitting is leaking", "The oil was not filled up"),
              ("Is the oil temperature light on?",
               ("Is the cooler behind the grille covered in dust?", "The cooler is blocked, so the oil gets too hot",
                ("M: Measure the pump pressure. Is it below the value in the manual?", "The pump is worn", "The main valve is stuck")),
               ("Is every movement slow, and not just one?", 9, "The seal in one cylinder is worn")))),
    "wont-start": dict(
        title="Engine does not start", signs="not start, won't start, doesn't start, didn't start, no start", across=True,
        safety=["Put the machine in neutral, set the parking brake and take the key out.", "Do not try to start it with a cable from another machine."],
        tree=("Turn the key one step. Do the dashboard lights come on?",
              ("Does the engine turn over when you try to start it?",
               ("Does the fuel gauge show empty?", "The tank is empty",
                ("M: Take out the fuel filter. Is it blocked?", "The fuel filter is blocked", "Air got into the fuel line")),
               ("Is the gear lever in neutral?",
                ("M: Measure at the starter with the key turned. Does it get power?", "The starter motor is broken", "The relay of the starter is broken"),
                "The machine was left in gear, so it blocks the start")),
              ("Are the battery connections loose, or covered in white powder?", "A battery connection is loose or dirty", "The battery is flat"))),
    "pump-no-flow": dict(
        title="Water pump runs but gives no water", signs="no water, no flow, pump runs dry", font="Times-Roman",
        safety=["Switch the pump off at the panel.", "Keep your hands away from the coupling."],
        tree=("Is the inlet valve open?",
              ("Is the water in the tank above the pump inlet?",
               ("Do you hear a rattling noise like gravel?", "Air is getting into the suction pipe",
                ("M: Open the inspection cover. Is the impeller worn?", "The impeller is worn", "Something is blocking the outlet pipe")),
               "The tank is too low"),
              "The inlet valve was left closed")),
    "belt-stops": dict(
        title="Conveyor belt stops by itself", signs="belt stops, belt stopped, conveyor", across=True, font="Courier",
        safety=["Press the emergency stop.", "Never clear a jam while the belt has power."],
        tree=("Is an emergency stop button pressed in?", "An emergency stop was pressed",
              ("Is the motor too hot to stand next to?",
               ("Is material jammed under the belt?", "Jammed material overloads the motor", ("M: Is the bearing of the drive roller loose?", "The bearing is worn", "The motor is too small for the load")),
               ("Does the belt run to one side?", ("M: Are the end rollers out of line?", "The rollers are out of line", "The belt has stretched on one side"), "The speed sensor is dirty")))),
    "low-air": dict(
        title="Air compressor does not reach pressure", signs="low pressure, no air, low air",
        safety=["Stand away from the hoses. A loose hose can whip.", "Do not tighten anything while there is pressure."],
        tree=("Can you hear air leaking?",
              ("Does the noise come from a hose?", "A hose is leaking", "The safety valve does not close"),
              ("Is the air filter grey with dust?", "The air filter is blocked",
               ("Does the drive belt squeal at the start?", "The drive belt is slipping",
                ("M: Do the piston rings pass the leak test?", ("M: Does the pressure switch stop it too early?", "The pressure switch is set too low", "The inlet valve plate is broken"), "The piston rings are worn"))))),
    "no-power": dict(
        title="Generator runs but gives no power", signs="no power, no electricity, gives nothing", font="Times-Roman", across=True,
        safety=["Do not touch any cable or socket.", "Keep the area dry."],
        tree=("Is the main switch on the panel in the ON position?",
              ("Does the voltage meter show zero?",
               ("Has it been unused for more than three months?", "It lost its magnetism in storage", ("M: Is there voltage at the winding?", "The voltage regulator is broken", "The winding is broken")),
               ("Does it work when only one machine is plugged in?", "Too many machines are plugged in", "The output socket is broken")),
              "The main switch is off")),
}


def number(tree) -> dict[int, dict]:
    """Gives every box a number, from the top, one level after the other."""
    boxes, queue = {}, [(tree, None, None)]
    n = 0
    while queue:
        node, parent, answer = queue.pop(0)
        if isinstance(node, int):
            boxes[parent][answer] = node
            continue
        n += 1
        if parent:
            boxes[parent][answer] = n
        if isinstance(node, str):
            boxes[n] = {"text": node}
        else:
            boxes[n] = {"text": node[0].removeprefix("M: "), "mechanic": node[0].startswith("M: ")}
            queue += [(node[1], n, "yes"), (node[2], n, "no")]
    return boxes


def truth(spec: dict) -> dict:
    boxes = number(spec["tree"])
    return {
        "title": spec["title"], "starts_when": spec["signs"].split(", "), "safe_now": spec["safety"], "start": "1",
        "steps": {str(n): {"ask": b["text"], "if_yes": str(b["yes"]), "if_no": str(b["no"]), "by": "mechanic" if b["mechanic"] else "operator"} for n, b in boxes.items() if "yes" in b},
        "causes": {str(n): b["text"] for n, b in boxes.items() if "yes" not in b},
    }


def draw(name: str, spec: dict, folder: Path) -> Path:
    boxes, font, across = number(spec["tree"]), spec.get("font", "Helvetica"), spec.get("across", False)
    width, height = landscape(A3)
    path = folder / f"{name}.pdf"
    c = canvas.Canvas(str(path), pagesize=(width, height), invariant=1)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(40, height - 42, spec["title"])
    c.setFont("Helvetica", 11)
    for i, line in enumerate([f"Signs: {spec['signs']}", *(f"Safety: {s}" for s in spec["safety"])]):
        c.drawString(40, height - 62 - i * 15, line)

    # Places: every end of the tree gets its own lane, and a step sits between its two branches.
    lanes, spots, ends, drawn = 0, {}, [], set()

    def place(n: int, depth: int, key) -> float:
        nonlocal lanes
        box = boxes[n]
        if key in spots or n in drawn or "yes" not in box:
            lane = lanes
            lanes += 1
            ends.append((key, n))
        else:
            drawn.add(n)
            lane = (place(box["yes"], depth + 1, (n, "yes")) + place(box["no"], depth + 1, (n, "no"))) / 2
        spots[key] = (n, lane, depth, n in drawn and key not in [e[0] for e in ends])
        return lane

    # A box with two ways in is drawn at the first one. The second way in gets a small "Go to" box.
    place(1, 0, "start")
    depth = max(s[2] for s in spots.values()) + 1
    top = height - 120
    bw, bh = (min(150, (width - 80) / depth - 45), 62) if across else (min(150, (width - 80) / lanes - 14), 78)

    def centre(lane: float, d: int) -> tuple[float, float]:
        if across:
            return 40 + bw / 2 + d * (width - 80 - bw) / max(depth - 1, 1), top - bh / 2 - lane * (top - 40 - bh) / max(lanes - 1, 1)
        return 40 + bw / 2 + lane * (width - 80 - bw) / max(lanes - 1, 1), top - bh / 2 - d * (top - 40 - bh) / max(depth - 1, 1)

    inner = {n: key for key, (n, _, _, main) in spots.items() if main}
    for key, (n, lane, d, main) in spots.items():
        x, y = centre(lane, d)
        box, again = boxes[n], not main and "yes" in boxes[n]
        words = f"Go to {n}" if again else f"{n}. {'MECHANIC: ' if box.get('mechanic') else ''}{box['text']}"
        c.setLineWidth(1.2)
        c.setFillGray(0.9 if "yes" not in box else 1)
        c.rect(x - bw / 2, y - bh / 2, bw, bh, fill=1)
        c.setFillGray(0)
        c.setFont(font, 10)
        lines = simpleSplit(words, font, 10, bw - 14)
        for i, line in enumerate(lines):
            c.drawCentredString(x, y + (len(lines) / 2 - i) * 12 - 9, line)
        if key == "start":
            continue
        parent, answer = key
        _, plane, pd, _ = spots[inner[parent]]
        px, py = centre(plane, pd)
        side = 1 if answer == "no" else -1
        if across:
            sx, sy, mid = px + bw / 2, py - side * bh / 4, (px + x) / 2 + (0 if answer == "yes" else 0)
            c.lines([(sx, sy, mid, sy), (mid, sy, mid, y), (mid, y, x - bw / 2, y)])
            head = (x - bw / 2, y, -8, 4, -8, -4)
            c.setFont("Helvetica-Bold", 10)
            c.drawString(sx + 3, sy + 4, answer.upper())
        else:
            sx, sy, mid = px + side * bw / 4, py - bh / 2, (py + y) / 2
            c.lines([(sx, sy, sx, mid), (sx, mid, x, mid), (x, mid, x, y + bh / 2)])
            head = (x, y + bh / 2, 4, 8, -4, 8)
            c.setFont("Helvetica-Bold", 10)
            c.drawString(sx + 4 if side > 0 else sx - 26, sy - 12, answer.upper())
        hx, hy, ax, ay, bx, by = head
        p = c.beginPath()
        p.moveTo(hx, hy)
        p.lineTo(hx + ax, hy + ay)
        p.lineTo(hx + bx, hy + by)
        p.close()
        c.drawPath(p, fill=1)
    c.save()
    return path


def scan(pdf: Path, seed: int) -> None:
    """What a phone or an old scanner does to it: a little crooked, blurred, grey and noisy."""
    rng = np.random.default_rng(seed)
    with pypdfium2.PdfDocument(pdf) as doc:
        image = doc[0].render(scale=150 / 72).to_pil().convert("L")
    image = image.rotate(rng.choice([-1, 1]) * rng.uniform(0.4, 0.9), fillcolor=255, resample=Image.BICUBIC).filter(ImageFilter.GaussianBlur(0.6))
    pixels = np.asarray(image, dtype=float) * 0.88 + 12 + rng.normal(0, 7, (image.height, image.width))
    Image.fromarray(pixels.clip(0, 255).astype("uint8")).save(pdf.with_name(f"{pdf.stem}-scan.jpg"), quality=80)


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
    (out / "truth").mkdir(parents=True, exist_ok=True)
    for i, (name, spec) in enumerate(TREES.items()):
        scan(draw(name, spec, out), i)
        (out / "truth" / f"{name}.yaml").write_text(yaml.safe_dump(truth(spec), sort_keys=False, width=1000), encoding="utf-8", newline="\n")
