"""Pure conflict detection for a single day."""

import re
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    title: str
    start_time: str
    end_time: str


def _minutes(value: str, *, allow_midnight: bool = False) -> int:
    if allow_midnight and value == "24:00":
        return 1440
    if not isinstance(value, str) or not re.fullmatch(
        r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value
    ):
        raise ValueError("Expected a time in HH:MM format")
    hours, minutes = map(int, value.split(":"))
    return 60 * hours + minutes


def check_conflicts(tasks: list[Task]) -> list[tuple[int, int]]:
    """Return original zero-based index pairs; touching endpoints do not overlap."""
    intervals = []
    for task in tasks:
        if not isinstance(task.title, str) or not task.title.strip():
            raise ValueError("Task title must not be blank")
        start = _minutes(task.start_time)
        end = _minutes(task.end_time, allow_midnight=True)
        if start >= end:
            raise ValueError("End must come after start within the same day")
        intervals.append((start, end))

    return [
        (i, j)
        for i, (start, end) in enumerate(intervals)
        for j in range(i + 1, len(intervals))
        if start < intervals[j][1] and intervals[j][0] < end
    ]


def validate_intervals(tasks: list[Mapping]) -> dict:
    """Adapt JSON tool arguments to the scheduling domain."""
    if not isinstance(tasks, list):
        raise ValueError("tasks must be an array")
    items = [Task(**item) for item in tasks]
    pairs = check_conflicts(items)
    return {
        "ok": True,
        "conflicts": [
            {"indices": [i, j], "titles": [items[i].title, items[j].title]}
            for i, j in pairs
        ],
    }
