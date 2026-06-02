# AI Sales Voice Agent — n8n + ElevenLabs

An AI-powered voice agent that qualifies inbound/outbound leads, handles conversations, and books appointments autonomously. ElevenLabs Conversational AI handles the voice; an n8n workflow is the automation brain that looks up data mid-call, qualifies the lead afterward, and triggers follow-ups.

## Architecture

```
Lead enters system → n8n triggers call → ElevenLabs voice agent talks to lead
   → ElevenLabs calls n8n webhook mid-conversation (lookup info, check calendar)
   → Call ends → ElevenLabs sends post-call webhook to n8n
   → n8n qualifies the lead, sends a follow-up email, updates the CRM
```

- **ElevenLabs Conversational AI** — speech-to-text, LLM reasoning, text-to-speech.
- **n8n** — receives webhooks, routes by action, qualifies leads (GPT-4o), logs results, triggers email / CRM / calendar actions.
- **Twilio** (optional) — connects the agent to real phone numbers.

## What's in here

| Path | What it is |
|---|---|
| `sales-voice-agent.json` | Importable n8n workflow: mid-call webhook, post-call webhook, action router, calendar lookup, transcript qualification, follow-up. |
| `architecture.md` | Full build guide — n8n setup (cloud + Docker), ElevenLabs config, webhook wiring, Twilio. |
| `.env.example` | The credentials the workflow expects. No real keys are committed. |

## Quick start

1. Spin up n8n (n8n Cloud free trial, or self-host via Docker — see `architecture.md`).
2. Import `sales-voice-agent.json`.
3. Add credentials in n8n for the placeholders (ElevenLabs `xi-api-key`, OpenAI, Google Calendar/Cal.com). See `.env.example` for the full list.
4. Point your ElevenLabs agent's webhook tools at the two n8n webhook URLs (`/webhook/elevenlabs-tool` and `/webhook/elevenlabs-postcall`).

## Notes

- No secrets are stored in the workflow JSON — all auth is via n8n credential references and placeholder nodes you connect yourself.
- The calendar node is a placeholder; wire it to Google Calendar, Cal.com, or Calendly.

## What I'd build next

- Real CRM write-back (HubSpot/Pipedrive) instead of a logging stub.
- Lead-scoring branch that routes hot leads to a live rep transfer.
- Post-call summary pushed to Slack.
