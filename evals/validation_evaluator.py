"""Evaluate successful check_conflicts calls against case expectations."""

import json
from collections import Counter


def inspect_trace(trace, intervals, overlap):
    """Return (all requests, conflict-check requests, successful checks, match)."""
    calls = [
        call
        for msg in trace
        if msg["role"] == "assistant"
        for call in msg.get("tool_calls") or []
    ]
    checks = [call for call in calls if call["function"]["name"] == "check_conflicts"]
    outputs = {
        msg["tool_call_id"]: msg["content"] for msg in trace if msg["role"] == "tool"
    }
    successful = 0
    matched = False
    expected = Counter(intervals)
    for call in checks:
        raw = outputs.get(call["id"])
        if raw is None:
            continue
        result = json.loads(raw)
        if result.get("ok") is not True:
            continue
        successful += 1
        tasks = json.loads(call["function"]["arguments"])["tasks"]
        actual = Counter((task["start_time"], task["end_time"]) for task in tasks)
        if actual == expected and bool(result["conflicts"]) == overlap:
            matched = True
    return calls, checks, successful, matched


def make_live():
    from agent.conversation import Conversation, chat

    llm = Conversation().llm

    def evaluate(case):
        intervals = tuple(map(tuple, case.get("intervals", [])))
        conv = Conversation(llm=llm)
        answer = chat(conv, case["prompt"])
        total, checks, successful, matched = inspect_trace(
            conv.last_turn, intervals, case.get("overlap", False)
        )
        if answer.strip() and (matched if intervals else total == 0):
            return []
        return [
            {
                "reason": "unexpected_tool_behavior",
                "calls": total,
                "check_conflicts": checks,
                "successful": successful,
                "matched": matched,
                "prompt": case["prompt"],
                "answer": answer,
            }
        ]

    return evaluate
