"""Run JSONL cases using an evaluator supplied as module:factory."""

import argparse
import json
from importlib import import_module
from pathlib import Path


def run(file, evaluator, *, trials=1, case_id=None):
    """Yield one structured result per trial, without printing or exiting."""
    if trials < 1:
        raise ValueError("trials must be positive")
    cases = []
    for line_no, line in enumerate(
        Path(file).read_text(encoding="utf-8").splitlines(), 1
    ):
        if not line.strip():
            continue
        try:
            case = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"Invalid JSON on line {line_no}") from error
        if not isinstance(case, dict):
            raise ValueError(f"Expected a JSON object on line {line_no}")
        if case_id is None or case.get("id") == case_id:
            cases.append((case.get("id", f"line-{line_no}"), line))
    if not cases:
        raise ValueError("No matching cases")

    module, name = evaluator.split(":", 1)
    evaluate = getattr(import_module(module), name)()
    if not callable(evaluate):
        raise TypeError("Evaluator factory must return a callable")

    for label, line in cases:
        for trial in range(1, trials + 1):
            try:
                case = json.loads(line)
                result = evaluate(case)
                if isinstance(result, dict):
                    issues = result['issues']
                    transcript = result.get('transcript', [])
                else:
                    issues = result
                    transcript = []

                if not isinstance(issues, list) or not isinstance(transcript, list):
                    raise TypeError('Expected lists of issues and transcript entries')

                json.dumps([issues, transcript])

            except Exception as error:
                yield {
                    "case": label,
                    "trial": trial,
                    "status": "ERROR",
                    "details": type(error).__name__,
                    "expected_result": json.loads(line).get("expected_result", ""),
                }
            else:
                yield {
                    "case": label,
                    "trial": trial,
                    "status": "FAIL" if issues else "PASS",
                    "details": issues,
                    "transcript": transcript,
                    "expected_result": case.get("expected_result", ""),
                }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--evaluator", required=True, metavar="MODULE:FACTORY")
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--case", help="Match the optional id field")
    args = parser.parse_args()
    counts = {"PASS": 0, "FAIL": 0, "ERROR": 0}
    try:
        for result in run(
            args.file, args.evaluator, trials=args.trials, case_id=args.case
        ):
            status = result["status"]
            counts[status] += 1
            details = json.dumps(result["details"], ensure_ascii=False)
            print(f"[{status}] {result['case']} #{result['trial']}: {details}")
    except ModuleNotFoundError as error:
        parser.exit(2, f"Setup failed: module not found: {error.name}\n")
    except Exception as error:
        parser.exit(2, f"Setup failed: {type(error).__name__}\n")
    print(
        f"Overall: {counts['PASS']}/{sum(counts.values())} passed; "
        f"{counts['FAIL']} failed; {counts['ERROR']} errors"
    )
    return 2 if counts["ERROR"] else int(bool(counts["FAIL"]))


if __name__ == "__main__":
    raise SystemExit(main())
