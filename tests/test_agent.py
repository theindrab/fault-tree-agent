import re
from pathlib import Path

import pytest
import yaml
from langgraph.types import Command
from PIL import Image
from pydantic import ValidationError

from fault_agent import cards
from fault_agent.agent import build
from fault_agent.chart import Chart, Step, pick_chart, walk, way_to
from fault_agent.facts import Fact, answers_from, check_facts
from fault_agent.handover import handover
from fault_agent.models import LLM, Inventor, Offline
from fault_agent.reader import _read, load_trees, read_tree

TREES = Path(__file__).parent.parent / "trees"
CHARTS = load_trees([TREES / "slow-arms.pdf", TREES / "wont-start.pdf"])
ARMS = CHARTS["slow-arms"]


def talk(*said, model=None):
    agent, config = build(CHARTS, model or Offline()), {"configurable": {"thread_id": "t"}}
    state = agent.invoke({"transcript": [("operator", said[0])]}, config)
    for reply in said[1:]:
        state = agent.invoke(Command(resume=reply), config)
    return state


def question(state):
    return state["__interrupt__"][0].value["text"]


def fact(quote="the oil is low", **more):
    return Fact(**{"quote": quote, "kind": "seen"} | more)


def test_both_branches_of_the_chart_are_kept():
    assert walk(ARMS, {"1": "yes", "2": "yes"}).causes == ["4"]
    assert walk(ARMS, {"1": "yes", "2": "no"}).causes == ["5"]


def test_an_unknown_answer_rules_nothing_out():
    found = walk(ARMS, {"1": "unknown"})
    assert set(found.causes) == set(ARMS.causes) and found.gaps == ["1"]


def test_the_operator_never_gets_a_mechanics_check():
    found = walk(ARMS, {"1": "no", "3": "no", "7": "yes"})
    assert found.ask_next is None and found.mechanic == ["9"]


@pytest.mark.parametrize("change", [
    {"steps": {"a": {"ask": "?", "if_yes": "gone", "if_no": "c"}}},  # points nowhere
    {"steps": {"a": {"ask": "?", "if_yes": "a", "if_no": "c"}}},  # goes in a circle
    {"causes": {"c": "C", "lost": "Nothing leads here"}},
])
def test_a_broken_chart_is_refused(change):
    good = {"title": "t", "starts_when": ["x"], "safe_now": [], "start": "a", "steps": {"a": {"ask": "?", "if_yes": "c", "if_no": "c"}}, "causes": {"c": "C"}}
    Chart(**good)
    with pytest.raises(ValidationError):
        Chart(**good | change)


def test_a_chart_is_only_picked_when_one_fits():
    assert pick_chart(CHARTS, "The arms are SLOW") == "slow-arms"
    assert pick_chart(CHARTS, "The radio is broken") is None
    assert pick_chart(CHARTS, "It is slow and won't start") is None


def test_words_nobody_said_are_refused():
    message = "The  arms are slow, the oil is LOW"
    kept, refused = check_facts([fact(), fact("the pump broke"), fact(""), fact(step="9", answer="yes"), fact(step="made_up")], message, ARMS)
    assert len(kept) == 1 and len(refused) == 4


def test_only_what_was_seen_picks_an_arrow():
    for kind in ("heard", "guess"):
        assert answers_from([fact(kind=kind, step="1", answer="yes")], []) == {}
    assert answers_from([fact(step="1", answer="yes")], ["1"]) == {"1": "yes"}


def test_opposite_answers_count_as_unknown():
    both = [fact(step="1", answer="yes"), fact(step="1", answer="no")]
    assert answers_from(both, []) == {"1": "unknown"}


def test_the_agent_does_not_ask_what_it_was_already_told():
    assert question(talk("The arms are slow and the oil is below the mark", "yes")) == ARMS.steps["2"].ask


