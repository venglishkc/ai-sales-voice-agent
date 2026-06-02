# Building a Sales/Outreach AI Voice Agent with n8n + ElevenLabs

A step-by-step guide to creating an AI-powered voice agent that qualifies leads, handles outbound conversations, and books appointments.

---

## Architecture Overview

Your voice agent will work like this:

1. **ElevenLabs Conversational AI** handles the actual voice interaction (speech-to-text, LLM reasoning, text-to-speech)
2. **n8n** provides the backend automation brain — it receives webhooks from ElevenLabs, processes data, qualifies leads, logs results, and triggers follow-up actions (emails, CRM updates, calendar bookings)
3. **Twilio** (optional) connects your agent to real phone numbers for inbound/outbound calls

```
Lead enters system → n8n triggers call → ElevenLabs voice agent talks to lead
    → ElevenLabs calls n8n webhook mid-conversation (lookup info, check calendar)
    → Call ends → ElevenLabs sends post-call webhook to n8n
    → n8n qualifies lead, sends follow-up email, updates CRM
```

---

## Part 1: Setting Up n8n

Since you don't have n8n yet, here are your options:

### Option A: n8n Cloud (Easiest — Recommended to Start)

1. Go to [https://n8n.io](https://n8n.io) and sign up for a free trial
2. You get a hosted instance immediately — no server setup needed
3. Your webhook URLs will look like: `https://your-instance.app.n8n.cloud/webhook/...`

### Option B: Self-Host with Docker (More Control, ~$12/month)

```bash
# 1. Install Docker on your server (Ubuntu example)
sudo apt update && sudo apt install docker.io docker-compose -y

# 2. Create a project directory
mkdir n8n-docker && cd n8n-docker

# 3. Create docker-compose.yml
cat > docker-compose.yml << 'YAML'
version: "3.8"
services:
  n8n:
    image: n8nio/n8n
    restart: always
    ports:
      - "5678:5678"
    environment:
      - N8N_HOST=your-domain.com
      - N8N_PORT=5678
      - N8N_PROTOCOL=https
      - WEBHOOK_URL=https://your-domain.com/
      - N8N_ENCRYPTION_KEY=your-random-secret-key
    volumes:
      - n8n_data:/home/node/.n8n
volumes:
  n8n_data:
YAML

# 4. Start n8n
docker-compose up -d

# 5. Access at http://your-server-ip:5678
```

> **Important:** For ElevenLabs webhooks to reach n8n, your instance must be publicly accessible (either n8n Cloud, or self-hosted with a domain + HTTPS via a reverse proxy like Nginx or Caddy).

### Option C: Run Locally for Testing

```bash
# Using npx (requires Node.js 18+)
npx n8n

# Or install globally
npm install -g n8n
n8n start
```

For local testing with ElevenLabs webhooks, you'll need a tunnel like [ngrok](https://ngrok.com):
```bash
ngrok http 5678
# Use the ngrok URL as your webhook base URL
```

---

## Part 2: Setting Up ElevenLabs Conversational AI Agent

### Step 1: Create Your Agent

1. Log into [ElevenLabs](https://elevenlabs.io) and navigate to **Agents** (formerly "Conversational AI")
2. Click **Create Agent** and choose "Blank" or a sales template
3. Choose a voice — for sales, a warm, confident voice works best (e.g., "Rachel", "Adam", or a custom cloned voice)

### Step 2: Configure the System Prompt

This is the brain of your voice agent. Here's a strong sales/outreach prompt:

```
You are a friendly, professional sales development representative for [YOUR COMPANY NAME].

Your goals in every call:
1. Introduce yourself and the company warmly
2. Confirm you're speaking with the right person
3. Understand the prospect's current situation and pain points
4. Briefly explain how [YOUR PRODUCT/SERVICE] can help
5. If they're interested, offer to book a meeting with a specialist
6. If they're not interested, be gracious and ask if you can follow up in the future

Key rules:
- Keep responses concise (2-3 sentences max per turn)
- Never be pushy — be consultative and helpful
- If asked about pricing, give a general range and suggest a detailed call
- If asked something you don't know, say you'll have a specialist follow up
- Always be honest — never fabricate features or claims
- Collect their email if they're interested in a follow-up

Qualifying questions to naturally work in:
- What's your current solution for [problem area]?
- How many people are on your team?
- What's your timeline for making a change?
- What's your approximate budget range?

Company info:
[Add your product details, pricing tiers, key differentiators, etc.]
```

### Step 3: Configure Agent Settings

In the ElevenLabs agent settings:

- **First message**: "Hi, is this {{lead_name}}? This is [Agent Name] from [Company]. I'm reaching out because... How are you doing today?"
- **Language**: Set your primary language
- **Max call duration**: 5-10 minutes for sales calls
- **End call phrases**: "goodbye", "not interested", "take me off your list"

### Step 4: Add Dynamic Variables

Dynamic variables let you personalize each call. Configure these:

- `lead_name` — the prospect's name
- `company_name` — their company
- `lead_source` — where the lead came from
- `custom_context` — any extra info from your CRM

These get passed from n8n when initiating each call.

---

## Part 3: Connecting ElevenLabs to n8n

There are two integration points: **mid-call tools** (webhooks ElevenLabs calls during the conversation) and **post-call webhooks** (fired when a call ends).

### A. Mid-Call Webhook Tool (n8n as a tool for the agent)

This lets the voice agent call n8n during a conversation to look up information, check availability, or perform actions.

**In n8n:**

1. Create a new workflow
2. Add a **Webhook** node as the trigger
   - Method: `POST`
   - Path: `/elevenlabs-tool` (or any name)
   - Response mode: **"Last Node"** (important — ElevenLabs waits for the response)
3. Copy the webhook URL (e.g., `https://your-n8n.com/webhook/elevenlabs-tool`)

4. Add processing nodes after the webhook — for example:
   - **IF node**: Route based on the tool/action requested
   - **HTTP Request node**: Query your CRM or calendar API
   - **OpenAI node**: Analyze or summarize data
   - **Respond to Webhook node**: Send the result back to ElevenLabs

**In ElevenLabs:**

1. Go to your agent → **Tools** → **Add Tool** → **Webhook**
2. Configure:
   - **Name**: `check_calendar` (or `lookup_lead`, etc.)
   - **Description**: "Check available meeting times for the prospect" (the agent uses this description to decide when to call the tool)
   - **URL**: Your n8n webhook URL
   - **Method**: POST
   - **Request body**: Define parameters the agent should collect:
     ```json
     {
       "action": "check_calendar",
       "prospect_email": "string - the prospect's email",
       "preferred_date": "string - their preferred date"
     }
     ```

### B. Post-Call Webhook (Fired When Call Ends)

This is where the magic happens for lead qualification and follow-up.

**In n8n:**

1. Create another workflow (or add a second webhook to the same one)
2. Add a **Webhook** node:
   - Method: `POST`
   - Path: `/elevenlabs-postcall`
3. The payload from ElevenLabs includes:
   - Full call transcript
   - Call duration
   - Agent ID
   - Any data collected during the call

4. Add an **OpenAI / AI node** to analyze the transcript:
   - Prompt: "Analyze this sales call transcript and extract: qualification status (hot/warm/cold), key pain points mentioned, budget range, timeline, next steps agreed, and prospect's email if mentioned."
   - Input: `{{ $json.transcript }}`

5. Add follow-up actions:
   - **Send email** (Gmail/SMTP node) with personalized follow-up
   - **Update CRM** (HubSpot, Salesforce, or Google Sheets node)
   - **Book meeting** (Cal.com or Google Calendar node)
   - **Notify your team** (Slack or email notification)

**In ElevenLabs:**

1. Go to your agent → **Settings** → **Post-Call Webhooks**
2. Add your n8n webhook URL: `https://your-n8n.com/webhook/elevenlabs-postcall`
3. Ensure it returns a 200 status code (n8n does this by default)

---

## Part 4: Building the Outbound Call Trigger Workflow

This workflow initiates calls to your leads. There are two approaches:

### Approach 1: Triggered by a Lead List (Google Sheets / CRM)

1. **Trigger**: Schedule node (run every hour) or Webhook (triggered by new CRM entry)
2. **Google Sheets node**: Read rows where `status = "new"`
3. **Loop / SplitInBatches node**: Process one lead at a time
4. **HTTP Request node**: Call ElevenLabs API to initiate a call
   ```
   POST https://api.elevenlabs.io/v1/convai/conversations
   Headers:
     xi-api-key: YOUR_ELEVENLABS_API_KEY
   Body:
     {
       "agent_id": "YOUR_AGENT_ID",
       "dynamic_variables": {
         "lead_name": "{{ $json.name }}",
         "company_name": "{{ $json.company }}",
         "lead_source": "{{ $json.source }}"
       }
     }
   ```
5. **Google Sheets node**: Update the lead status to "contacted"

### Approach 2: Phone Calls via Twilio (for real outbound calling)

To make actual phone calls, you'll need Twilio connected to ElevenLabs:

1. In ElevenLabs → Agent → **Phone Numbers** → Connect your Twilio account
2. Add a Twilio phone number
3. In n8n, use an HTTP Request to the ElevenLabs API to initiate an outbound call to a specific phone number

---

## Part 5: Importing the Workflow JSON

1. In n8n, click the **"+"** button or go to **Workflows → Import from File**
2. Select the `sales-voice-agent-workflow.json` file (included with this guide)
3. Update the following credentials:
   - **ElevenLabs API Key**: In the HTTP Request nodes, replace `YOUR_ELEVENLABS_API_KEY`
   - **OpenAI API Key**: Add your OpenAI credentials in the AI node
   - **Gmail / SMTP**: Connect your email account for follow-ups
   - **Google Sheets** (optional): Connect for lead tracking
4. Update the webhook URLs in your ElevenLabs agent settings to match your n8n instance
5. Activate the workflow

---

## Part 6: Testing Your Voice Agent

### Test the Voice Agent Directly

1. In ElevenLabs, use the **"Test Agent"** button to have a conversation
2. Pretend to be a prospect and test the qualification flow
3. Check that n8n webhooks fire correctly (check n8n execution logs)

### Test the Full Flow

1. Add a test lead to your Google Sheet / trigger source
2. Watch the n8n workflow execute
3. Verify:
   - The call initiates
   - Mid-call tools work (calendar check, data lookup)
   - Post-call webhook fires
   - Lead gets qualified correctly
   - Follow-up email sends
   - CRM/sheet gets updated

### Common Issues & Fixes

| Issue | Fix |
|-------|-----|
| Webhook not receiving data | Ensure n8n is publicly accessible (use ngrok for local) |
| Agent not using tools | Improve the tool description — be specific about when to use it |
| Poor call quality | Adjust the system prompt; shorter responses work better |
| Calls ending too early | Increase max call duration; adjust end-call phrases |
| Transcript analysis inaccurate | Refine your OpenAI analysis prompt with examples |

---

## Part 7: Best Practices for Sales Voice Agents

**Voice & Tone**: Choose a voice that matches your brand. For B2B sales, a calm, professional tone works best. For B2C, you can be more upbeat and casual.

**Keep it short**: Voice agent responses should be 2-3 sentences max. Long monologues cause prospects to hang up.

**Handle objections gracefully**: Add common objections and responses to your system prompt (e.g., "I'm not interested" → acknowledge, ask one clarifying question, then gracefully end).

**Compliance**: Always disclose that the caller is an AI agent. Many jurisdictions require this. Add it to the first message: "Just so you know, I'm an AI assistant calling on behalf of [Company]."

**Monitor and iterate**: Review call transcripts regularly. Update your system prompt based on what works and what doesn't.

**Rate limiting**: Don't blast 1000 calls at once. Use n8n's SplitInBatches node with a delay between calls.

---

## Useful Links

- [ElevenLabs + n8n Integration Guide](https://elevenlabs.io/agents/integrations/n8n)
- [ElevenLabs Tools Documentation](https://elevenlabs.io/docs/agents-platform/customization/tools)
- [ElevenLabs Post-Call Webhooks](https://elevenlabs.io/docs/agents-platform/customization/tools/server-tools)
- [n8n Hosting Documentation](https://docs.n8n.io/hosting/)
- [n8n Voice Agent Templates](https://n8n.io/workflows/?q=elevenlabs+voice)
- [Lead Qualification Voice Agent Template](https://n8n.io/workflows/9862-automated-lead-qualification-voice-agent-with-openai-gpt-twilio-elevenlabs-and-gmail/)