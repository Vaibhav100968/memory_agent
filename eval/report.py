"""Aggregate a runs JSONL into per-mode metrics (mean, and min-max across repetitions)."""
import json
import sys
from collections import defaultdict

MODES = ["no_memory", "full_context", "naive_memory", "pipeline_memory"]


def load(paths):
    runs = []
    for p in paths:
        with open(p) as f:
            runs += [json.loads(l) for l in f if l.strip()]
    return runs


def unit_metrics(r):
    later = [s for s in r["sessions"] if s["session"] >= 2]
    n_fields = 5 * len(later)
    viol = sum(s["violations"] for s in later)
    tok = sum(d["in"] + d["out"] for d in r["usage"].values())
    agent_tok = r["usage"].get("agent", {"in": 0, "out": 0}); pipe_tok = r["usage"].get("pipeline", {"in": 0, "out": 0})
    ret_n = sum(s["retrieved_n"] for s in later)
    ret_cur = sum(s["retrieved_labels"]["current"] for s in later)
    ret_bad = sum(s["retrieved_labels"]["stale"] + s["retrieved_labels"]["wrong"] for s in later)
    return {
        "violation_rate": viol / n_fields,
        "session_success": sum(s["success"] for s in later) / len(later),
        "scenario_success": float(all(s["success"] for s in later)),
        "architect_violation_rate": sum(s["architect_violations"] for s in later) / n_fields,
        "tokens_total": tok, "tokens_agent": agent_tok["in"] + agent_tok["out"],
        "tokens_pipeline": pipe_tok["in"] + pipe_tok["out"],
        "agent_input_tokens_s4": later[-1]["agent_tokens"]["in"],
        "ret_n": ret_n, "ret_cur": ret_cur, "ret_bad": ret_bad,
        "search_calls": sum(s["search_calls"] for s in later),
        "store_active": r["store_active"], "store_total": r["store_total"],
        "store_clean": r["store_active_labels"]["current"], "store_stale": r["store_active_labels"]["stale"],
        "store_wrong": r["store_active_labels"]["wrong"], "store_junk": r["store_active_labels"]["junk"],
        "conflict_ok": r["conflict_ok"],
    }


def agg(runs):
    """mean of per-rep means (so spread = variation between repetitions)."""
    by_rep = defaultdict(list)
    for r in runs:
        by_rep[r["rep"]].append(unit_metrics(r))
    keys = [k for k in next(iter(by_rep.values()))[0] if k != "conflict_ok"]
    res = {}
    for k in keys:
        rep_means = [sum(u[k] for u in us) / len(us) for us in by_rep.values()]
        res[k] = (sum(rep_means) / len(rep_means), min(rep_means), max(rep_means))
    co = [u["conflict_ok"] for us in by_rep.values() for u in us if u["conflict_ok"] is not None]
    res["conflict_acc"] = (sum(co) / len(co), None, None, len(co)) if co else None
    res["n_scenarios"] = len({r["scenario"] for r in runs}); res["n_reps"] = len(by_rep)
    return res


def fmt(t, pct=False, d=1):
    m, lo, hi = t[0], t[1], t[2]
    f = (lambda x: f"{100*x:.{d}f}%") if pct else (lambda x: f"{x:,.{d}f}")
    return f(m) if lo is None or lo == hi else f"{f(m)} ({f(lo)}-{f(hi)})"


def main(paths):
    runs = load(paths)
    out = {}
    print(f"runs: {len(runs)}; scenarios: {len({r['scenario'] for r in runs})}\n")
    for kind in ["ALL", "stable", "change", "change_noise"]:
        sub = [r for r in runs if kind == "ALL" or r["kind"] == kind]
        print(f"### {kind}")
        print("| mode | field violation rate | session success | scenario success | tokens/scenario (total) | of which pipeline | retrieval precision | stale/wrong retrieved | active facts stored |")
        print("|---|---|---|---|---|---|---|---|---|")
        for m in MODES:
            rs = [r for r in sub if r["mode"] == m]
            if not rs:
                continue
            a = agg(rs); out[(kind, m)] = a
            prec = f"{100*a['ret_cur'][0]/a['ret_n'][0]:.0f}%" if a["ret_n"][0] else "n/a"
            bad = f"{100*a['ret_bad'][0]/a['ret_n'][0]:.0f}%" if a["ret_n"][0] else "n/a"
            print(f"| {m} | {fmt(a['violation_rate'], True)} | {fmt(a['session_success'], True)} | {fmt(a['scenario_success'], True)} "
                  f"| {fmt(a['tokens_total'], d=0)} | {fmt(a['tokens_pipeline'], d=0)} | {prec} | {bad} | {fmt(a['store_active'], d=1) if m.endswith('memory') else '-'} |")
        print()
    print("### conflict handling (change scenarios: new value active AND old value gone)")
    for m in ["naive_memory", "pipeline_memory"]:
        rs = [r for r in runs if r["mode"] == m and r["kind"] != "stable"]
        if rs:
            a = agg(rs)["conflict_acc"]
            print(f"- {m}: {100*a[0]:.0f}% of {a[3]} change-runs")
    print("\n### store hygiene at end (avg per scenario)")
    for m in ["naive_memory", "pipeline_memory"]:
        rs = [r for r in runs if r["mode"] == m]
        if rs:
            a = agg(rs)
            print(f"- {m}: active={a['store_active'][0]:.1f} (current={a['store_clean'][0]:.1f}, stale={a['store_stale'][0]:.1f}, "
                  f"wrong={a['store_wrong'][0]:.1f}, junk={a['store_junk'][0]:.1f}); total incl. superseded={a['store_total'][0]:.1f}")
    print("\n### cumulative tokens (agent + pipeline) through session k, mean per scenario")
    ns = max(len(r["sessions"]) for r in runs)
    print("| mode | " + " | ".join(f"s{k}" for k in range(1, ns + 1)) + " |")
    print("|---|" + "---|" * ns)
    for m in MODES:
        rs = [r for r in runs if r["mode"] == m]
        if not rs:
            continue
        row = []
        for k in range(1, ns + 1):
            tot = [sum(x["agent_tokens"]["in"] + x["agent_tokens"]["out"] + x["pipeline_tokens"]["in"] + x["pipeline_tokens"]["out"]
                       for x in r["sessions"][:k]) for r in rs]
            row.append(f"{sum(tot)/len(tot):,.0f}")
        print(f"| {m} | " + " | ".join(row) + " |")
    print("\n### memory-agent calls: avg memory searches per session (sessions>=2)")
    for m in ["naive_memory", "pipeline_memory"]:
        rs = [r for r in runs if r["mode"] == m]
        if rs:
            v = [x["search_calls"] for r in rs for x in r["sessions"] if x["session"] >= 2]
            print(f"- {m}: {sum(v)/len(v):.1f} search calls/session")


if __name__ == "__main__":
    main(sys.argv[1:])
