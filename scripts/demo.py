"""See the memory in action without an API key.   python -m scripts.demo

The MCP server, embeddings, search and write pipeline are the real ones.
Only the two LLM steps (extract, judge) are scripted, so the demo is free and repeatable.
"""
import os
import tempfile
from types import SimpleNamespace
from memory.client import MemoryClient
from pipeline.write import pipeline_write

SESSIONS = [
    ("Stakeholder picks the stack",
     [("The API uses gRPC.", "stakeholder"), ("The database is PostgreSQL.", "stakeholder"),
      ("Authentication uses JWT tokens.", "stakeholder")], {}),
    ("Stakeholder changes their mind, and repeats an old decision",
     [("The database is MongoDB.", "stakeholder"), ("The API style is gRPC.", "stakeholder")],
     {0: ("contradicts", "PostgreSQL"), 1: ("duplicate", "gRPC")}),
    ("An agent quietly drifts to REST",
     [("The API uses REST.", "agent")], {0: ("contradicts", "gRPC")}),
]


class ScriptedLLM:
    """Stands in for the model: returns the prepared extraction, then the prepared judgements."""
    def __init__(self, facts, verdicts, memory):
        self.facts, self.verdicts, self.memory = facts, verdicts, memory

    def create(self, tag, tools, **kw):
        if tools[0]["name"] == "submit_facts":
            data = {"facts": [{"text": t, "source": s} for t, s in self.facts]}
        else:
            stored = self.memory.call("list_facts")
            find = lambda word: next(f["id"] for f in stored if word in f["text"])
            data = {"judgements": [{"new_index": i, "relation": rel, "existing_id": find(word)}
                                   for i, (rel, word) in self.verdicts.items()]}
        return SimpleNamespace(content=[SimpleNamespace(type="tool_use", input=data)])


def main():
    memory = MemoryClient(os.path.join(tempfile.mkdtemp(), "demo.db"))
    try:
        for n, (title, facts, verdicts) in enumerate(SESSIONS, 1):
            st = pipeline_write(ScriptedLLM(facts, verdicts, memory), memory, "", n)
            print(f"\nSession {n}: {title}")
            for text, source in facts:
                print(f"  {source:>11} -> {text}")
            print(f"  saved {st.saved}, replaced {st.superseded}, duplicates skipped {st.skipped_duplicate}, "
                  f"agent overwrites blocked {st.blocked_agent}")
        print("\nWhat is in memory now:")
        for f in memory.call("list_facts", include_superseded=True):
            print(f"  [{f['status']:>10}] (session {f['session']}) {f['text']}")
        print("\nSearch 'where do we store data?':")
        print("  ", memory.call("search_facts", queries=["where do we store data?"], k=1)[0]["text"])
    finally:
        memory.close()


if __name__ == "__main__":
    main()
