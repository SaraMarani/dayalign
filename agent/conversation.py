"""Conversation state and bounded tool-calling loop."""

from agent.llm import LLM
from agent.prompts import system_prompt
from agent.tools import TOOLS, execute


class Conversation:
    def __init__(self, system: str | None = None, *, llm: LLM | None = None):
        self.llm = llm if llm is not None else LLM()
        self.messages: list[dict] = [
            {
                "role": "system",
                "content": system if system is not None else system_prompt(),
            }
        ]
        self.last_turn: list[dict] = []


def chat(conv: Conversation, text: str, *, max_tool_rounds: int = 4) -> str:
    conv.last_turn = []
    if not text.strip():
        raise ValueError("Message must not be blank")
    if max_tool_rounds < 0:
        raise ValueError("max_tool_rounds must be non-negative")

    # Keep even a failed attempt available for evals, but don't pollute history.
    turn = [{"role": "user", "content": text}]
    conv.last_turn = turn

    # The next iteration sends these tool results back to the model.
    for round_index in range(max_tool_rounds + 1):
        reply = conv.llm.send_message(conv.messages + turn, tools=TOOLS)
        turn.append(reply)
        calls = reply.get("tool_calls") or []
        if not calls:
            content = reply.get("content")
            if not isinstance(content, str) or not content.strip():
                raise RuntimeError("The model returned no final text")
            conv.messages.extend(turn)
            return content
        if round_index == max_tool_rounds:
            raise RuntimeError("The model exceeded the tool round limit")
        for call in calls:
            turn.append(
                {
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": execute(call),
                }
            )
    raise AssertionError("Unreachable tool loop state")
