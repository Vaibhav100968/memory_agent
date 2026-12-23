"""Run scenarios in four modes and log everything to a JSONL file (resumable).

modes:
  no_memory        each session starts blank (only the current brief)
  full_context     prompt-passing baseline: all earlier sessions' transcripts are pasted into every agent prompt
  naive_memory     MCP memory, write everything extracted as-is, no dedupe/supersede
  pipeline_memory  MCP memory + extraction filter + dedupe + supersede-on-conflict
"""
import argparse
import json
import os
import tempfile
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed

from common.llm import LLM, Usage
from agents.team import Runtime, run_session
from memory.client import MemoryClient
from pipeline.write import naive_write, pipeline_write
from eval.scenarios import make_scenarios
from eval.scoring import design_score, ever_true, label_all, conflict_ok

MODES = ["no_memory", "full_context", "naive_memory", "pipeline_memory"]
_lock = threading.Lock()


def run_unit(sc, mode, rep):
    usage = Usage()
    llm = LLM(usage)
    mem = None
    tmp = tempfile.mkdtemp()
    if mode in ("naive_memory", "pipeline_memory"):
        mem = MemoryClient(os.path.join(tmp, "mem.db"))
    rt = Runtime(llm, mode, mem)
    history, sessions = "", []
    try:
        for s, (brief, truth) in enumerate(zip(sc["briefs"], sc["truths"]), 1):
            rt.retrieved, rt.search_calls = [], 0
            before = usage.total()
            res = run_session(rt, brief, history if mode == "full_context" else "")
            mid = usage.total()
            sc_ = design_score(res["final_design"], truth)
            arch = design_score(res["architect_design"], truth)
            rec = {"session": s, "final_design": res["final_design"], "truth": truth,
                   "violations": sc_["violations"], "wrong_fields": sc_["wrong_fields"], "success": sc_["success"],
                   "architect_violations": arch["violations"], "search_calls": rt.search_calls,
                   "retrieved_n": len(rt.retrieved),
                   "retrieved_labels": label_all(rt.retrieved, truth, ever_true(sc, s)),
                   "agent_tokens": {"in": mid["in"] - before["in"], "out": mid["out"] - before["out"]}}
            w = None
            if mode == "naive_memory":
                w = naive_write(llm, mem, res["transcript"], s)
            elif mode == "pipeline_memory":
                w = pipeline_write(llm, mem, res["transcript"], s)
            after = usage.total()
            rec["pipeline_tokens"] = {"in": after["in"] - mid["in"], "out": after["out"] - mid["out"]}
            if w:
                rec["write"] = {k: getattr(w, k) for k in ("extracted", "saved", "skipped_duplicate", "superseded", "blocked_agent", "judge_calls")}
            sessions.append(rec)
            history += f"\n=== SESSION {s} ===\n{res['transcript']}\n"
        store = mem.call("list_facts", include_superseded=True) if mem else []
        final_truth = sc["truths"][-1]
        active = [f for f in store if f["status"] == "active"]
        out = {"key": f"{sc['id']}|{mode}|{rep}", "scenario": sc["id"], "set": sc["set"], "kind": sc["kind"],
               "mode": mode, "rep": rep, "sessions": sessions, "usage": usage.by_tag,
               "store_total": len(store), "store_active": len(active),
               "store_active_labels": label_all(active, final_truth, ever_true(sc, len(sc["briefs"]))),
               "conflict_ok": conflict_ok(sc, store) if mem else None,
               "store": store}
        return out
    finally:
        if mem:
            mem.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="dev", choices=["dev", "test", "all"])
    ap.add_argument("--modes", default=",".join(MODES))
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0, help="only first N scenarios of the set")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    scs = [s for s in make_scenarios() if a.set == "all" or s["set"] == a.set]
    if a.limit:
        scs = scs[:a.limit]
    done = set()
    if os.path.exists(a.out):
        with open(a.out) as f:
            done = {json.loads(l)["key"] for l in f if l.strip()}
    units = [(sc, m, r) for r in range(a.reps) for sc in scs for m in a.modes.split(",")
             if f"{sc['id']}|{m}|{r}" not in done]
    print(f"{len(units)} units to run ({len(done)} already done)", flush=True)
    n = 0
    with ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(run_unit, *u): u for u in units}
        for fut in as_completed(futs):
            sc, m, r = futs[fut]
            try:
                res = fut.result()
                with _lock, open(a.out, "a") as f:
                    f.write(json.dumps(res) + "\n")
                n += 1
                print(f"[{n}/{len(units)}] {sc['id']} {m} rep{r} ok", flush=True)
            except Exception:
                print(f"[FAIL] {sc['id']} {m} rep{r}\n{traceback.format_exc()[-600:]}", flush=True)


if __name__ == "__main__":
    main()
