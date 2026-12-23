"""Paired bootstrap over scenarios (the independent unit; repetitions are averaged first)."""
import sys
from collections import defaultdict
import numpy as np
from eval.report import load, unit_metrics, MODES


def main(paths):
    per = defaultdict(lambda: defaultdict(list))
    tok = defaultdict(lambda: [0, 0, 0])
    for r in load(paths):
        u = unit_metrics(r)
        u["precision"] = u["ret_cur"] / u["ret_n"] if u["ret_n"] else np.nan
        per[r["mode"]][r["scenario"]].append(u)
        for d in r["usage"].values():
            tok[r["mode"]][0] += d["in"]; tok[r["mode"]][1] += d["out"]
        tok[r["mode"]][2] += 1
    ids = sorted(per[MODES[0]])
    idx = np.random.default_rng(0).integers(0, len(ids), (10000, len(ids)))
    vec = lambda m, k: np.array([np.mean([u[k] for u in per[m][i]]) for i in ids])
    ci = lambda x: f"[{np.percentile(x, 2.5):.3f}, {np.percentile(x, 97.5):.3f}]"
    print(f"{len(ids)} scenarios, 95% bootstrap CIs")
    for k in ("session_success", "scenario_success", "violation_rate"):
        for m in MODES:
            v = vec(m, k)
            print(f"  {k:17} {m:16} {v.mean():.3f} {ci(v[idx].mean(1))}")
    p = "pipeline_memory"
    for other in ("naive_memory", "full_context"):
        d = vec(p, "session_success") - vec(other, "session_success")
        print(f"  session_success difference, pipeline - {other}: {d.mean():+.3f} {ci(d[idx].mean(1))}")
        a, b = vec(p, "tokens_total"), vec(other, "tokens_total")
        print(f"  token change vs {other}: {a.mean()/b.mean()-1:+.3f} {ci(a[idx].mean(1)/b[idx].mean(1)-1)}")
    print(f"  precision naive {vec('naive_memory','precision').mean():.3f} -> pipeline {vec(p,'precision').mean():.3f}")
    for m in MODES:
        i, o, n = tok[m]
        print(f"  {m}: input {i/n:,.0f} output {o/n:,.0f} per scenario ({n} runs)")


if __name__ == "__main__":
    main(sys.argv[1:])
