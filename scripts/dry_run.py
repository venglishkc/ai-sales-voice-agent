from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from voice_agent.guardrails import ValidationError, process_postcall  # noqa: E402


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: python scripts/dry_run.py POSTCALL.json ASSESSMENT.json", file=sys.stderr)
        return 2
    try:
        payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        assessment = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        result = process_postcall(payload, assessment)
    except (OSError, json.JSONDecodeError, ValidationError) as exc:
        print(f"dry run failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
