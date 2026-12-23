# Memory Agent

**A team of AI agents that remembers its own engineering decisions, using a shared memory server over MCP.**

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](requirements.txt)
[![MCP](https://img.shields.io/badge/MCP-memory%20server-191919)](memory/server.py)
[![LangGraph](https://img.shields.io/badge/LangGraph-4%20agents-1C3C3C)](agents/team.py)
[![Tests](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white)](tests)

---

## Overview

AI agents start every session blank. A team can pick gRPC in session 1, then quietly build the next feature with REST in session 4, because nobody remembers the decision.

There are two obvious fixes, and both have a catch:

- **Paste the full history into every prompt.** It works, but the cost grows every session.
- **Save everything to a memory store.** It's cheaper, but the memory fills up with junk and outdated facts.

This project keeps a **small, clean memory** instead. After each session it saves only lasting decisions, skips duplicates, replaces decisions that changed, and stops agents from overwriting what the stakeholder said. Then it measures whether that helps.

### Key results

Held-out test set: 12 scenarios, 6 sessions each, 3 runs per mode (144 runs).

| Mode | Sessions with every decision right | Tokens per project | Retrieval precision | Facts stored |
|---|---|---|---|---|
| No memory | 0.0% | 31,123 | n/a | 0 |
| Naive memory (save everything) | 68.9% | 56,177 | 78% | 149 |
| Full history in every prompt | 95.0% | 77,843 | n/a | n/a |
| **Memory pipeline (this project)** | **91.7%** | **55,201** | **96%** | **5** |

<p align="center">
  <img src="docs/figures/session_success.png" alt="Sessions with every decision right: memory pipeline 91.7%, full history 95.0%, naive memory 68.9%, no memory 0%" width="48%">
  &nbsp;
  <img src="docs/figures/cumulative_tokens.png" alt="Cumulative tokens by session: full history reaches 77.8k by session 6, memory pipeline reaches 55.2k" width="48%">
</p>

- **+22.8 points** of session success over naive memory, for about the same tokens
- **29% fewer tokens** than full history over 6 sessions, with accuracy too close for this test to separate
- **23 of 24** changed decisions handled correctly

Confidence intervals, method and limitations: **[docs/EVALUATION.md](docs/EVALUATION.md)**

---

## How it works

```mermaid
flowchart LR
    B["Session brief"] --> R["Recall<br/>search_facts"]
    R --> PM["Product<br/>manager"] --> A["Architect"] --> D["Developer"] --> V["Reviewer"]
    V -.->|corrections| D
    V --> X["Extract<br/>lasting decisions"]
    X --> J{"Compare with<br/>memory"}
    J -->|new| S["Save"]
    J -->|duplicate| K["Skip"]
    J -->|changed by stakeholder| U["Replace old"]
    J -->|contradicted by agent| N["Block"]
    S --> M[("Memory server<br/>MCP + SQLite")]
    U --> M
    M --> R
```

1. **Recall.** Each session starts with one memory search, shared by all four agents.
2. **Build.** The agents plan, design, write a code sketch and review it, wired together with LangGraph.
3. **Extract.** Only lasting decisions are pulled out, each tagged with who said it: the stakeholder or an agent.
4. **Reconcile.** Each decision is compared with similar ones in memory, then saved, skipped, swapped in for the old one, or blocked.

**Why block agents?** During development, one agent's wrong guess got saved as a "decision", and every later session trusted it. Now only the stakeholder can change a recorded decision. More in **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**.

---

## Quick demo (no API key needed)

```bash
git clone https://github.com/Vaibhav100968/memory_agent.git
cd memory_agent
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m scripts.demo
```

The demo runs the real MCP server, embeddings and write pipeline. Only the model's replies are scripted, so it's free and repeatable. The first run downloads a small embedding model.

```
Session 3: An agent quietly drifts to REST
        agent -> The API uses REST.
  saved 0, replaced 0, duplicates skipped 0, agent overwrites blocked 1

What is in memory now:
  [    active] (session 1) The API uses gRPC.
  [superseded] (session 1) The database is PostgreSQL.
  [    active] (session 1) Authentication uses JWT tokens.
  [    active] (session 2) The database is MongoDB.
```

### Run the full agent team

```bash
cp .env.example .env    # add your Anthropic API key
python -m eval.run_eval --set dev --limit 2 --out results/try.jsonl
python -m eval.report results/try.jsonl
```

### Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests run offline. One of them checks the headline numbers above against the logged runs.

---

## Repository structure

```
memory_agent/
├── memory/
│   ├── server.py           # MCP server: search, save, supersede, list
│   ├── store.py            # SQLite facts + embedding search
│   └── client.py           # Sync MCP client used by the agents
├── agents/
│   ├── team.py             # Four agents as a LangGraph graph
│   └── fields.py           # The technology decisions being tracked
├── pipeline/
│   └── write.py            # Extract, dedupe, replace, block
├── eval/
│   ├── scenarios.py        # Multi-session test scenarios
│   ├── run_eval.py         # Runs all four modes, resumable
│   ├── scoring.py          # Rule-based scoring, no LLM judge
│   ├── report.py           # Result tables
│   └── stats.py            # Bootstrap confidence intervals
├── results/                # Raw logs of all 144 test runs
├── docs/                   # Architecture, evaluation, figures
├── examples/               # Stateless call and basic agent loop
├── scripts/                # Demo, figures, secret scan
└── tests/                  # Offline unit tests
```

---

## Documentation

| Doc | What it covers |
|---|---|
| [Architecture](docs/ARCHITECTURE.md) | Memory server, agent team, write pipeline, design decisions |
| [Evaluation](docs/EVALUATION.md) | Method, full results, limitations, how to reproduce |

---

## Built with

Python · Model Context Protocol · LangGraph · Claude · SQLite · FastEmbed

Built by [Vaibhav Gollapalli](https://github.com/Vaibhav100968).
