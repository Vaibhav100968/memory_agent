# Project status (handoff notes)

**Goal:** 4-agent AI dev team (PM, architect, developer, reviewer) that stays consistent across sessions via a
shared memory MCP server. Measure with vs without memory. Every resume number must come from `eval/` output.

## Built so far
- `memory/`: SQLite + local embeddings (fastembed bge-small), MCP server (`search_facts`, `save_fact`, `find_similar`, `supersede_fact`, `list_facts`), sync MCP client.
- `agents/`: LangGraph team (recall -> pm -> architect -> developer -> reviewer, reviewer can send work back to developer). One shared memory recall per session over MCP.
- `pipeline/write.py`: naive write (baseline) vs pipeline write (strict extract, embedding neighbours, batched LLM judge: duplicate / contradicts / unrelated, supersede).
- `eval/`: scenario generator (20 scenarios, 6 sessions, 8 dev + 12 test), deterministic scorer, resumable runner, report.
- Four modes: no_memory, full_context (prompt-passing baseline), naive_memory, pipeline_memory.

## Pilot findings so far (dev set only, NOT final numbers)
- no_memory breaks most decisions; full_context and pipeline_memory get ~100%; naive_memory fails some change-of-mind cases.
- Agent-driven search cost ~2x model calls, so switched to one shared recall per session.
- Memory is NOT cheaper than full_context at 4 sessions; the crossover is a horizon effect. Report the cumulative token curve honestly.
- Extractor wrote facts mentioning the old value ("supersedes REST"); tightened prompt (one technology per fact, never mention replaced/rejected options).

## Next
1. Check the pilot (`results/pilot.jsonl`, `python -m eval.report results/pilot.jsonl`), tune on DEV set only.
2. One final run on the TEST set, 3 reps: `python -m eval.run_eval --set test --reps 3 --out results/final_test.jsonl`.
3. Fill resume bullets from `eval.report` output only; write README with limitations.
4. Teaching phase: user wants to build first, then learn it phase by phase afterwards.

Run: `python -m eval.run_eval --set dev --limit 3 --out results/x.jsonl` then `python -m eval.report results/x.jsonl`.
Before every push: `./scripts/scan_secrets.sh`. API key lives only in `.env` (git-ignored).
