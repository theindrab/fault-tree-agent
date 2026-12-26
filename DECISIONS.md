# Decisions

Each choice, the alternatives, and why.

---

## 1. Code reads the shape of the tree, AI only reads words

**Chose:** OpenCV finds the boxes, the lines and the arrowheads. The words come from the PDF. For a scan, a vision model reads one small piece at a time.
**Alternatives:** give the whole page to a vision model and ask for the tree. My first version did this in 2025.
**Why:**
- That version turned a branching tree into a straight list. The yes and no paths were lost.
- "Which two boxes does this line touch?" has one right answer, so it is a job for code.
- Copying a few words from a small picture is a job that even a small model does well.

**What the test says:** on my own six scans, giving the whole page to today's model works as well as this way (73 of 73 boxes, against 72). So the honest reasons are others: a PDF needs no AI at all, the same page always gives the same tree, and code can say exactly which arrow is missing.

---

## 2. A tree with a problem is not used at all

**Chose:** every question needs one yes and one no arrow, every arrow needs two boxes, nothing may go in a circle or be left out. If a rule is broken, the page goes to a person with the reason.
**Alternatives:** use the parts that could be read.
**Why:** half a tree looks like a whole one. A missing arrow could lead to the wrong repair.

---

## 3. Code follows the tree

**Chose:** plain code picks the next question.
**Alternatives:** let the model decide what to ask.
**Why:** "the answer is no, so go to box 3" has one right answer. The AI is for the other part: people don't talk in yes and no. "It's under the line by about two fingers" has to become "yes".

---

## 4. Small questions for a small model

**Chose:** code cuts the message into sentences, and the model answers short questions with fixed choices.
**Alternatives:** one prompt that asks for a full list of facts. I tried this first.
**Why:** with one big prompt, the same model understood 0 of 8 practice answers. With small questions it understood 7 of 8.

Also, the quotes are cut out by code, so they are always the operator's own words.

---

## 5. A tick or a cross for everything the AI understood

**Chose:** when the AI turned words into yes or no, the operator sees what it understood and confirms it. A plain "yes" or "no" needs no tick.
**Alternatives:** trust the model.
**Why:** the model still gets some answers wrong, and a wrong answer looks just as sure as a right one. With a cross, the answer becomes "not known", and no cause is ruled out.
**The price:** one more tap for the operator.

---

## 6. Seen, heard, guess

**Chose:** every fact has one of three labels. Only "seen" can pick an arrow in the tree.
**Alternatives:** treat everything the operator says as true.
**Why:** "the night shift said the oil is fine" may be wrong. In one test case it is, and the agent still finds the leak, because it asks the operator to look. The mechanic still gets what was heard and guessed, with the label.

---

## 7. "I don't know" keeps both paths open

**Chose:** when an answer is not known, code follows both arrows.
**Alternatives:** pick the more common path, or stop.
**Why:** picking one would quietly rule out causes that still fit. The open question goes to the mechanic.

---

## 8. The operator is never asked to do a mechanic's job

**Chose:** boxes marked MECHANIC are never asked. They become the mechanic's next check.
**Alternatives:** ask everything, and let the operator refuse.
**Why:** measuring oil pressure can hurt someone who is not trained for it.

---

## 9. Danger is checked by code, first, on every message

**Chose:** a list of danger words, checked before any AI. The agent then stops and calls a person. It does the same when no tree fits, several fit, or the model fails.
**Alternatives:** ask the model if it sounds dangerous.
**Why:** a model can miss it or be offline. The list also calls a person for "no smoke", and that is the safe mistake.

---

## 10. LangGraph for the conversation

**Chose:** LangGraph.
**Alternatives:** a plain loop.
**Why:** the agent stops in the middle and waits for a person, twice: for an answer, and for a tick. LangGraph keeps the state at that point and continues later. For a chat in one window, a loop would be enough.

---

## 11. An open-source model on my own computer

**Chose:** Qwen 3.5 with 4 billion parameters, through Ollama, on a laptop graphics card with 8 GB.
**Alternatives:** a paid model, or a free online one.
**Why:** it costs nothing, has no daily limit, and what the operator says never leaves the computer. A bigger model would probably make fewer mistakes, so the model is one setting, and the tests can be run again with another one.

I also tried Qwen3-VL 4B. On the practice messages it gave a wrong answer where Qwen 3.5 gave none, and a missing answer is better than a wrong one.
