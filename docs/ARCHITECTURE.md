# Architecture

## Memory server

`memory/server.py` is an MCP server that runs over stdio, so any MCP client can use it, not only these agents.

| Tool | What it does |
|---|---|
| `search_facts` | Takes a list of queries and returns the best matching active facts, without repeats |
| `save_fact` | Saves one fact with its session number |
| `find_similar` | Returns the closest active facts, used by the write pipeline |
| `supersede_fact` | Retires an old fact and saves its replacement |
| `list_facts` | Lists everything, optionally including retired facts |

Facts live in SQLite with a 384-dimension embedding from `bge-small-en-v1.5`, which runs locally. Search is cosine similarity over all active facts. That's plenty for a store this small; a large one would need an index such as HNSW.

## Agent team

`agents/team.py` is a LangGraph graph: recall, product manager, architect, developer, reviewer. If the reviewer corrects the design, the developer gets one more pass.

Each agent answers through a structured tool. The architect picks from fixed options per technology area, which is what makes rule-based scoring possible.

## Write pipeline

`pipeline/write.py` runs after each session:

1. **Extract** lasting decisions, one technology area each, tagged `stakeholder` or `agent`.
2. **Find similar** active facts through the MCP server.
3. **Judge** all of them in one model call: duplicate, contradicts, or unrelated.
4. **Act** on the result:

| Result | From the stakeholder | From an agent |
|---|---|---|
| Unrelated | Save | Save |
| Duplicate | Skip | Skip |
| Contradicts | Replace the old fact | **Block** |

Retired facts stay in the database for history but are never returned by search.

## Design decisions

| Decision | Why |
|---|---|
| One shared recall per session | Letting each agent run its own searches took far more model calls |
| One judge call per session | Judging facts one at a time mostly returned "duplicate" and wasted tokens |
| One technology per fact | Facts like "gRPC, replacing REST" mention both options and confuse retrieval |
| Stakeholder authority | Without it, one wrong guess by an agent misled every later session |
| Retire instead of delete | Keeps a history of what changed and when |
