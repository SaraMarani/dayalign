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
    return len(calls), len(checks), successful, matched


def final_answer(trace) -> str:
    """Return the last assistant message actually shown to the user."""
    for msg in reversed(trace):
        if msg["role"] == "assistant" and msg.get("content"):
            return msg["content"]
    return ""


def make_live():
    from agent.conversation import Conversation, chat

    llm = Conversation().llm

    def evaluate(case):
        intervals = tuple(map(tuple, case.get("intervals", [])))
        conv = Conversation(llm=llm)
        answer = chat(conv, case["prompt"])
        delivered = final_answer(conv.last_turn)
        total, checks, successful, matched = inspect_trace(
            conv.last_turn, intervals, case.get("overlap", False)
        )
        transcript = [
            {"role": msg["role"], "text": msg["content"]}
            for msg in conv.last_turn
            if msg["role"] in ("user", "assistant") and msg.get("content")
        ]
        if not answer.strip() or not delivered.strip():
            reason = "missing_final_text"
        elif delivered.strip() != answer.strip():
            reason = "final_answer_not_delivered"
        elif not intervals and total:
            reason = "unexpected_tool_call"
        elif intervals and not matched:
            reason = "missing_matching_conflict_check"
        else:
            return {"issues": [], "transcript": transcript, "final_answer": delivered}
        names = [
            call["function"]["name"]
            for msg in conv.last_turn
            if msg["role"] == "assistant"
            for call in msg.get("tool_calls") or []
        ]
        return {
            "issues": [
                {
                    "reason": reason,
                    "calls": total,
                    "tool_names": names,
                    "check_conflicts": checks,
                    "successful": successful,
                    "matched": matched,
                    "final_answer": delivered,
                }
            ],
            "transcript": transcript,
            "final_answer": delivered,
        }

    return evaluate

makelive = make_live
