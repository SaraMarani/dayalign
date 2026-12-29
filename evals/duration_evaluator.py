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


FORMAT = """
Use the full conversation and follow the existing scheduling rules.

Make any required validation tool calls before giving the final response.
Once validation succeeds and no user decision is required, stop calling
tools and return the complete plan in your next assistant message.
Do not return a validation summary or a promise to provide the plan later.

The final assistant message must be exactly one valid JSON object.
Do not include Markdown fences, comments, trailing commas, or any text
before or after the JSON object. Use double quotes for keys and strings.

If a valid plan can be produced, set "status" to "final" and use exactly
these top-level keys: "status", "blocks", "omitted".
Example shape (do not copy the example ID or times):
{"status":"final","blocks":[{"task_id":"review","start_time":"09:00","end_time":"10:00"}],"omitted":[]}

Each item in "blocks" must contain exactly "task_id", "start_time", and
"end_time". Include one block per scheduled interval, including each
part of a split task. Use 24-hour HH:MM with ASCII digits. Use 24:00
only as an end time, if needed.

Copy each task ID exactly as supplied by the user. If the user writes
a task label followed by an ID in parentheses, copy only the text
inside those parentheses: "مرور مقاله (review)" becomes "review".
task_id must be english. Use the same IDs and times
as in the validated schedule.

"omitted" must be an array of IDs for optional tasks explicitly left out
of the plan. Use [] if none. Do not list a scheduled task in "omitted".

Use "needs_confirmation" only if a specific missing fact or permission
prevents a valid plan. Do not ask for confirmation to choose an order
or exact times when the existing constraints already allow that choice.
In this case, use exactly these two keys:
{"status":"needs_confirmation","reason":"<one specific question in the user's language>"}

important: I emphasize that the final program must be a readable json
"""


def _block_interval(block: dict) -> tuple[int, int]:
    start = _minutes(block["start_time"])
    end = _minutes(block["end_time"], end=True)
    if start >= end:
        raise ValueError("Non-positive interval")
    return start, end


def score_conflicts(blocks: list[dict]) -> list[dict]:
    """Flag overlapping blocks anywhere in the plan."""
    intervals = []
    for index, block in enumerate(blocks):
        try:
            start, end = _block_interval(block)
        except (KeyError, TypeError, ValueError):
            continue
        intervals.append((start, end, index, block))
    issues = []
    for i, (start_a, end_a, _, block_a) in enumerate(intervals):
        for start_b, end_b, _, block_b in intervals[i + 1 :]:
            if start_a < end_b and start_b < end_a:
                issues.append(
                    {
                        "reason": "overlapping_blocks",
                        "task_ids": [block_a.get("task_id"), block_b.get("task_id")],
                        "start_time": block_a.get("start_time"),
                        "end_time": block_b.get("end_time"),
                    }
                )
    return issues


def score_availability(blocks: list[dict], windows: list[list[str]]) -> list[dict]:
    """Flag blocks that do not fit wholly inside one stated free window."""
    free = [(_minutes(start), _minutes(end, end=True)) for start, end in windows]
    issues = []
    for block in blocks:
        try:
            start, end = _block_interval(block)
        except (KeyError, TypeError, ValueError):
            continue
        if not any(free_start <= start and end <= free_end for free_start, free_end in free):
            issues.append(
                {
                    "reason": "outside_free_time",
                    "task_id": block.get("task_id"),
                    "start_time": block.get("start_time"),
                    "end_time": block.get("end_time"),
                }
            )
    return issues


def score_sequence(blocks: list[dict], order: list[str]) -> list[dict]:
    """Flag scheduled tasks whose start order differs from the required order."""
    timed = []
    for block in blocks:
        try:
            start, _ = _block_interval(block)
        except (KeyError, TypeError, ValueError):
            continue
        timed.append((start, block.get("task_id")))
    seen = []
    for _, task_id in sorted(timed):
        if task_id in order and task_id not in seen:
            seen.append(task_id)
    expected = [task_id for task_id in order if task_id in seen]
    if seen == expected:
        return []
    return [{"reason": "wrong_order", "expected_order": expected, "actual_order": seen}]


def score_fixed_events(blocks: list[dict], events: list[dict]) -> list[dict]:
    """Flag fixed events that are missing or scheduled at different times."""
    by_task: dict[str, list[dict]] = {}
    for block in blocks:
        by_task.setdefault(block.get("task_id"), []).append(block)
    issues = []
    for event in events:
        task_id = event["task_id"]
        existing = by_task.get(task_id, [])
        if any(
            block.get("start_time") == event["start_time"]
            and block.get("end_time") == event["end_time"]
            for block in existing
        ):
            continue
        issue = {
            "task_id": task_id,
            "expected_start_time": event["start_time"],
            "expected_end_time": event["end_time"],
        }
        if not existing:
            issue["reason"] = "missing_fixed_event"
        else:
            issue["reason"] = "fixed_event_moved"
            issue["actual"] = [
                {"start_time": block.get("start_time"), "end_time": block.get("end_time")}
                for block in existing
            ]
        issues.append(issue)
    return issues


def score(case, plan):
    if case.get("expected_status") == "needs_confirmation":
        if (
            plan["status"] == "needs_confirmation"
            and str(plan.get("reason", "")).strip()
        ):
            return []
        return [{"reason": "expected_needs_confirmation", "status": plan["status"]}]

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
    issues = score_durations(rules, blocks, omitted=set(omitted))["issues"]
    issues += score_conflicts(blocks)
    if case.get("availability"):
        issues += score_availability(blocks, case["availability"])
    if case.get("order"):
        issues += score_sequence(blocks, case["order"])
    if case.get("fixed_events"):
        issues += score_fixed_events(blocks, case["fixed_events"])
    return issues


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

makelive = make_live
makereplay = make_replay
