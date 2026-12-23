# memory-agent

A 4-agent AI dev team that remembers its engineering decisions across sessions through a shared memory server (MCP), plus an eval that measures whether the memory actually helps.

**The problem.** In session 1 the team picks gRPC. In session 4 someone asks for a new feature, and the agents, which start blank every session, quietly build it with REST. Pasting the full history into every prompt fixes that, but the cost grows every session. Saving everything to a memory store is cheaper, but it fills up with junk and outdated facts.

**The approach.** Keep a small, clean memory: extract only durable decisions, drop duplicates, replace decisions that changed, and never let an agent's own guess overwrite what the stakeholder said.

## Results

Held-out test set: 12 scenarios, 6 sessions each, 3 runs per mode (144 runs), `claude-haiku-5-5`. Scores cover sessions 2 to 6.

| Mode | Sessions with every decision right | Decisions broken | Tokens per project | Retrieval precision | Facts stored |
|---|---|---|---|---|---|
| No memory | 0.0% | 64.2% | 31,123 | n/a | 0 |
| Full history in every prompt | 95.0% | 1.0% | 77,843 | n/a | n/a |
| Naive memory (save everything) | 68.9% | 6.8% | 56,177 | 78% | 149.3 |
| **Memory pipeline** | **91.7%** | **1.7%** | **55,201** | **96%** | **5.3** |

- **Against naive memory:** +22.8 points of session success (95% CI +8.3 to +39.5) for about the same tokens.
- **Against full history:** 29% fewer total tokens (95% CI 25% to 33%), counting the pipeline's own LLM calls. Accuracy was 3.3 points lower, and the CI (-11.7 to +3.9) includes zero, so this test can't tell the two apart.
- **Changed decisions:** the pipeline ended with the new decision active and the old one retired in 23 of 24 runs.

Token savings depend on project length. Cumulative tokens through each session:

| Mode | s1 | s2 | s3 | s4 | s5 | s6 |
|---|---|---|---|---|---|---|
| Full history | 5,341 | 14,033 | 25,063 | 39,473 | 56,874 | 77,843 |
| Memory pipeline | 8,251 | 18,262 | 27,557 | 36,825 | 45,972 | 55,201 |

Memory costs **more** for the first three sessions and breaks even in session 4.

## How it works

```
session brief
     |
  recall ---- search_facts (MCP) ----> memory server (SQLite + local embeddings)
     |                                        ^
    PM -> architect -> developer -> reviewer  | save_fact / supersede_fact (MCP)
                          ^------------|      |
     |                    (corrections)       |
  write pipeline: extract -> find similar -> judge -> skip / save / supersede / block
```

- `memory/`: MCP server and client. Facts live in SQLite with `bge-small-en-v1.5` embeddings, searched by cosine similarity.
- `agents/`: the team as a LangGraph graph. Memory is recalled once per session and shared by all four agents. An early version let each agent search for itself, which cost far more model calls.
- `pipeline/`: the write side. Superseded facts are kept for history but never returned.
- `eval/`: scenario generator, scorer, resumable runner, report, and bootstrap confidence intervals.

**Source authority.** During development, one wrong guess by an agent got saved as a "decision" and misled every later session. The extractor now tags each fact as coming from the stakeholder or an agent, and agent-sourced contradictions are refused. This blocked 12 bad writes in the test runs.

## How it was measured

- Scenarios are split into 8 dev and 12 test. Prompts and thresholds were tuned on dev only, and the code was committed (`9bc02aa`) before the test run.
- Scoring uses no LLM. Agents pick from fixed options, so a decision either matches the ground truth or it doesn't. Stored facts are labelled with keyword rules.
- Two of the 144 runs hit API rate limits and were rerun on the same code.
- Confidence intervals resample the 12 scenarios, not individual runs.

## Limitations

- The scenarios are synthetic and written for this project. They cover five technology choices, so these results don't show how it does on real codebases.
- The recall step searches for those same five areas. An open-ended project would need the agents to work out what to look up.
- "No memory" scores 0% partly by design, since the needed information isn't available to it. Naive memory and full history are the meaningful comparisons.
- Token counts treat input and output the same and don't use prompt caching, which would make the full-history baseline cheaper.
- Most of the pipeline's remaining errors happened with the right fact in the prompt: an agent switched to REST anyway.
- The one missed change came from the reviewer undoing a change the stakeholder had just made, after which the pipeline never recorded it. Extracting from the brief first would probably fix this.
- Only one model was tested.

## Run it

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env    # then add your API key
.venv/bin/python -m eval.run_eval --set dev --limit 2 --out results/try.jsonl
.venv/bin/python -m eval.report results/try.jsonl
```

Reproduce the tables from the logged runs, with no API calls:

```bash
.venv/bin/python -m eval.report results/test_*.jsonl
.venv/bin/python -m eval.stats results/test_*.jsonl
```

## Related work

[Zep/Graphiti](https://arxiv.org/abs/2501.13956v1) invalidates outdated facts in a temporal knowledge graph. [Engram](https://github.com/keggan-std/Engram) gives coding agents decision memory over MCP. [LongMemEval](https://arxiv.org/abs/2410.10813v2) is a public benchmark for long-term memory and a natural next test for this system.
