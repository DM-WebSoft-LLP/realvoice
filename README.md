# RealVoice

> A free AI Pod by DMAI — the AI studio at DM WebSoft.

**The free AI voice agent that calls and qualifies your real-estate leads — 24/7.**

RealVoice answers (and makes) phone calls, has a natural conversation with a
lead, and hands you a clean, scored **lead card** — intent, budget, location,
timeline, financing, and the best time to call back. It is free and
self-hostable. It runs end to end with **zero API keys** in a deterministic
mock mode, and uses real services (Claude for understanding, Twilio for the
phone line) when you add keys.

---

## 10-second quickstart (no keys, no dependencies)

You need Python 3.9+ — nothing else.

```bash
python3 -m realvoice demo
```

That runs a full qualifying call in your terminal with a realistic lead and
prints the resulting lead card. No API keys, no `pip install`, no network.

Other commands:

```bash
python3 -m realvoice chat      # you type as the lead; the agent qualifies you
python3 -m realvoice --version
python3 tests/test_realvoice.py   # run the test suite (stdlib only)
```

---

## Watch it work

This is the real, captured output of `python3 -m realvoice demo`
(see [`demos/sample-output/`](demos/sample-output/)):

```
================================================================
  RealVoice demo call  —  Skyline Realty (Melbourne)
  Engine: MockEngine (deterministic, zero API keys)
================================================================

  Agent  | Hi, you've reached Ava at Skyline Realty — we help buyers and sellers
           across Melbourne. I can get you to the right agent fast. To start,
           are you looking to buy, sell, or rent?

  Caller | Hi there — I saw one of your listings online and wanted to find out
           more. I'm looking to buy, actually.

  Agent  | Perfect. What kind of property are you after, and roughly what budget
           are you working with?

  Caller | We're after a 3-bedroom house, ideally something around 950k.

  Agent  | Got it. Which suburb or area are you focused on?

  Caller | Mostly focused on Brunswick, or somewhere close to it.

  Agent  | And how soon are you hoping to make a move?

  Caller | We'd love to move pretty quickly — within the next month if we can.

  Agent  | Helpful to know — have you spoken to a lender yet, or would this be a
           cash purchase?

  Caller | Yeah, we're already pre-approved with our bank.

  Agent  | Last thing — what's the best name and time for one of our agents to
           call you back?

  Caller | Sure — it's Daniel Okafor. You can call me this evening, after 6 is
           best.

  Agent  | Brilliant, Daniel Okafor. I've got what I need — one of our Melbourne
           specialists will call you this evening, after 6. Thanks so much for
           calling, and have a great day!
```

And the structured lead card it produces:

```
  Lead Card
  ---------
  Temperature : HOT  (100/100)
  Intent      : buyer
  Looking for : 3-bed house
  Budget      : $950k
  Location    : Brunswick
  Timeline    : within the next month
  Financing   : pre_approved
  Contact     : Daniel Okafor
  Callback    : this evening, after 6
```

Each call is also saved as CRM-ready JSON
([`demos/sample-output/sample-lead.json`](demos/sample-output/sample-lead.json)):

```json
{
  "intent": "buyer",
  "budget": 950000,
  "location": "Brunswick",
  "property_type": "house",
  "beds": 3,
  "timeline": "within the next month",
  "financing": "pre_approved",
  "contact_name": "Daniel Okafor",
  "callback_time": "this evening, after 6",
  "score": 100,
  "temperature": "hot"
}
```

---

## Put it on the phone (Twilio)

RealVoice uses Twilio's built-in voice: it speaks with `<Say>` and captures the
caller with `<Gather input="speech">`. To take real calls:

1. **Install the optional deps:**
   ```bash
   pip install flask twilio
   ```
2. **Get a Twilio number** with Voice enabled.
3. **Start the server** (and expose it publicly, e.g. with `ngrok http 5000`):
   ```bash
   python3 -m realvoice serve --port 5000
   ```
4. **Point the number's voice webhook** at your public URL:
   `https://<your-public-host>/voice` (HTTP POST). The `/gather` route handles
   each turn; `/status` is a health check.
5. **Set your environment** (see [`.env.example`](.env.example)):
   ```bash
   export TWILIO_ACCOUNT_SID=ACxxxx
   export TWILIO_AUTH_TOKEN=xxxx
   export TWILIO_FROM_NUMBER=+1XXXXXXXXXX
   export PUBLIC_BASE_URL=https://<your-public-host>
   ```

Now inbound callers reach the agent. To **call a lead** outbound:

```bash
python3 -m realvoice call --to +1XXXXXXXXXX
```

Add `ANTHROPIC_API_KEY` and `pip install anthropic` to switch understanding and
phrasing from the stdlib mock to Claude. RealVoice prints which engine is
active at startup and always falls back to the mock if the key or SDK is
missing.

---

## Configure it

Defaults ship for a sample "Skyline Realty / Ava / Melbourne" agency. Override
them with a `realvoice.config.json` in your working directory (copy
[`examples/realvoice.config.example.json`](examples/realvoice.config.example.json))
or with environment variables (`REALVOICE_AGENCY_NAME`, `REALVOICE_AGENT_NAME`,
`REALVOICE_MARKET`).

```json
{
  "agency_name": "Your Agency",
  "agent_name": "Ava",
  "market": "Sydney",
  "greeting": "Hi, you've reached {agent_name} at {agency_name} ...",
  "suburbs": ["Bondi", "Surry Hills", "Newtown"]
}
```

---

## Features

| Capability | In this free reference | Roadmap |
| --- | --- | --- |
| **Qualify** a lead through a natural staged conversation | ✅ | Objection handling, branching by persona |
| **Capture** structured fields (intent, budget, location, timeline, financing, contact) | ✅ | Custom fields per agency |
| **Call in and out** over a real phone line (Twilio voice) | ✅ | WhatsApp & SMS channels |
| **Score** each lead hot / warm / cold | ✅ | Configurable scoring, A/B tuning |
| **CRM-ready JSON** per call (`leads/<id>.json` + `leads.jsonl`) | ✅ | Native CRM integrations (HubSpot, Salesforce, Follow Up Boss) |
| Understanding & phrasing | MockEngine (stdlib) or Claude | Better TTS/ASR via ElevenLabs / Deepgram |
| Language | English | Multi-language |

---

## What it does / does NOT do

**It does:**
- Qualify real-estate leads in a natural, staged phone conversation.
- Produce clean, scored, structured output you can drop into a CRM.
- Take inbound calls and place outbound calls via Twilio.
- Run free, self-hosted, with zero keys in mock mode.

**It does NOT:**
- Replace a human closer — it qualifies and routes; your agents close.
- Ship the production voice/prompt-tuning and qualification-eval layer. That is
  **proprietary to DM WebSoft** and intentionally not part of this public
  reference. The prompts here (`realvoice/prompts.py`) are simplified on purpose.

---

## Don't want to self-host?

**DM WebSoft will set it up, host it, and customize it to your brand** — your
number, your voice, your market, your CRM. See
**[dmwebsoft.com](https://www.dmwebsoft.com)**.

📞 **Talk to us:** ✉️ [bhargav@dmwebsoft.com](mailto:bhargav@dmwebsoft.com)  ·  💬 WhatsApp [+91 97128 00450](https://wa.me/919712800450)

---

Built by DMAI — the AI studio at DM WebSoft.
