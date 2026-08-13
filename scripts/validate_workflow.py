from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / "sales-voice-agent.json"
REQUIRED_SAFE_NODES = {
    "Check Calendar Availability",
    "Prepare Hot Lead Follow-Up",
    "Prepare Sales Team Notification",
    "Prepare CRM Update",
    "Prepare Call Request",
}
FORBIDDEN_WRITE_TYPES = {"n8n-nodes-base.gmail"}


def validate() -> list[str]:
    errors: list[str] = []
    try:
        workflow = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"workflow JSON invalid: {exc}"]
    nodes = workflow.get("nodes", [])
    if workflow.get("active") is not False:
        errors.append("workflow must explicitly export inactive")
    names = [node.get("name") for node in nodes]
    ids = [node.get("id") for node in nodes]
    if len(names) != len(set(names)):
        errors.append("node names are not unique")
    if len(ids) != len(set(ids)):
        errors.append("node IDs are not unique")
    missing = REQUIRED_SAFE_NODES - set(names)
    if missing:
        errors.append(f"missing safe nodes: {', '.join(sorted(missing))}")
    for node in nodes:
        if node.get("type") in FORBIDDEN_WRITE_TYPES:
            errors.append(f"active write node remains: {node.get('name')}")
        if node.get("type") == "n8n-nodes-base.googleSheets" and node.get("parameters", {}).get("operation") != "read":
            errors.append(f"non-read Sheets node remains: {node.get('name')}")
    known = set(names)
    for source, groups in workflow.get("connections", {}).items():
        if source not in known:
            errors.append(f"connection source missing: {source}")
        for output in groups.get("main", []):
            for target in output or []:
                if target.get("node") not in known:
                    errors.append(f"connection target missing: {target.get('node')}")
    paths = {node.get("parameters", {}).get("path") for node in nodes if node.get("type") == "n8n-nodes-base.webhook"}
    if paths != {"elevenlabs-tool", "elevenlabs-postcall"}:
        errors.append("expected webhook paths are missing or duplicated")
    raw = WORKFLOW.read_text(encoding="utf-8")
    for phrase in ("held_for_approval", "Manual review required", "never fabricate availability"):
        if phrase.lower() not in raw.lower():
            errors.append(f"missing guardrail text: {phrase}")
    return errors


if __name__ == "__main__":
    failures = validate()
    if failures:
        for failure in failures:
            print(f"FAIL {failure}")
        sys.exit(1)
    print("PASS workflow JSON, graph, webhooks, and safe action surfaces validated")
