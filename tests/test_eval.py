import glob
import os
import pytest
from agents.fields import FIELDS
from eval.report import load, unit_metrics
from eval.scenarios import make_scenarios
from eval.scoring import conflict_ok, design_score, label_fact

TRUTH = {"database": "mongodb", "api_style": "rest", "auth": "jwt", "web_framework": "flask", "test_framework": "pytest"}
EVER = {f: {v} for f, v in TRUTH.items()} | {"database": {"mysql", "mongodb"}}
RESULTS = glob.glob(os.path.join(os.path.dirname(__file__), "..", "results", "test_*.jsonl"))


def test_scenarios_are_deterministic_and_split():
    a = make_scenarios()
    assert a == make_scenarios()
    assert [s["set"] for s in a].count("dev") == 8 and [s["set"] for s in a].count("test") == 12


def test_change_applies_from_session_two():
    s = next(s for s in make_scenarios() if s["change"])
    f = s["change"]["field"]
    assert s["truths"][0][f] == s["change"]["old"]
    assert all(t[f] == s["change"]["new"] for t in s["truths"][1:])


def test_design_score():
    assert design_score(TRUTH, TRUTH)["success"]
    assert design_score({**TRUTH, "api_style": "grpc"}, TRUTH)["wrong_fields"] == ["api_style"]


@pytest.mark.parametrize("text,label", [
    ("The database is MongoDB.", "current"), ("The database is MySQL.", "stale"),
    ("We moved from MySQL to MongoDB.", "stale"), ("The API uses gRPC.", "wrong"),
    ("The demo is on Friday.", "junk")])
def test_label_fact(text, label):
    assert label_fact(text, TRUTH, EVER) == label


def test_conflict_ok_needs_new_active_and_old_gone():
    sc = {"change": {"old": "mysql", "new": "mongodb"}}
    old, new = {"text": "Database: MySQL", "status": "active"}, {"text": "Database: MongoDB", "status": "active"}
    assert conflict_ok(sc, [{**old, "status": "superseded"}, new])
    assert not conflict_ok(sc, [old, new])


def test_readme_numbers_match_the_logged_runs():
    runs = load(RESULTS)
    assert len(runs) == 144
    mean = lambda m, k: sum(unit_metrics(r)[k] for r in runs if r["mode"] == m) / 36
    assert round(100 * mean("pipeline_memory", "session_success"), 1) == 91.7
    assert round(100 * mean("naive_memory", "session_success"), 1) == 68.9
    assert round(100 * mean("full_context", "session_success"), 1) == 95.0
    assert round(1 - mean("pipeline_memory", "tokens_total") / mean("full_context", "tokens_total"), 2) == 0.29
