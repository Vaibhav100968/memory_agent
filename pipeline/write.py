"""Write side of memory: turn a finished session into clean stored facts.

naive_write    : extract every fact mentioned, save them all as-is (baseline).
pipeline_write : extract only durable decisions, then for each one
                 1) look up similar ACTIVE facts (embedding search through the MCP server)
                 2) if something similar exists, ask an LLM judge: duplicate / contradicts / unrelated
                 3) duplicate -> skip, contradicts -> supersede the old fact, unrelated -> save
"""
from dataclasses import dataclass, field

SIM_THRESHOLD = 0.60   # only judge neighbours at least this similar (tuned on the dev set)

FACTS_TOOL = {
    "name": "submit_facts", "description": "Submit the extracted facts.",
    "input_schema": {"type": "object", "properties": {"facts": {"type": "array", "items": {"type": "string"}}},
                     "required": ["facts"]},
}
JUDGE_TOOL = {
    "name": "submit_judgements", "description": "Say how each NEW fact relates to its EXISTING facts.",
    "input_schema": {"type": "object", "properties": {"judgements": {"type": "array", "items": {
        "type": "object", "properties": {
            "new_index": {"type": "integer"},
            "relation": {"type": "string", "enum": ["duplicate", "contradicts", "unrelated"]},
            "existing_id": {"type": "integer", "description": "id of the existing fact it duplicates/contradicts"}},
        "required": ["new_index", "relation"]}}}, "required": ["judgements"]},
}

LAX_PROMPT = ("List every fact stated in this session record as short standalone sentences "
              "(technology choices, people, dates, budgets, anything).")
STRICT_PROMPT = (
    "Extract ONLY durable project decisions that should still be true in future sessions: the technology the "
    "team uses for the database, API style, authentication, web framework, and testing. "
    "Rules: (1) one short sentence per decision, about exactly ONE technology area, naming only the CURRENT technology; "
    "(2) NEVER mention replaced, previous, rejected or ruled-out options, not even to say they are not used; "
    "(3) if a decision was changed this session, state only the new decision; "
    "(4) skip chatter, personal details, schedules, budgets, hypotheticals and task-specific details.")
JUDGE_PROMPT = (
    "You maintain a project's decision memory. For each NEW fact, compare it with the EXISTING facts listed under it.\n"
    "- duplicate: says the same thing as an existing fact (same technology for the same area)\n"
    "- contradicts: same area but a DIFFERENT choice than an existing fact (give that fact's id)\n"
    "- unrelated: about a different area than every existing fact")


def _extract(llm, transcript: str, strict: bool) -> list[str]:
    resp = llm.create("pipeline", system=STRICT_PROMPT if strict else LAX_PROMPT,
                      messages=[{"role": "user", "content": transcript}], tools=[FACTS_TOOL],
                      tool_choice={"type": "tool", "name": "submit_facts"}, max_tokens=700)
    for b in resp.content:
        if b.type == "tool_use":
            return [f.strip() for f in b.input.get("facts", []) if f.strip()]
    return []


@dataclass
class WriteStats:
    extracted: int = 0
    saved: int = 0
    skipped_duplicate: int = 0
    superseded: int = 0
    judge_calls: int = 0
    notes: list = field(default_factory=list)


def naive_write(llm, memory, transcript: str, session: int) -> WriteStats:
    st = WriteStats()
    for text in _extract(llm, transcript, strict=False):
        st.extracted += 1
        memory.call("save_fact", text=text, session=session)
        st.saved += 1
    return st


def pipeline_write(llm, memory, transcript: str, session: int) -> WriteStats:
    st = WriteStats()
    facts = _extract(llm, transcript, strict=True)
    st.extracted = len(facts)
    pending, blocks = {}, []            # facts with similar neighbours go to ONE batched judge call
    for i, text in enumerate(facts):
        neighbours = [n for n in memory.call("find_similar", text=text, k=3) if n["score"] >= SIM_THRESHOLD]
        if not neighbours:
            memory.call("save_fact", text=text, session=session)
            st.saved += 1
        else:
            pending[i] = (text, {n["id"] for n in neighbours})
            blocks.append(f"NEW #{i}: {text}\n" + "\n".join(f"  EXISTING [id {n['id']}]: {n['text']}" for n in neighbours))
    if not pending:
        return st
    st.judge_calls = 1
    resp = llm.create("pipeline", system=JUDGE_PROMPT, messages=[{"role": "user", "content": "\n\n".join(blocks)}],
                      tools=[JUDGE_TOOL], tool_choice={"type": "tool", "name": "submit_judgements"}, max_tokens=600)
    got = {}
    for b in resp.content:
        if b.type == "tool_use":
            for j in b.input.get("judgements", []):
                got[j.get("new_index")] = j
    for i, (text, valid_ids) in pending.items():
        j = got.get(i, {"relation": "unrelated"})
        rel, target = j.get("relation"), j.get("existing_id")
        if rel == "duplicate":
            st.skipped_duplicate += 1
        elif rel == "contradicts" and target in valid_ids:
            memory.call("supersede_fact", old_id=target, new_text=text, session=session)
            st.superseded += 1
        else:
            memory.call("save_fact", text=text, session=session)
            st.saved += 1
    return st
