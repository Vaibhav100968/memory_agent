"""Thin wrapper around the Anthropic client that counts tokens per category (agent vs pipeline)."""
import os
import threading
import anthropic
from dotenv import load_dotenv

load_dotenv()
MODEL = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")
_client = anthropic.Anthropic(max_retries=6)


class Usage:
    def __init__(self):
        self._lock = threading.Lock()
        self.by_tag = {}

    def add(self, tag, tin, tout):
        with self._lock:
            d = self.by_tag.setdefault(tag, {"in": 0, "out": 0, "calls": 0})
            d["in"] += tin
            d["out"] += tout
            d["calls"] += 1

    def total(self):
        return {"in": sum(d["in"] for d in self.by_tag.values()),
                "out": sum(d["out"] for d in self.by_tag.values()),
                "calls": sum(d["calls"] for d in self.by_tag.values())}


class LLM:
    def __init__(self, usage: Usage):
        self.usage = usage

    def create(self, tag: str, **kw):
        resp = _client.messages.create(model=MODEL, **kw)
        self.usage.add(tag, resp.usage.input_tokens, resp.usage.output_tokens)
        return resp
