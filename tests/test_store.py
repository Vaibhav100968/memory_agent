import json
import numpy as np
import pytest
from memory import store as store_mod
from memory.store import FactStore


@pytest.fixture
def store(tmp_path, monkeypatch):
    """Real SQLite store with tiny keyword vectors, so tests need no model download."""
    words = ["database", "api", "auth"]

    def fake_embed(texts):
        v = np.array([[1.0 if w in t.lower() else 0.01 for w in words] for t in texts], dtype=np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)
    monkeypatch.setattr(store_mod, "embed", fake_embed)
    return FactStore(str(tmp_path / "t.db"))


def test_search_returns_closest_fact(store):
    store.save("The database is MySQL", 1)
    store.save("The API is REST", 1)
    assert store.search("database", k=1)[0]["text"] == "The database is MySQL"


def test_superseded_fact_is_hidden_but_kept(store):
    old = store.save("The database is MySQL", 1)
    store.supersede(old, "The database is MongoDB", 2)
    assert [f["text"] for f in store.search("database")] == ["The database is MongoDB"]
    assert [f["status"] for f in store.all()] == ["superseded", "active"]


def test_min_score_filters_unrelated_facts(store):
    store.save("The API is REST", 1)
    assert store.search("database", min_score=0.45) == []
