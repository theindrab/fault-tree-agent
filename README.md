# Fault-Tree Diagnostic Agent

[![CI](https://github.com/theindrab/fault-tree-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/theindrab/fault-tree-agent/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-1f2328)

**A machine stops. The operator says what is wrong in their own words. The agent follows the fault tree, asks the right next question, and gives the mechanic a handover: what is known, what was tried and what is still missing.**

AI only works with words: it turns what the operator says into facts, and copies the text from a scan. Code finds the boxes and arrows, follows them and writes the handover, and every fact must quote words that were really said.

It is a prototype. The machines, trees and cases are made up. Do not use them on a real machine.

![The conversation. The answered questions are gold in the fault tree, ruled-out branches are faded, and the chat is beside it.](docs/conversation.webp)

## What you see

### 1. It reads a fault tree from a page

Give it a PDF or a scan. Code finds every box, line and arrowhead. If one arrow is missing, the page is not used and a person must look at it, because half a tree can lead to the wrong repair.

![The page of the fault tree, with a green frame around every box and a dot on every yes and no arrow.](docs/page.webp)

### 2. The operator talks, and the tree lights up

The agent asks one question at a time. The way taken turns gold, ruled-out branches fade, and the causes that still fit stay lit. A box with a wrench is never asked, because the operator should not do a mechanic's job.

### 3. It checks what it understood

People don't say yes and no. They say "it is a bit above the line". The agent shows what it understood, beside the exact words, and waits for a tick or a cross. Nothing is used before that.

![A card with the operator's words, the question and what the agent understood, with a Right and a Wrong button.](docs/tick.webp)

### 4. The mechanic gets the way to every cause

Each cause that still fits has a card: the checks on the way, the answers, and the operator's own words as proof. The other causes are listed with the answer that ruled them out. They are likely causes, never confirmed ones.

![The handover: two likely causes with their checks, the next check, what was tried, and the causes that were ruled out.](docs/handover.webp)

### 5. Two logs, side by side

The transcript holds what was said. The extraction holds what the agent took from it, with a label: seen, heard or a guess. If a fact looks wrong, the original words are next to it.

![The transcript on the left, and the facts taken from it on the right.](docs/logs.webp)

### 6. Danger stops everything

A word such as smoke or spraying is checked by code, before any AI. The agent then stops, asks nothing more and calls a person. It does the same when no tree fits, or when the AI model fails.

![A red card that says: call a person now. Danger sign: smoke.](docs/danger.webp)

## How it works

```mermaid
flowchart TB
    PAGE["Fault tree<br/>PDF or scan"] --> SHAPES["Find boxes and arrows<br/>code"] --> WHOLE{"Is the tree complete?<br/>code"}
    WHOLE -- "no" --> LOOK["A person looks at the page"]
    WHOLE -- "yes" --> TREE[("The tree")]
    OP["The operator's words"] --> SAFE{"Danger sign?<br/>code"}
    SAFE -- "yes" --> PERSON["Call a person"]
    SAFE -- "no" --> PICK{"Does one tree fit?<br/>code"}
    PICK -- "none, or several" --> PERSON
    PICK -- "yes" --> READ["Words into facts<br/>AI model"]
    READ --> CHECK{"Were these words<br/>really said? code"}
    CHECK -- "no" --> DROP["Refused"]
    CHECK -- "yes" --> TICK["Operator confirms<br/>tick or cross"]
    TICK --> WALK{"Follow the arrows<br/>code"}
    WALK -- "something to ask" --> ASK["Ask the operator"]
    ASK -- "waits for the answer" --> SAFE
    WALK -- "nothing left to ask" --> OUT["Handover for the mechanic"]
    TREE --> PICK
    TREE --> WALK
```

[LangGraph](https://github.com/langchain-ai/langgraph) runs the conversation. It stops at each question and at each tick, keeps the state, and continues when the operator answers.

| File | What it does |
|---|---|
| [`reader.py`](fault_agent/reader.py) | finds boxes and arrows on a page with OpenCV, and refuses a broken tree |
| [`chart.py`](fault_agent/chart.py) | holds the tree, checks every arrow, follows it |
| [`agent.py`](fault_agent/agent.py) | the conversation, as a LangGraph graph |
| [`models.py`](fault_agent/models.py) | the AI model: small questions with fixed answers |
| [`facts.py`](fault_agent/facts.py) | what a fact is, and the checks it must pass |
| [`handover.py`](fault_agent/handover.py) | writes the handover, no AI |
| [`cards.py`](fault_agent/cards.py) | draws the web page: the live tree, the causes, the logs |
| [`trees/make_trees.py`](trees/make_trees.py) | draws the six made-up trees, with a crooked, noisy "scan" of each |

## Results

The model is Qwen 3.5 with 4 billion parameters. It is free and runs on my laptop through Ollama, so what the operator says never leaves the computer.

**Whole conversations.** A simulated operator plays 16 cases. Twelve hide a known fault, and in four a person must be called.

| | Qwen 3.5 4B | A model that makes things up, check **off** | The same model, check **on** |
|---|---|---|---|
| Important facts that reached the handover | 33 of 34 | 30 of 34 | 34 of 34 |
| **Invented facts in the handover** | **0** | **42** | **0** |
| Hidden fault still on the list | 12 of 12 | 12 of 12 | 12 of 12 |
| Person called when needed | 4 of 4 | 3 of 4 | 4 of 4 |

In those cases Qwen's answers got 25 ticks and 7 crosses. So about one in five was wrong, and **the tick is what kept them out**. The simulated operator always ticks correctly. A real one may not.

The one lost fact shows a limit. The operator said "the oil is below the mark", and Qwen also took from it that there is no fresh oil under the machine. Nobody had said that. It was true, so the operator ticked it, and the agent never asked. The answer was right, but its quote proves nothing.

**Real ways of talking.** 24 messages such as "it's caked, you can't even see the fins", kept away while I wrote the prompts. Qwen understood 14 of 17 answers, missed 1, and gave 4 wrong answers. It kept 6 of 7 unclear messages open. A bigger model may do better: the model is one setting.

**Reading the page.** Six made-up trees, every box and every arrow compared with the right answer.

| | Boxes | Arrows | AI used |
|---|---|---|---|
| PDF | 73 of 73 | 68 of 68 | none |
| Scan, code finds the shapes and AI reads the words | 72 of 73 | 68 of 68 | words only |
| Scan, the whole page given to the AI | 73 of 73 | 68 of 68 | everything |

The one wrong box is a spelling: "squeel" for "squeal". Giving the whole page to the AI did just as well on these six pages. I still let code find the shapes: a PDF then needs no AI, the same page always gives the same tree, and code can say which arrow is missing.

**What this does not show:** I drew these trees myself, so they are tidier than real ones. No real operator or mechanic has used it yet.

## Quick start

```bash
git clone https://github.com/theindrab/fault-tree-agent && cd fault-tree-agent
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[app,dev]"

ollama pull qwen3.5:4b           # the free local model, from ollama.com
streamlit run app.py
```

Without Ollama, open Settings on the page and choose "No AI, only fixed phrases". Then only the phrases in [`evals/phrases.yaml`](evals/phrases.yaml) are understood.

In the terminal, and the tests:

```bash
python -m fault_agent trees/slow-arms.pdf "The arms are slow since this morning"
python -m fault_agent read trees/slow-arms.pdf             # only read the tree
pytest -q
python evals/run.py --model local                          # the 16 conversations
python evals/run.py --model offline-inventor --no-check    # what goes wrong without the check
python evals/spoken.py --set test --model local            # real ways of talking
python evals/reading.py --kind scan                        # the scans
```

There is also a Gemini connection (`--model gemini`). It has never been run on the real service.

## Decisions

The short version. The reasoning is in [DECISIONS.md](DECISIONS.md).

- **Code follows the tree, not AI.** Every branch is kept.
- **A fact needs a quote.** If the operator did not say those words, it is refused.
- **Seen, heard and guess are different.** Only what the operator saw picks the next step.
- **"I don't know" rules nothing out.** It becomes a gap for the mechanic.
- **A missing fact is better than a made-up one.** A missing fact shows up as a gap. A made-up one looks true.

## Where the first version failed

I built the first version in notebooks in 2025. A vision model read a fault tree and wrote out the steps, a second model turned them into a knowledge graph in Neo4j, and I tried the same idea on three shift logs.

- The branching tree became a straight list. The yes and no paths were lost.
- From the shift logs, the graph kept the people, the truck and the dates, but **none of the 16** issues, actions and recommendations.
- Nothing was checking the AI.

So here code checks and follows the tree, and every fact is checked against what was said.

## Known limits

- A quote proves the words were said. It does not prove the model understood them, or that they fit the question. The tick catches wrong answers, not wrong quotes.
- Danger signs are found by simple words, so "no smoke" also calls a person. A danger described in other words could be missed.
- I tested PDFs and simulated scans, not phone photos. It reads one style of page: numbered boxes, straight lines, and YES or NO beside each arrow. One tree per page, typed English only.
- A conversation is kept in memory, so it is lost when the program stops.

## Roadmap

- [x] Read trees from PDFs and scans, a live tree, checked facts, a handover, and a scored local model
- [ ] Score bigger models, and pick one by how little it gets wrong
- [ ] Voice in regional languages, with the same tick or cross
- [ ] Memory for each machine, and patterns from fixes that held
