"""Validate scheduled durations independently of the language model."""
from dataclasses import dataclass

import re


def _minutes(value: str, *, allow_midnight: bool = False) -> int:
    if allow_midnight and value == "24:00":
        return 1440
    if not isinstance(value, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value):
        raise ValueError("Expected 24-hour HH:MM")
    hour, minute = map(int, value.split(":"))
    return hour * 60 + minute


@dataclass(frozen=True)
class Requirement:
    minutes: int
    optional: bool = False
    splittable: bool = False


def score_durations(requirements: dict[str, Requirement], blocks: list[dict],
                    *, omitted: set[str] | None = None) -> dict:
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
                end = _minutes(block["end_time"], allow_midnight=True)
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
        issues.append({"task_id": task_id, "reason": reason,
                       "expected_minutes": rule.minutes,
                       "scheduled_minutes": scheduled})
    return {"passed": not issues, "issues": issues}


def check_durations(requirements: list[dict], blocks: list[dict], omitted: list[str]) -> dict:
    """Adapt tool arguments to duration rules and reject malformed inputs."""
    if not all(isinstance(value, list) for value in (requirements, blocks, omitted)):
        raise ValueError("requirements, blocks and omitted must be arrays")

    def valid_id(value):
        return isinstance(value, str) and bool(value.strip())

    rules = {}
    for item in requirements:
        if not isinstance(item, dict):
            raise ValueError("Each requirement must be an object")
        task_id = item.get("task_id")
        if not valid_id(task_id) or task_id in rules:
            raise ValueError("Requirement task IDs must be nonblank and unique")
        rule = Requirement(**{key: value for key, value in item.items() if key != "task_id"})
        if type(rule.minutes) is not int or rule.minutes <= 0:
            raise ValueError("minutes must be a positive integer")
        if not isinstance(rule.optional, bool) or not isinstance(rule.splittable, bool):
            raise ValueError("optional and splittable must be booleans")
        rules[task_id] = rule
    for block in blocks:
        if not isinstance(block, dict) or not valid_id(block.get("task_id")):
            raise ValueError("Each block needs a nonblank task_id")
        if block["task_id"] not in rules:
            raise ValueError("Each block must reference a duration requirement")
    if any(not valid_id(task_id) or task_id not in rules for task_id in omitted):
        raise ValueError("Each omitted ID must reference a duration requirement")
    result = score_durations(rules, blocks, omitted=set(omitted))
    return {"ok": result["passed"], "issues": result["issues"]}
