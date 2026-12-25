"""Run JSONL cases using an evaluator supplied as module:factory."""

import argparse
from importlib import import_module
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--evaluator", required=True, metavar="MODULE:FACTORY")
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--case", help="Match the optional id field")
    args = parser.parse_args()
    if args.trials < 1:
        parser.error("--trials must be positive")

    try:
        cases = []
        for line_no, line in enumerate(
            args.file.read_text(encoding="utf-8").splitlines(), 1
        ):
            if not line.strip():
                continue
            try:
                case = json.loads(line)
            except json.JSONDecodeError as error:
                parser.error(f"Invalid JSON on line {line_no}: {error.msg}")
            if not isinstance(case, dict):
                parser.error(f"Expected a JSON object on line {line_no}")
            if args.case is None or case.get("id") == args.case:
                cases.append((case.get("id", f"line-{line_no}"), line))
        if not cases:
            parser.error("No matching cases")
        module, name = args.evaluator.split(":", 1)
        evaluate = getattr(import_module(module), name)()
        if not callable(evaluate):
            raise TypeError("Evaluator factory must return a callable")
    except Exception as error:
        parser.exit(2, f"Setup failed: {type(error).__name__}\n")

    passed = failed = errors = 0
    for label, line in cases:
        for trial in range(1, args.trials + 1):
            try:
                issues = evaluate(json.loads(line))
                if not isinstance(issues, list):
                    raise TypeError("Evaluator must return a list of issues")
                details = json.dumps(issues, ensure_ascii=False)
            except Exception as error:
                errors += 1
                print(f"[ERROR] {label} #{trial}: {type(error).__name__}")
                continue
            passed += not issues
            failed += bool(issues)
            print(f"[{'FAIL' if issues else 'PASS'}] {label} #{trial}: {details}")
    print(
        f"Overall: {passed}/{passed + failed + errors} passed; {failed} failed; {errors} errors"
    )
    return 2 if errors else int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
