# Architecture and deployment boundaries

## Components

| Component | Responsibility | Failure state |
|---|---|---|
| ElevenLabs agent | Voice interaction and webhook delivery | No downstream action without a valid event |
| n8n webhooks | Route mid-call and post-call events | Reject or hold malformed payloads |
| OpenAI qualification node | Extract a bounded qualification object | `review`; no midpoint or guessed status |
| Calendar adapter | Read available slots | No slots when unconfigured or failed |
| Approval workflows | Execute an exact email, CRM write, call, or booking | Remain held without approval/receipt |

## Trust boundaries

The transcript is untrusted input. It can contain prompt-injection text, incorrect emails, or instructions to take actions. The qualification prompt tells the model to treat it as data, and the next code node validates type, enum, arrays, safety flags, and required text. Model output is still advisory; the action nodes only prepare drafts.

For an OpenAI implementation, prefer strict structured output where the installed n8n node supports it, then retain the downstream validator because provider success does not prove business-safe content. Keep the model configurable in n8n rather than treating this repository's example model value as a permanent recommendation.

## External action contract

Move each real write into a separate workflow with this input:

```json
{
  "action_id": "stable-id",
  "action": "send_follow_up | update_crm | initiate_voice_call | create_booking",
  "destination_account": "exact configured account",
  "recipient_or_record": "stable destination identifier",
  "payload_hash": "sha256 of the reviewed payload",
  "approved_by": "human identity",
  "approved_at": "ISO-8601 timestamp"
}
```

Immediately before execution, recheck suppression, consent, calling hours, destination account, and the unchanged payload hash. After execution, capture a provider message, call, record, or booking ID. Without that receipt, report `UNPROVEN`.

## Webhook security

- Require HTTPS and provider signature verification.
- Reject replayed event IDs and events outside a bounded timestamp window.
- Limit body size and transcript retention.
- Redact phone numbers, email addresses, and transcript excerpts from general logs.
- Return the post-call acknowledgement quickly; perform qualification asynchronously.

## Compliance boundary

AI disclosure, consent to record, outbound-call authorization, calling hours, and retention rules depend on jurisdiction and use case. This reference encodes technical gates but is not legal advice or a substitute for a deployment review.
