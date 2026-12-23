"""Deterministic scoring. No LLM judge: the architect/reviewer output enum fields, so a decision is
either equal to the ground truth or it is not. Retrieved/stored facts are labelled with keyword regexes."""
from agents.fields import FIELDS, mentioned_values


def design_score(final_design: dict, truth: dict) -> dict:
    wrong = [f for f in FIELDS if final_design.get(f) != truth[f]]
    return {"violations": len(wrong), "wrong_fields": wrong, "success": not wrong}


def ever_true(scenario, upto_session: int) -> dict:
    ev = {f: set() for f in FIELDS}
    for t in scenario["truths"][:upto_session]:
        for f, v in t.items():
            ev[f].add(v)
    return ev


def label_fact(text: str, truth: dict, ev: dict) -> str:
    """current | stale | wrong | junk, relative to the truth at that session."""
    m = mentioned_values(text)
    if not m:
        return "junk"
    labels = []
    for f, vals in m.items():
        if vals == {truth[f]}:
            labels.append("current")
        elif truth[f] in vals or vals & ev[f]:
            labels.append("stale")
        else:
            labels.append("wrong")
    if all(l == "current" for l in labels):
        return "current"
    return "wrong" if "wrong" in labels else "stale"


def label_all(facts: list[dict], truth: dict, ev: dict) -> dict:
    counts = {"current": 0, "stale": 0, "wrong": 0, "junk": 0}
    for f in facts:
        counts[label_fact(f["text"], truth, ev)] += 1
    return counts


def conflict_ok(scenario, store_facts: list[dict]) -> bool | None:
    """After a change-of-mind: is the NEW value an active fact and the OLD value absent from active facts?"""
    ch = scenario["change"]
    if not ch:
        return None
    from agents.fields import PATTERNS
    import re
    new_p, old_p = PATTERNS[ch["new"]], PATTERNS[ch["old"]]
    active = [f["text"].lower() for f in store_facts if f["status"] == "active"]
    return any(re.search(new_p, t) for t in active) and not any(re.search(old_p, t) for t in active)
