"""Allowlisted tools and their public schemas."""

import json

from tools.durations import check_durations

from tools.scheduling import validate_intervals

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "check_conflicts",
            "description": "Find overlapping same-day intervals. Call with fixed tasks before moving anything and with the full timed proposal before presenting it.",
            "parameters": {
                "type": "object",
                "properties": {
                    "tasks": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string"},
                                "start_time": {
                                    "type": "string",
                                    "description": "24-hour HH:MM, ASCII digits",
                                },
                                "end_time": {
                                    "type": "string",
                                    "description": "24-hour HH:MM; 24:00 is allowed",
                                },
                            },
                            "required": ["title", "start_time", "end_time"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["tasks"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_durations",
            "description": (
                "Validate proposed task durations against the user's latest instructions. "
                "Include every task with a known requested duration, even if unscheduled. "
                "Derive required minutes from the user request, not from the proposed blocks. "
                "Send only blocks for those tasks and use matching task IDs."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "requirements": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "task_id": {"type": "string"},
                                "minutes": {"type": "integer", "minimum": 1},
                                "optional": {"type": "boolean"},
                                "splittable": {"type": "boolean"},
                            },
                            "required": ["task_id", "minutes"],
                            "additionalProperties": False,
                        },
                    },
                    "blocks": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "task_id": {"type": "string"},
                                "start_time": {
                                    "type": "string",
                                    "description": "24-hour HH:MM, ASCII digits",
                                },
                                "end_time": {
                                    "type": "string",
                                    "description": "24-hour HH:MM; 24:00 is allowed",
                                },
                            },
                            "required": ["task_id", "start_time", "end_time"],
                            "additionalProperties": False,
                        },
                    },
                    "omitted": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "IDs of optional tasks explicitly omitted; [] if none.",
                    },
                },
                "required": ["requirements", "blocks", "omitted"],
                "additionalProperties": False,
            },
        },
    },

]

_FUNCTIONS = {
    "check_conflicts": validate_intervals,
    "check_durations": check_durations,
}


def execute(call: dict) -> str:
    """Run one function call; argument failures go back to the model as data."""
    try:
        name = call["function"]["name"]
        function = _FUNCTIONS.get(name)
        if function is None:
            raise ValueError(f"Unknown tool: {name}")
        arguments = json.loads(call["function"]["arguments"])
        if not isinstance(arguments, dict):
            raise ValueError("Tool arguments must be an object")
        result = function(**arguments)
    except (KeyError, TypeError, ValueError) as error:
        result = {"ok": False, "error": str(error)}
    return json.dumps(result, ensure_ascii=False)
