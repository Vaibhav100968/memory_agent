# Evaluation

## Method

- **Scenarios.** Each one is a project over 6 sessions. Session 1 states five technology decisions. Later sessions ask for new features without repeating them. Two thirds of the scenarios change one decision in session 2, and half of those also add rejected suggestions and reminders as noise.
- **Split.** 8 dev scenarios for tuning, 12 test scenarios for the final numbers. The code was committed (`9bc02aa`) before the test run.
- **Runs.** 4 modes x 12 scenarios x 3 repetitions = 144 runs on `claude-haiku-5-5`. Two hit API rate limits and were rerun on the same code.
- **Scoring.** No LLM judge. A decision matches the ground truth or it doesn't. Stored facts are labelled with keyword rules. Scores cover sessions 2 to 6.
- **Confidence intervals.** 95% bootstrap over the 12 scenarios, not over individual runs.

| Mode | What the agents see |
|---|---|
| No memory | Only the current brief |
| Full history | The record of every earlier session, in every prompt |
| Naive memory | Memory server, with every extracted fact saved as is |
| Memory pipeline | Memory server, with filtering, dedupe, replacement and blocking |

## Results

| Mode | Session success (95% CI) | All sessions right | Decisions broken | Tokens per project |
|---|---|---|---|---|
| No memory | 0.0% | 0.0% | 64.2% | 31,123 |
| Naive memory | 68.9% (51.7 to 85.0) | 52.8% | 6.8% | 56,177 |
| Full history | 95.0% (88.3 to 100) | 91.7% | 1.0% | 77,843 |
| **Memory pipeline** | **91.7%** (83.9 to 98.9) | **83.3%** | **1.7%** | **55,201** |

- **Pipeline vs naive memory:** +22.8 points of session success (95% CI +8.3 to +39.5).
- **Pipeline vs full history:** 29% fewer tokens (95% CI 25% to 33%). Success was 3.3 points lower (95% CI -11.7 to +3.9), so this test can't tell them apart on accuracy.
- **Changed decisions:** 23 of 24 runs ended with the new decision active and the old one retired.
- **Agent overwrites blocked:** 12 across the test runs.

### Cumulative tokens by session

| Mode | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| Full history | 5,341 | 14,033 | 25,063 | 39,473 | 56,874 | 77,843 |
| Memory pipeline | 8,251 | 18,262 | 27,557 | 36,825 | 45,972 | 55,201 |

Memory costs more for the first three sessions and is ahead from session 4.

### Where the pipeline still fails

15 of 180 scored sessions had a wrong decision:

- **10 sessions:** the right decision was in memory, but an agent switched to REST anyway.
- **5 sessions, all in one run:** the reviewer undid a change the stakeholder had just made, and the pipeline never recorded it. Extracting from the brief first would probably fix this.

## Limitations

- The scenarios are synthetic and cover five technology choices, so the results don't show how it does on real codebases.
- Recall searches for those same five areas. An open-ended project would need the agents to work out what to look up.
- No memory scores 0% partly by design, since the information isn't available to it. Naive memory and full history are the meaningful comparisons.
- Token counts treat input and output the same and don't use prompt caching, which would make full history cheaper.
- Only one model was tested.

## Reproduce

From the logged runs, with no API calls:

```bash
python -m eval.report results/test_*.jsonl
python -m eval.stats results/test_*.jsonl
python -m scripts.make_figures
```

From scratch, which makes thousands of API calls:

```bash
python -m eval.run_eval --set test --reps 3 --out results/my_run.jsonl
```

The test set has now been used. Any further tuning needs new scenarios (change the seed in `eval/scenarios.py`) before reporting new numbers.

## Related work

- [Zep / Graphiti](https://arxiv.org/abs/2501.13956v1): invalidates outdated facts in a temporal knowledge graph
- [Engram](https://github.com/keggan-std/Engram): decision memory for coding agents over MCP
- [LongMemEval](https://arxiv.org/abs/2410.10813v2): public benchmark for long-term memory, and a natural next test here
