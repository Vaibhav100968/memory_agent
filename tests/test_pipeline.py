from types import SimpleNamespace
import pytest
from pipeline.write import naive_write, pipeline_write


class FakeMemory:
    """Records writes. One gRPC decision is already stored as fact 1."""
    def __init__(self, score=0.9):
        self.calls, self.score = [], score

    def call(self, name, **kw):
        if name == "find_similar":
            return [{"id": 1, "text": "The API uses gRPC.", "score": self.score}]
        self.calls.append((name, kw))


class FakeLLM:
    def __init__(self, facts, judgements=()):
        self.replies = [{"facts": facts}, {"judgements": list(judgements)}]

    def create(self, tag, **kw):
        return SimpleNamespace(content=[SimpleNamespace(type="tool_use", input=self.replies.pop(0))])


def write(source, relation, target=1, score=0.9):
    mem = FakeMemory(score)
    llm = FakeLLM([{"text": "The API uses REST.", "source": source}],
                  [{"new_index": 0, "relation": relation, "existing_id": target}])
    return pipeline_write(llm, mem, "", 2), [c[0] for c in mem.calls]


def test_stakeholder_change_replaces_old_decision():
    st, calls = write("stakeholder", "contradicts")
    assert calls == ["supersede_fact"] and st.superseded == 1


def test_agent_cannot_overwrite_a_decision():
    st, calls = write("agent", "contradicts")
    assert calls == [] and st.blocked_agent == 1


@pytest.mark.parametrize("source", ["agent", "stakeholder"])
def test_duplicate_is_skipped(source):
    st, calls = write(source, "duplicate")
    assert calls == [] and st.skipped_duplicate == 1


def test_unknown_target_id_never_supersedes():
    assert write("stakeholder", "contradicts", target=99)[1] == ["save_fact"]


def test_no_similar_fact_saves_without_judging():
    st, calls = write("stakeholder", "contradicts", score=0.1)
    assert calls == ["save_fact"] and st.judge_calls == 0


def test_naive_write_saves_everything():
    mem = FakeMemory()
    naive_write(FakeLLM(["The API uses gRPC.", "Dana likes pizza."]), mem, "", 1)
    assert len(mem.calls) == 2
