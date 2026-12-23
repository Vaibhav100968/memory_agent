"""Memory MCP server. Any MCP client (our agents, Claude Desktop, Cursor...) can use it.

Run:  MEMORY_DB=path.db python -m memory.server     (speaks MCP over stdio)
"""
import json
import os
from mcp.server.mcpserver import MCPServer
from memory.store import FactStore

mcp = MCPServer("core-memory")
store = FactStore(os.environ.get("MEMORY_DB", "memory.db"))


@mcp.tool()
def search_facts(queries: list[str], k: int = 4, min_score: float = 0.45) -> str:
    """Search saved project facts by meaning with ONE or MORE short queries (e.g. ['database', 'authentication']).
    Returns the deduplicated union of the best matches. Only CURRENT (non-superseded) facts are returned."""
    best = {}
    for q in queries:
        for hit in store.search(q, k=k, min_score=min_score):
            if hit["id"] not in best or hit["score"] > best[hit["id"]]["score"]:
                best[hit["id"]] = hit
    return json.dumps(sorted(best.values(), key=lambda h: -h["score"]))


@mcp.tool()
def save_fact(text: str, session: int = 0) -> str:
    """Save one fact. Returns its id."""
    return json.dumps({"id": store.save(text, session)})


@mcp.tool()
def find_similar(text: str, k: int = 3) -> str:
    """Nearest ACTIVE facts to `text` (used by the write pipeline to dedupe/detect conflicts)."""
    return json.dumps(store.search(text, k=k, min_score=0.0))


@mcp.tool()
def supersede_fact(old_id: int, new_text: str, session: int = 0) -> str:
    """Mark fact `old_id` as no longer true and save `new_text` as its replacement."""
    return json.dumps({"id": store.supersede(old_id, new_text, session)})


@mcp.tool()
def list_facts(include_superseded: bool = False) -> str:
    """List every stored fact."""
    return json.dumps(store.all(include_superseded))


if __name__ == "__main__":
    mcp.run(transport="stdio")
