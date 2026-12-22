"""Phase 0: one LLM call, then prove the model is stateless."""
from dotenv import load_dotenv
import anthropic

load_dotenv()  # reads ANTHROPIC_API_KEY from the .env file
client = anthropic.Anthropic()
MODEL = "claude-haiku-5-5"  # cheapest/fastest tier


def ask(messages):
    resp = client.messages.create(model=MODEL, max_tokens=200, messages=messages)
    print(f"  tokens in: {resp.usage.input_tokens}, out: {resp.usage.output_tokens}")
    return resp.content[0].text


print("Call 1: tell it my name")
print(ask([{"role": "user", "content": "Hi, my name is Vaibhav. Say hi in one short sentence."}]))

print("\nCall 2: ask for my name, WITHOUT re-sending call 1")
print(ask([{"role": "user", "content": "What's my name?"}]))

print("\nCall 3: ask again, but re-send the whole history ourselves")
history = [
    {"role": "user", "content": "Hi, my name is Vaibhav. Say hi in one short sentence."},
    {"role": "assistant", "content": "Hi Vaibhav, nice to meet you!"},
    {"role": "user", "content": "What's my name?"},
]
print(ask(history))
