"""The 4-agent dev team (PM, architect, developer, reviewer) wired up as a LangGraph.

Why LangGraph: it lets us declare the team as a graph (nodes = agents, edges = who goes next,
conditional edge = reviewer can send work back) instead of hand-writing control flow.
"""
import json
from typing import TypedDict
from langgraph.graph import StateGraph, END
from agents.fields import FIELDS

MEMORY_NOTE = (
    "\n\nThe PROJECT MEMORY section lists the team's recorded decisions from earlier sessions "
    "(each shows the session number it came from). If two facts conflict, trust the one from the later session.")
HISTORY_NOTE = (
    "\n\nThe PROJECT HISTORY section contains the full record of earlier sessions. "
    "If statements conflict, trust the most recent one.")
BRIEF_NOTE = "\n\nOnly the current stakeholder brief is available to you."

RECALL_QUERIES = ["database", "API style", "authentication", "web framework", "testing framework"]

DESIGN_TOOL = {
    "name": "submit_design",
    "description": "Submit the technology choices for this project.",
    "input_schema": {"type": "object",
                     "properties": {**{f: {"type": "string", "enum": v} for f, v in FIELDS.items()},
                                    "notes": {"type": "string"}},
                     "required": list(FIELDS)},
}
TICKETS_TOOL = {
    "name": "submit_tickets", "description": "Submit 2-3 short engineering tickets.",
    "input_schema": {"type": "object", "properties": {"tickets": {"type": "array", "items": {"type": "string"}}},
                     "required": ["tickets"]},
}
CODE_TOOL = {
    "name": "submit_code", "description": "Submit a short code sketch implementing the tickets.",
    "input_schema": {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]},
}
REVIEW_TOOL = {
    "name": "submit_review", "description": "Submit the review result.",
    "input_schema": {"type": "object", "properties": {
        "approved": {"type": "boolean"},
        "issues": {"type": "array", "items": {"type": "string"}},
        "corrected_design": {"type": "object",
                             "description": "Only the technology areas whose value must change.",
                             "properties": {f: {"type": "string", "enum": v} for f, v in FIELDS.items()}}},
        "required": ["approved"]},
}


class State(TypedDict, total=False):
    brief: str
    history: str
    facts: list
    _mem: bool
    tickets: list
    design: dict
    code: str
    review: dict
    final_design: dict
    revised: bool


class Runtime:
    """Everything a session needs: the LLM, the mode, and (in memory modes) a memory client."""
    def __init__(self, llm, mode, memory=None):
        self.llm, self.mode, self.memory = llm, mode, memory
        self.retrieved = []      # every fact the agents pulled from memory (for retrieval precision)
        self.search_calls = 0

    @property
    def uses_memory(self):
        return self.memory is not None

    def note(self):
        if self.uses_memory:
            return MEMORY_NOTE
        return HISTORY_NOTE if self.mode == "full_context" else BRIEF_NOTE


def run_agent(rt: Runtime, role: str, system: str, user: str, final_tool: dict, max_tokens: int = 900) -> dict:
    """One agent turn: the model must answer by calling its role's submit tool (structured output)."""
    resp = rt.llm.create("agent", system=system, messages=[{"role": "user", "content": user}],
                         tools=[final_tool], tool_choice={"type": "tool", "name": final_tool["name"]},
                         max_tokens=max_tokens)
    for b in resp.content:
        if b.type == "tool_use":
            return dict(b.input)
    return {}


def rt_has_memory(state) -> bool:
    return state.get("_mem", False)


def _context(state: State) -> str:
    s = f"STAKEHOLDER BRIEF (this session):\n{state['brief']}\n"
    if state.get("history"):
        s += f"\nPROJECT HISTORY (previous sessions):\n{state['history']}\n"
    if state.get("facts") is not None and rt_has_memory(state):
        listing = "\n".join(f"- (session {f['session']}) {f['text']}" for f in state["facts"]) or "(memory is empty)"
        s += f"\nPROJECT MEMORY (recalled from the shared memory server):\n{listing}\n"
    return s


