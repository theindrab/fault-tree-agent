"""The same agent as a web page: streamlit run app.py"""

import tempfile
from pathlib import Path

import streamlit as st
from langgraph.types import Command
from PIL import ImageDraw

from fault_agent import cards
from fault_agent.agent import build
from fault_agent.handover import handover
from fault_agent.models import MODELS
from fault_agent.reader import read_tree, words_from_scan

TREES = Path(__file__).parent / "trees"
SAMPLES = [p.name for p in sorted(TREES.glob("*.pdf"))] + [p.name for p in sorted(TREES.glob("*-scan.jpg"))]
WHO = {"local": "Free AI on this computer", "offline": "No AI, only fixed phrases"}
ICONS = {"agent": ":material/account_tree:", "operator": ":material/engineering:"}
SAY = {
    "slow-arms": "The arms are slow since this morning. The night shift told me the oil is fine. I restarted it twice. I think the pump is gone.",
    "wont-start": "It won't start after the weekend. I tried it three times. There is no light at all on the dashboard.",
    "pump-no-flow": "The pump runs but there is no water. Yesterday somebody closed a valve, I think.",
    "belt-stops": "The belt stops every ten minutes. I already pulled out the emergency stop button.",
    "low-air": "We have low pressure since yesterday. My colleague cleaned the filter.",
    "no-power": "The generator runs but no power comes out. It stood in the shed all winter.",
}

st.set_page_config(page_title="Fault-Tree Diagnostic Agent", page_icon="🔧", layout="wide")
st.html(cards.STYLE)
st.html(cards.HERO)


@st.cache_data(show_spinner="Reading the fault tree...", max_entries=8)
def read(name: str, data: bytes):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / f"tree{Path(name).suffix.lower()}"
        path.write_bytes(data)
        return read_tree(path, words_from_scan)


def marked(reading):
    """The page as it was given, with every box and arrow the reader found."""
    picture = reading.image.copy()
    draw = ImageDraw.Draw(picture)
    for box in reading.boxes:
        draw.rectangle(box, outline="#0F9D8A", width=5)
    for arrow in reading.arrows:
        x, y = arrow.at
        draw.ellipse((x - 9, y - 9, x + 9, y + 9), fill={"yes": "#2F855A", "no": "#CC0000"}.get(arrow.label, "#999999"))
    return picture


def show_page(place, reading) -> None:
    place.image(marked(reading), width="stretch")
    place.caption(f"{len(reading.boxes)} boxes and {len(reading.arrows)} arrows found by code. Green dot: yes. Red dot: no.")


upload = st.file_uploader("Your fault tree: one page, as PDF, JPG or PNG", type=["pdf", "jpg", "jpeg", "png"])
sample = None
if not upload:  # nothing is read until somebody picks a file, so an example can never be taken for your own tree
    sample = st.selectbox("No fault tree at hand? Try a made-up one", SAMPLES, index=None, placeholder="Choose an example")
if not (upload or sample):
    st.info("Add your fault tree above. Nothing has been read yet.")
    st.stop()
with st.expander("Settings"):
    model = st.radio("Who turns the operator's words into facts?", list(WHO), format_func=WHO.get, horizontal=True)
name, data = (upload.name, upload.getvalue()) if upload else (sample, (TREES / sample).read_bytes())
try:
    reading = read(name, data)
except (ValueError, OSError) as error:
    st.error(f"Could not read {name}: {error}")
    st.stop()
if reading.chart is None:
    st.error("A person must look at this page. It will not be used.\n\n" + "\n".join(f"- {p}" for p in reading.problems))
    show_page(st, reading)
    st.stop()

chart, session = reading.chart, st.session_state
if session.get("for") != (name, model):
    session.update({"for": (name, model), "agent": build({"tree": chart}, MODELS[model]()), "state": None, "talk": 0})
state, config = session.state or {}, {"configurable": {"thread_id": str(session.talk)}}
waiting = state["__interrupt__"][0].value if state.get("__interrupt__") else None


def send(words: str) -> None:
    with st.spinner("Thinking..."):
        session.state = session.agent.invoke(Command(resume=words) if session.state else {"transcript": [("operator", words)]}, config)
    st.rerun()


st.html(
    f'<div class="ft ft-title"><span>{"Your tree:" if upload else "Made-up example:"}</span><b>{cards.escape(chart.title)}</b></div>'
    + cards.numbers(chart, state)
)
talk_tab, handover_tab, logs_tab, page_tab = st.tabs(["Conversation", "Handover", "Two logs", "The page as it was read"])

with talk_tab:
    st.html(cards.safety(chart))
    picture, talk = st.columns([8, 5], gap="medium")
    picture.html(cards.tree(chart, cards.known(state), waiting["step"] if waiting else None))
    if not state:
        talk.info(f"Say what is wrong, in your own words. This tree knows these signs: {', '.join(chart.starts_when)}.")
        example = SAY.get(Path(name).stem.removesuffix("-scan")) if sample else None
        if example:
            talk.write(f"For example: *{example}*")
            if talk.button("Say this", type="primary"):
                send(example)
    else:
        room = talk.container(height=max(cards.height(chart) - (330 if waiting and waiting["kind"] == "confirm" else 130), 260))
        for who, words in [*state["transcript"], *([("agent", waiting["text"])] if waiting and waiting["kind"] == "ask" else [])]:
            room.chat_message(who, avatar=ICONS[who]).text(words)
    if waiting and waiting["kind"] == "confirm":
        talk.html(cards.tick(chart, state, waiting))
        yes, no = talk.columns(2)
        if yes.button("\u2714 Right", width="stretch", type="primary"):
            send("yes")
        if no.button("\u2718 Wrong", width="stretch"):
            send("no")
    elif waiting or not state:
        if reply := talk.chat_input("Your answer" if waiting else "What is wrong?"):
            send(reply)
    elif state.get("call_person"):
        talk.html(cards.call(state))
    else:
        talk.success("Nothing left to ask. The handover for the mechanic is ready, in the next tab.")
    if state and talk.button("Start again"):
        session.update({"state": None, "talk": session.talk + 1})
        st.rerun()
    st.html(cards.last_turn(chart, state) or "<span></span>")

with handover_tab:
    if not state:
        st.info("The handover starts when the operator says what is wrong.")
    elif state.get("call_person"):
        st.html(cards.call(state))
        st.text(handover(state, {"tree": chart}))
    else:
        if waiting:
            st.info("The conversation is still going. This is what the mechanic would get now.")
        else:
            st.download_button("Download the handover", handover(state, {"tree": chart}), file_name="handover.txt", type="primary")
        left, right = st.columns([6, 5], gap="medium")
        left.html(cards.causes(chart, state))
        right.html(cards.for_the_mechanic(chart, state) + cards.ruled_out(chart, state))

with logs_tab:
    if state:
        left, right = st.columns([2, 3], gap="medium")
        for place, table in zip((left, right), cards.logs(chart, state)):
            place.html(table)
    else:
        st.info("Nothing has been said yet.")

with page_tab:
    show_page(st, reading)
