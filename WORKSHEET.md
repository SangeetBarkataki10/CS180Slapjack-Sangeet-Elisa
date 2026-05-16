# Lab 6 Worksheet

Student Name: Sangeet Barkataki
Section: Wed 4 PM
Project Name: Slapjack -- Sangeet Barkataki, Elisa D'sa
Date: 5/15

---

## 1) Current Snapshot of Your Own Project

- Current status (one line): Engine integrated
- Next small step (one line): Set up interface

## 2) Discussion Questions

### A) Tool Use vs Keyword Matching

Question: Why use an LLM to determine intent instead of checking if the user's message contains specific keywords?

Your answer: The latter is brittle as it forces validity to be defined extremely specifically and narrowly. LLMs on the other hand can not only account for synonyms far more flexibly, it can parse context far better. This is crucial since context and intent are fundamentally intertwined.


### B) Reflection Value

Question: The Reflection step adds a second LLM call, which costs time and money. When is this cost worth paying, and when might you skip it?

Your answer: This step can be skipped if a task is trivially or sufficiently easy for a team of developers to carry out within a financial time window. On the other hand, if the time and money 


### C) Mock vs Integration Testing

Question: The engine unit tests mock the storage layer. The Lab 6 tests hit a real Google Sheet. Why does the choice of mocking vs. integration testing differ between the engine layer and the storage layer?

Your answer: The engine layer is the main rule setter for behavior and defines interactions, while the storage layer is an interaction point. As a result, the engine layer needs to be tested in isolation to run proper unit testing without introducing true failure points. On the other hand, the storage layer needs to be tested along with the engine to ensure it behaves properly.

---

## 3) Optional Extension: Manual Multi-Turn SDK Tool Calling

Complete this section only if you ran `engine_native_tools.py`.

```bash
cp ../Lab6/templates/src/engine/engine_native_tools.py src/engine/
python -m src.engine.engine_native_tools
```

- [ ] I ran the demo and saw `[Turn 1]`, `[Execute]`, and `[Turn 2]` printed for at least one input.

### Observation 1 — The two turns

For input `"Show me all registered members."`, paste what the terminal printed for each step:

`[Turn 1]  model chose →`

`[Execute] tool returned →`

`[Turn 2]  model synthesized final answer`

Final output string:


### Observation 2 — Incomplete input

Input: `"Register incomplete."`

Did the demo print a `[Turn 1]` / `[Execute]` / `[Turn 2]` sequence, or did it return immediately from Turn 1?

Primary engine output (`engine.py`):

Native multi-turn output (`engine_native_tools.py`):

Which behavior is more reliable for a production system, and why?


### Observation 3 — Return contract

Primary engine returns `{"status": ..., "message": ..., "data": ...}`. The native version returns a plain `str`.

Why does returning an unstructured string make the native version harder to integrate with an interface layer?


### Observation 4 — Dynamic tool list (OPTIONAL TODO 3)

If you completed OPTIONAL TODO 3 (adding `find_member` to the tool list):

What did `_describe_tools` generate for `find_member` without any changes to the function?

Did the model correctly route a "find member" request to it?


### Observation 5 — Your preference

Given the tradeoffs in the comparison table, which approach would you choose for a production feature? Justify in 2-3 sentences.