def test_what_the_ai_understood_needs_a_tick():
    state = talk("The arms are slow and the oil is below the mark")
    assert question(state) == f"I understood: {ARMS.steps['1'].ask} YES. Is that right?"
    crossed = talk("The arms are slow and the oil is below the mark", "no")
    answers = answers_from(crossed["facts"], crossed.get("asked", []), crossed["denied"])
    assert answers == {"1": "unknown"} and set(walk(ARMS, answers).causes) == set(ARMS.causes)


def test_a_plain_yes_or_no_needs_no_tick():
    assert question(talk("The arms are slow", "no")) == ARMS.steps["3"].ask


def test_an_unclear_reply_is_a_gap_and_is_not_asked_again():
    state = talk("The arms are slow", "The tank is blue")
    assert question(state) == ARMS.steps["2"].ask
    assert "1" in walk(ARMS, answers_from(state["facts"], state["asked"])).gaps


@pytest.mark.parametrize("said", [["There is smoke, the arms are slow"], ["The arms are slow", "yes, and oil is spraying out"]])
def test_danger_calls_a_person_at_any_moment(said):
    state = talk(*said)
    assert "Danger" in state["call_person"] and "__interrupt__" not in state
    assert handover(state, CHARTS).startswith("CALL A PERSON NOW")
    assert "Likely causes" not in handover(state, CHARTS)


def test_a_broken_model_calls_a_person_and_keeps_the_words():
    class Broken:
        def read(self, *_):
            raise TimeoutError

    text = handover(talk("The arms are slow", model=Broken()), CHARTS)
    assert "did not work" in text and "The arms are slow" in text


def test_an_invented_fact_never_reaches_the_mechanic():
    state = talk("The arms are slow", "no", "no", "no", model=Inventor())
    assert state["refused"] and "definitely" not in handover(state, CHARTS)


def test_the_handover_has_every_part():
    text = handover(talk("The arms are slow. I tried a restart", "I don't know", "no", "no", "yes"), CHARTS)
    for part in ("What happened", "Already tried", "Likely causes", "Not known yet", "Next check", "What was said"):
        assert part in text
    assert f'{ARMS.steps["3"].ask} "no"' in text


class Scripted(LLM):
    """Gives fixed answers in the place of a real model."""

    def __init__(self, labels, answer):
        self.labels, self.answer = labels, answer

    def ask(self, prompt, schema):
        return self.labels if "1" in schema["properties"] else self.answer


def test_quotes_come_from_the_message_and_not_from_the_model():
    model = Scripted({"1": {"source": "own", "repair": False}, "2": {"source": "told", "repair": True}}, {"meaning": "", "answer": "yes", "sentence": "1"})
    facts = model.read("It is way down. Sam filled it up yesterday!", ARMS, "1")
    assert [(f.quote, f.kind, f.tried, f.step, f.answer) for f in facts] == [
        ("It is way down.", "seen", False, "1", "yes"), ("Sam filled it up yesterday!", "heard", True, None, None)]


@pytest.mark.parametrize("name", sorted(p.stem for p in (TREES / "truth").glob("*.yaml")))
def test_every_box_and_arrow_of_the_pdf_is_read(name):
    truth = yaml.safe_load((TREES / "truth" / f"{name}.yaml").read_text(encoding="utf-8"))
    assert read_tree(TREES / f"{name}.pdf").chart == Chart(**truth)


def test_a_scan_with_a_missing_line_is_not_used():
    image = Image.open(TREES / "low-air-scan.jpg").convert("RGB")
    whole = _read(image, lambda _: "")
    arrow = whole.arrows[0]
    x, y = arrow.at
    image.paste((225, 225, 225), (x - 40, y - 3, x + 40, y + 30))  # wipe out where the line leaves its box
    broken = _read(image, lambda _: "")
    assert len(broken.arrows) == len(whole.arrows) - 1 and broken.chart is None and broken.problems


def test_a_page_without_a_tree_says_so(tmp_path):
    Image.new("RGB", (800, 600), "white").save(tmp_path / "blank.png")
    assert read_tree(tmp_path / "blank.png", lambda _: "").problems == ["No tree was found on this page."]


# ---------- the web page ----------


