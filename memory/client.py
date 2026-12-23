"""Synchronous wrapper around an MCP client session, so normal (non-async) agent code
can talk to the memory server. Each instance spawns its own server subprocess + DB."""
import asyncio
import json
import os
import sys
import threading
from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class MemoryClient:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self._thread.start()
        self._stop = None
        self.tool_calls = 0
        self._run(self._connect())

    def _run(self, coro):
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout=300)

    async def _connect(self):
        params = StdioServerParameters(
            command=sys.executable, args=["-m", "memory.server"], cwd=ROOT,
            env={**os.environ, "MEMORY_DB": self.db_path, "PYTHONPATH": ROOT})
        self._stop = asyncio.Event()
        ready = asyncio.Event()

        async def holder():
            async with stdio_client(params) as (r, w):
                async with ClientSession(r, w) as s:
                    await s.initialize()
                    self.session = s
                    ready.set()
                    await self._stop.wait()
        self._task = asyncio.create_task(holder())
        await ready.wait()

    async def _call(self, name, args):
        res = await self.session.call_tool(name, args)
        return res.content[0].text

    def call(self, name: str, **args):
        self.tool_calls += 1
        return json.loads(self._run(self._call(name, args)))

    def tool_specs(self, names=("search_facts",)):
        """Tool definitions in the Anthropic API format, built from what the server advertises."""
        tools = self._run(self.session.list_tools()).tools
        return [{"name": t.name, "description": t.description, "input_schema": t.input_schema}
                for t in tools if t.name in names]

    def close(self):
        async def stop():
            self._stop.set()
            await self._task
        try:
            self._run(stop())
        finally:
            self.loop.call_soon_threadsafe(self.loop.stop)
