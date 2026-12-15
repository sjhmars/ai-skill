"""Read-only check of an execute-plan progress file. No project commands run."""

import json
import sys
from pathlib import Path


def required_text(record, field):
    value = record.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"missing or empty {field}")
    return value.strip()


def check(record):
    if not isinstance(record, dict):
        raise ValueError("expected an object")
    for field in ("plan", "scope"):
        required_text(record, field)

    pending, blocked = [], []
    for group in ("steps", "checks"):
        entries = record.get(group)
        if not isinstance(entries, list) or not entries:
            raise ValueError(f"missing or empty {group}")
        seen = set()
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError(f"invalid entry in {group}")
            key = required_text(entry, "id")
            if key in seen:
                raise ValueError(f"duplicate {group} id: {key}")
            seen.add(key)
            required_text(entry, "task")
            state = required_text(entry, "status")
            ref = f"{group}/{key}"
            if state in ("todo", "doing", "failed"):
                pending.append(ref)
            elif state == "blocked":
                required_text(entry, "evidence")
                blocked.append(ref)
            elif state == "done" or (group == "checks" and state == "na"):
                required_text(entry, "evidence")
            else:
                raise ValueError(f"invalid status for {ref}")
        if group == "checks":
            missing = {"typecheck", "tests", "acceptance"} - seen
            if missing:
                raise ValueError("missing checks: " + ", ".join(sorted(missing)))
            if any(x["id"].strip() == "acceptance" and x["status"].strip() == "na" for x in entries):
                raise ValueError("acceptance cannot be skipped")

    if pending:
        return 1, "CONTINUE " + ", ".join(pending)
    if blocked:
        return 2, "BLOCKED " + ", ".join(blocked)
    return 0, "CHECKLIST_COMPLETE"


def main():
    if len(sys.argv) != 2:
        return 3, "INVALID expected one progress file"
    try:
        data = Path(sys.argv[1]).read_text(encoding="utf-8-sig")
        return check(json.loads(data))
    except (OSError, ValueError) as error:
        return 3, f"INVALID {error}"


if __name__ == "__main__":
    code, message = main()
    print(message)
    sys.exit(code)