def boxes(html):
    """Every box of the drawn tree: its text, and how it looks."""
    return {text: kinds.split() for kinds, text in re.findall(r'class="ft-box ([^"]*)"[^>]*>([^<]*)<', html)}


def test_the_drawn_tree_shows_what_is_still_possible():
    drawn = boxes(cards.tree(ARMS, {"1": "no", "3": "no", "7": "yes"}))
    lit = {text.split(".")[0] for text, kinds in drawn.items() if "is-cause" in kinds and "is-out" not in kinds}
    assert lit == {"11", "12"} == set(walk(ARMS, {"1": "no", "3": "no", "7": "yes"}).causes)  # reached through "Go to 9"
    assert "is-out" not in drawn["\U0001f527 Go to 9"] and "is-taken" in drawn["7. Is every movement slow, and not just one?"]


@pytest.mark.parametrize("name", sorted(p.stem for p in (TREES / "truth").glob("*.yaml")))
def test_every_box_of_every_tree_is_drawn(name):
    chart = Chart(**yaml.safe_load((TREES / "truth" / f"{name}.yaml").read_text(encoding="utf-8")))
    drawn = boxes(cards.tree(chart, {}))
    assert {text.split(".")[0].removeprefix("\U0001f527 ") for text in drawn if "Go to" not in text} == chart.steps.keys() | chart.causes.keys()


def test_the_way_to_a_cause_fits_the_answers():
    assert way_to(ARMS, "11", {"1": "no", "3": "no"}) == [("1", "no"), ("3", "no"), ("7", "yes"), ("9", "yes")]
    assert way_to(ARMS, "11", {"3": "yes"})[1] == ("3", "yes")


def test_an_answer_counts_only_after_the_tick():
    waiting = talk("The arms are slow and the oil is below the mark")
    assert cards.known(waiting) == {"1": "unknown"}
    assert cards.known(talk("The arms are slow and the oil is below the mark", "yes")) == {"1": "yes"}


def test_the_page_explains_every_cause():
    state = talk("The arms are slow", "no", "no", "no")
    assert "3 of 3" in cards.causes(ARMS, state) and "The seal in one cylinder is worn" in cards.causes(ARMS, state)
    assert cards.ruled_out(ARMS, state).count("<tr>") == len(ARMS.causes)  # five causes and the head of the table
    assert "Ruled out (5)" in cards.ruled_out(ARMS, state)


def test_words_cannot_change_the_page():
    evil = "<img src=x onerror=alert(1)>"
    chart = Chart(title=evil, starts_when=["slow"], safe_now=[evil], start="1", steps={"1": Step(ask=evil, if_yes="2", if_no="3")}, causes={"2": evil, "3": evil})
    agent, config = build({evil: chart}, Offline()), {"configurable": {"thread_id": "t"}}
    state = agent.invoke({"transcript": [("operator", f"slow {evil}")]}, config)
    parts = [cards.tree(chart, {}), cards.safety(chart), cards.causes(chart, state), cards.for_the_mechanic(chart, state), cards.last_turn(chart, state)]
    assert "<img" not in "".join([*parts, *cards.logs(chart, state)])


def test_the_page_runs_a_whole_conversation():
    from streamlit.testing.v1 import AppTest

    page = AppTest.from_file(str(TREES.parent / "app.py"), default_timeout=60).run()
    assert not page.exception and not page.tabs and "Nothing has been read yet." in page.info[0].value
    page.selectbox[0].select("slow-arms.pdf").run()
    page.radio[0].set_value("offline").run()
    page.chat_input[0].set_value("The arms are slow").run()
    for _ in range(3):
        page.chat_input[0].set_value("no").run()
    assert not page.exception and "handover" in page.success[0].value


def test_the_page_calls_a_person_when_there_is_danger():
    from streamlit.testing.v1 import AppTest

    page = AppTest.from_file(str(TREES.parent / "app.py"), default_timeout=60).run()
    page.selectbox[0].select("slow-arms.pdf").run()
    page.radio[0].set_value("offline").run()
    page.chat_input[0].set_value("The arms are slow and there is smoke").run()
    assert not page.exception and not page.chat_input and not page.success
