from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


class ValidationError(ValueError):
    pass


STATUS = {"hot", "warm", "cold", "review"}
OPT_OUT_PATTERNS = (
    r"\bdo not call\b",
    r"\bdon't call\b",
    r"\btake me off (?:your|the) list\b",
    r"\bstop calling\b",
    r"\bnot interested,? do not contact\b",
)


@dataclass(frozen=True)
class Intent:
    action: str
    status: str
    payload: dict[str, Any]


def validate_postcall(payload: dict[str, Any]) -> dict[str, Any]:
    required = {"event_id", "conversation_id", "agent_id", "transcript", "duration_seconds", "metadata"}
    missing = sorted(required - payload.keys())
    if missing:
        raise ValidationError(f"missing fields: {', '.join(missing)}")
    if not all(isinstance(payload[key], str) and payload[key].strip() for key in ("event_id", "conversation_id", "agent_id")):
        raise ValidationError("event, conversation, and agent IDs must be non-empty strings")
    transcript = payload["transcript"]
    if not isinstance(transcript, str) or not transcript.strip() or len(transcript) > 50_000:
        raise ValidationError("transcript must contain 1 to 50000 characters")
    if not isinstance(payload["duration_seconds"], int) or payload["duration_seconds"] < 0:
        raise ValidationError("duration_seconds must be a non-negative integer")
    metadata = payload["metadata"]
    if not isinstance(metadata, dict):
        raise ValidationError("metadata must be an object")
    for flag in ("ai_disclosure", "consent_to_follow_up"):
        if not isinstance(metadata.get(flag), bool):
            raise ValidationError(f"metadata.{flag} must be boolean")
    return payload


def validate_assessment(value: dict[str, Any]) -> dict[str, Any]:
    required = {"qualification_status", "pain_points", "budget_range", "timeline", "next_steps", "prospect_email", "prospect_name", "summary", "opt_out", "disclosure_confirmed", "evidence"}
    missing = sorted(required - value.keys())
    if missing:
        raise ValidationError(f"assessment missing fields: {', '.join(missing)}")
    if value["qualification_status"] not in STATUS:
        raise ValidationError("invalid qualification_status")
    if not isinstance(value["pain_points"], list) or not isinstance(value["evidence"], list):
        raise ValidationError("pain_points and evidence must be arrays")
    if not isinstance(value["opt_out"], bool) or not isinstance(value["disclosure_confirmed"], bool):
        raise ValidationError("assessment safety flags must be boolean")
    if not isinstance(value["next_steps"], str) or not isinstance(value["summary"], str):
        raise ValidationError("assessment text fields are invalid")
    return value


def transcript_opt_out(transcript: str) -> bool:
    return any(re.search(pattern, transcript, re.IGNORECASE) for pattern in OPT_OUT_PATTERNS)


def unavailable_assessment() -> dict[str, Any]:
    return {
        "qualification_status": "review",
        "pain_points": [],
        "budget_range": None,
        "timeline": None,
        "next_steps": "Manual review required; no automated follow-up.",
        "prospect_email": None,
        "prospect_name": None,
        "summary": "Qualification output failed validation.",
        "opt_out": False,
        "disclosure_confirmed": False,
        "evidence": [],
    }


def process_postcall(payload: dict[str, Any], assessment_value: dict[str, Any]) -> dict[str, Any]:
    event = validate_postcall(payload)
    try:
        assessment = validate_assessment(assessment_value.copy())
        analysis_status = "validated"
    except ValidationError:
        assessment = unavailable_assessment()
        analysis_status = "unavailable"

    opted_out = assessment["opt_out"] or transcript_opt_out(event["transcript"])
    if opted_out:
        assessment["qualification_status"] = "cold"
        assessment["next_steps"] = "Do not contact; suppress future outreach."

    intents: list[Intent] = []
    crm_payload = {
        "conversation_id": event["conversation_id"],
        "status": assessment["qualification_status"],
        "opt_out": opted_out,
        "summary": assessment["summary"],
    }
    intents.append(Intent("update_crm", "held_for_approval", crm_payload))

    if opted_out:
        intents.append(Intent("suppress_contact", "held_for_approval", {"conversation_id": event["conversation_id"]}))
    elif (
        analysis_status == "validated"
        and assessment["qualification_status"] == "hot"
        and assessment.get("prospect_email")
        and event["metadata"]["ai_disclosure"]
        and event["metadata"]["consent_to_follow_up"]
        and assessment["disclosure_confirmed"]
    ):
        intents.append(Intent("send_follow_up", "held_for_approval", {
            "to": assessment["prospect_email"],
            "subject": "Follow-up after our conversation",
            "summary": assessment["summary"],
            "next_steps": assessment["next_steps"],
        }))
    intents.append(Intent("notify_sales_team", "held_for_approval", {"conversation_id": event["conversation_id"], "analysis_status": analysis_status}))

    return {
        "event_id": event["event_id"],
        "conversation_id": event["conversation_id"],
        "analysis_status": analysis_status,
        "qualification_status": assessment["qualification_status"],
        "opt_out": opted_out,
        "intents": [intent.__dict__ for intent in intents],
        "executed_actions": [],
    }