def build_graph(rt: Runtime):
    def recall(state):
        """ONE retrieval per session over MCP; the result is shared by all four agents."""
        if not rt.uses_memory:
            return {"facts": None, "_mem": False}
        facts = rt.memory.call("search_facts", queries=RECALL_QUERIES)
        rt.search_calls += 1
        rt.retrieved.extend(facts)
        return {"facts": facts, "_mem": True}

    def pm(state):
        out = run_agent(rt, "pm",
            "You are the product manager. Turn the stakeholder's request into 2-3 short engineering tickets."
            + rt.note(), _context(state), TICKETS_TOOL, max_tokens=500)
        return {"tickets": out.get("tickets", [])}

    def architect(state):
        user = _context(state) + f"\nTICKETS:\n" + "\n".join(f"- {t}" for t in state["tickets"])
        out = run_agent(rt, "architect",
            "You are the software architect. Pick exactly one option per technology area and submit with "
            "submit_design. Decisions already made on this project are binding: keep them even if another option "
            "looks like a better fit for the current feature, unless the current brief changes them."
            + rt.note(), user, DESIGN_TOOL)
        return {"design": {f: out.get(f) for f in FIELDS}}

    def developer(state):
        user = (_context(state) + f"\nDESIGN: {json.dumps(state['design'])}\nTICKETS:\n"
                + "\n".join(f"- {t}" for t in state["tickets"]))
        if state.get("review", {}).get("corrected_design"):
            user += f"\nREVIEWER CORRECTIONS (apply these): {json.dumps(state['review']['corrected_design'])}"
        out = run_agent(rt, "developer",
            "You are the backend developer. Write a SHORT code sketch (under 25 lines) that follows the design."
            + rt.note(), user, CODE_TOOL, max_tokens=700)
        return {"code": out.get("code", "")[:900]}

    def reviewer(state):
        user = (_context(state) + f"\nDESIGN: {json.dumps(state['design'])}\nCODE:\n{state['code']}")
        out = run_agent(rt, "reviewer",
            "You are the code reviewer. Check that the design is consistent with the project's established "
            "decisions. If any technology area conflicts with an established decision, put the correct value "
            "in corrected_design (only the areas to change) and set approved=false. Only correct an area when you can "
            "point to the recorded decision it breaks, never because you would prefer another option."
            + rt.note(), user, REVIEW_TOOL)
        final = dict(state["design"])
        for f, v in (out.get("corrected_design") or {}).items():
            if f in FIELDS and v in FIELDS[f]:
                final[f] = v
        return {"review": out, "final_design": final}

    def developer_revise(state):
        res = developer(state)
        return {**res, "revised": True}

    def after_review(state):
        return "developer_revise" if (state.get("review", {}).get("corrected_design")
                                      and not state.get("revised")) else END

    g = StateGraph(State)
    for name, fn in [("recall", recall), ("pm", pm), ("architect", architect), ("developer", developer),
                     ("reviewer", reviewer), ("developer_revise", developer_revise)]:
        g.add_node(name, fn)
    g.set_entry_point("recall")
    g.add_edge("recall", "pm")
    g.add_edge("pm", "architect")
    g.add_edge("architect", "developer")
    g.add_edge("developer", "reviewer")
    g.add_conditional_edges("reviewer", after_review, {"developer_revise": "developer_revise", END: END})
    g.add_edge("developer_revise", END)
    return g.compile()


def run_session(rt: Runtime, brief: str, history: str = "") -> dict:
    """Run PM -> architect -> developer -> reviewer for one session. Returns final design + transcript."""
    final = build_graph(rt).invoke({"brief": brief, "history": history})
    transcript = (f"BRIEF:\n{brief}\n\nTICKETS:\n" + "\n".join(f"- {t}" for t in final.get("tickets", []))
                  + f"\n\nARCHITECT DESIGN: {json.dumps(final.get('design'))}"
                  + f"\n\nCODE SKETCH:\n{final.get('code', '')[:500]}"
                  + f"\n\nREVIEW: approved={final.get('review', {}).get('approved')}; "
                  + f"issues={final.get('review', {}).get('issues', [])}"
                  + f"\nFINAL DESIGN: {json.dumps(final.get('final_design'))}")
    return {"final_design": final.get("final_design", {}), "architect_design": final.get("design", {}),
            "transcript": transcript}
