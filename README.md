# AI Sales Voice Agent

A safe-by-default n8n reference workflow for voice qualification: receive mid-call and post-call webhooks, validate model output, identify opt-outs, and prepare calendar, follow-up, CRM, and outbound-call actions for human approval.

![Offline dry-run report](docs/dry-run-report.png)

## Business problem

Voice automation crosses several risky boundaries at once: phone calls, personal data, model-generated qualification, email, CRM state, and scheduling. A credible portfolio system must show what happens when payloads are malformed, providers fail, a prospect opts out, or approval is missing—not just the happy path.

## Architecture and data flow

```text
ElevenLabs webhook
       |
       v
schema + transcript validation
       |
       +--> mid-call calendar request --> configured read adapter or no-slot response
       |
       +--> post-call transcript --> OpenAI qualification --> strict validation
                                      |
                                 invalid output
                                      |
                                   REVIEW
                                      |
                                      v
             follow-up / CRM / call intents held for exact approval
```

The importable workflow contains no active send or dial node. Scheduled lead reads create held call requests; “hot” qualification creates a held email draft; CRM and internal notification writes are also represented as approval packets. Calendar availability fails closed until a real read-only adapter is configured.

## Setup

1. Import `sales-voice-agent.json` into n8n. It imports inactive.
2. Configure authenticated ElevenLabs webhook delivery and an OpenAI credential in n8n.
3. Replace the fail-closed calendar code node with a real read-only calendar adapter.
4. Keep action execution in separate workflows that require exact recipient/action approval and verify destination receipts.
5. Configure webhook authentication and signature verification before exposing either endpoint publicly.

The repository does not include credentials, live contacts, or an activated calling workflow.

## Offline dry run and tests

Python 3.10+ is sufficient; there are no third-party test dependencies.

```bash
python scripts/validate_workflow.py
python scripts/dry_run.py fixtures/postcall-hot.json fixtures/assessment-hot.json
python -m unittest discover -s tests -v
```

The dry run uses mock adapters and prints proposed actions. It cannot call, email, book, or update a CRM.

## Failure handling and guardrails

- Invalid webhook payloads are rejected before qualification.
- Invalid or incomplete model JSON becomes `review`, never a guessed warm lead.
- Opt-out language suppresses follow-up proposals and creates a do-not-contact intent.
- Missing AI disclosure or follow-up consent blocks prospect email drafts.
- Missing calendar integration returns no slots instead of fabricated times.
- Every external write remains `held_for_approval`; no retry is attempted without new evidence.
- Live deployments must add jurisdiction-specific consent, calling-hour, recording, retention, and suppression controls with counsel.

## Verified case study

The included fictional hot-lead fixture produces three held action intents and zero executed actions. The opt-out fixture produces a suppression intent and no follow-up. The automated suite verifies the workflow graph, write-node exclusions, payload validation, model-output failure, disclosure/consent gates, and opt-out behavior. No calls were placed and no meeting, response, or revenue outcome is claimed.

## Files

- `sales-voice-agent.json` — importable, inactive n8n workflow.
- `voice_agent/guardrails.py` — deterministic webhook and action-intent logic.
- `scripts/validate_workflow.py` — graph, placeholder, and write-surface validation.
- `scripts/dry_run.py` — fixture runner using mock external adapters.
- `fixtures/` and `tests/` — sanitized evidence and regression coverage.
- `architecture.md` — deployment boundaries and adapter contracts.
