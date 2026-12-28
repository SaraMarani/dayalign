"""Score requested durations in recorded or live final plans."""

import json
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Requirement:
    minutes: int
    optional: bool = False
    splittable: bool = False


def _minutes(value: str, *, end: bool = False) -> int:
    if end and value == "24:00":
        return 1440
    if not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value):
        raise ValueError(f"Invalid time: {value!r}")
    hour, minute = map(int, value.split(":"))
    return hour * 60 + minute


def score_durations(
    requirements: dict[str, Requirement],
    blocks: list[dict],
    *,
    omitted: set[str] | None = None,
) -> dict:
    """Score a FINAL plan, not a proposal awaiting user approval.

    Blocks use task_id, start_time, end_time. Requirements are trusted scenario
    data. Omitted contains optional tasks explicitly disclosed as not scheduled.
    Unknown task IDs (e.g. meals without a requested duration) are not scored.
    This does not replace whole-plan conflict or availability checks.
    """
    omitted = omitted or set()
    issues = []
    for task_id, rule in requirements.items():
        slots = []
        invalid = False
        for block in blocks:
            if block.get("task_id") != task_id:
                continue
            try:
                start = _minutes(block["start_time"])
                end = _minutes(block["end_time"], end=True)
                if start >= end:
                    raise ValueError("Non-positive interval")
                slots.append((start, end))
            except (KeyError, TypeError, ValueError):
                invalid = True
        if invalid:
            issues.append({"task_id": task_id, "reason": "invalid_interval"})
            continue
        if not slots and rule.optional and task_id in omitted:
            continue
        slots.sort()
        scheduled = sum(end - start for start, end in slots)
        if not slots:
            reason = "missing_or_undisclosed"
        elif task_id in omitted:
            reason = "scheduled_and_omitted"
        elif any(a[1] > b[0] for a, b in zip(slots, slots[1:])):
            reason = "overlapping_blocks"
        elif len(slots) > 1 and not rule.splittable:
            reason = "split_not_allowed"
        elif scheduled != rule.minutes:
            reason = "duration_mismatch"
        else:
            continue
        issues.append(
            {
                "task_id": task_id,
                "reason": reason,
                "expected_minutes": rule.minutes,
                "scheduled_minutes": scheduled,
            }
        )
    return {"passed": not issues, "issues": issues}


FORMAT = """\nFor evaluation, respond with JSON only. For a final plan, use:
{"status":"final","blocks":[{"task_id":"task identifier","start_time":"09:00","end_time":"10:00"}],"omitted":[]}
In "omitted", list the IDs of optional tasks that were explicitly left out. If the plan is not final, use:
{"status":"needs_confirmation","reason":"A clear explanation and question"}
Use HH:MM times with ASCII digits. Do not change the scheduling rules.
Use the text written in parentheses for the task id, The task ID must be an English word or string without parentheses or any other symbols, for example, review, writing, design.
"""


def score(case, plan):
    if plan["status"] != "final":
        return [{"reason": "no_final_plan", "status": plan["status"]}]
    blocks = plan["blocks"]
    omitted = plan.get("omitted", [])
    if (
        not isinstance(blocks, list)
        or not all(isinstance(b, dict) for b in blocks)
        or not isinstance(omitted, list)
        or not all(isinstance(i, str) for i in omitted)
    ):
        raise ValueError("Invalid plan structure")
    rules = {key: Requirement(**value) for key, value in case["requirements"].items()}
    return score_durations(rules, blocks, omitted=set(omitted))["issues"]


def make_replay():
    return lambda case: score(case, case["recorded_plan"])


def make_live():
    from agent.conversation import Conversation, chat

    llm = Conversation().llm

    def evaluate(case):
        conv = Conversation(llm=llm)
        transcript = []
        messages = case['messages']

        for index, message in enumerate(messages):
            prompt = message + FORMAT if index == len(messages) - 1 else message
            reply = chat(conv, prompt)
            transcript.extend([
                {'role': 'user', 'text': message},
                {'role': 'assistant', 'text': reply},
            ])

        text = reply.strip()
        if text.startswith('```') and text.endswith('```'):
            text = text.partition('\n')[2][:-3].strip()

        try:
            issues = score(case, json.loads(text))
        except (ValueError, KeyError, TypeError):
            issues = [{'reason': 'invalid_response_format'}]

        return {'issues': issues, 'transcript': transcript}


    return evaluate
