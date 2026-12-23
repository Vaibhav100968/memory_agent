"""Phase 1: the simplest agent. An LLM in a loop with one tool (a calculator)."""
import ast
import operator
from dotenv import load_dotenv
import anthropic

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-haiku-5-5"

# ---- The tool: a safe calculator (we avoid eval() because it can run any code) ----
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg}


def calculate(expression: str) -> str:
    def walk(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
            return OPS[type(node.op)](walk(node.operand))
        raise ValueError("unsupported expression")
    try:
        return str(walk(ast.parse(expression, mode="eval").body))
    except Exception as e:
        return f"error: {e}"


# ---- Tell the model the tool exists (name, what it does, what input it takes) ----
TOOLS = [{
    "name": "calculate",
    "description": "Evaluate an arithmetic expression like '(12*7)+3'. Use for any math.",
    "input_schema": {
        "type": "object",
        "properties": {"expression": {"type": "string"}},
        "required": ["expression"],
    },
}]


# ---- The agent loop ----
def run_agent(task: str, max_steps: int = 8):
    messages = [{"role": "user", "content": task}]
    for step in range(1, max_steps + 1):
        resp = client.messages.create(
            model=MODEL, max_tokens=500, tools=TOOLS, messages=messages
        )
        print(f"[step {step}] stop_reason={resp.stop_reason} "
              f"tokens_in={resp.usage.input_tokens}")

        if resp.stop_reason != "tool_use":  # DECIDE: model chose to answer
            return "".join(b.text for b in resp.content if b.type == "text")

        messages.append({"role": "assistant", "content": resp.content})
        results = []
        for block in resp.content:
            if block.type == "tool_use":  # ACT: we run the tool the model asked for
                out = calculate(**block.input)
                print(f"   tool call: calculate({block.input['expression']!r}) -> {out}")
                results.append({"type": "tool_result",
                                "tool_use_id": block.id, "content": out})
        messages.append({"role": "user", "content": results})  # OBSERVE
    return "stopped: hit max_steps"


if __name__ == "__main__":
    task = "A team has 17 engineers. Each ships 23 tickets a month. How many tickets in a year, and what is that divided by 12 engineers?"
    print("TASK:", task, "\n")
    print("\nFINAL ANSWER:", run_agent(task))
