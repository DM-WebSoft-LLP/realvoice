# RealVoice architecture

RealVoice is a small, readable Python package. The core is a **deterministic
stage machine** (`QualificationAgent`) driven by a swappable **engine** that
both extracts fields from what the caller said and phrases the next question.

```
realvoice/
  cli.py        # demo / chat / serve / call entry points
  agent.py      # QualificationAgent — the stage machine
  engine.py     # MockEngine (stdlib) + ClaudeEngine (optional) + get_engine()
  qualify.py    # LeadProfile dataclass, scoring, serialization
  prompts.py    # simplified reference prompts (see IP note)
  telephony.py  # Twilio TwiML builders + outbound call (guarded)
  server.py     # Flask webhook app for inbound/gather (guarded)
  config.py     # defaults + file + env config
  store.py      # save lead cards to leads/<id>.json and leads.jsonl
```

## The two layers

- **Agent (deterministic):** owns the stage order and decides *what to ask
  next*. It never re-asks a question whose field is already filled, so a caller
  who volunteers several facts at once skips ahead.
- **Engine (swappable):** owns *understanding and wording*.
  - `MockEngine` — pure stdlib regex/keyword extraction. Deterministic, offline,
    zero dependencies. Used for the demo, the tests, and offline operation.
  - `ClaudeEngine` — uses the Anthropic API when the SDK and `ANTHROPIC_API_KEY`
    are present; always falls back to the mock extractor so it never regresses.

`get_engine()` picks the best available engine and prints which one is active.

## Flow of a call

```
        inbound call                      outbound call
             │                          (telephony.place_call)
             ▼                                   │
     Twilio hits POST /voice  ◀───────────────────┘
             │
             ▼
   QualificationAgent.greeting()
             │   TwiML <Gather input="speech">
             ▼
     caller speaks ──▶ Twilio POST /gather (SpeechResult)
             │
             ▼
   agent.respond(text):
     1. engine.extract(profile, text)   # fill LeadProfile fields
     2. find next UNANSWERED stage       # skip what's already known
     3. engine.phrase(stage, profile)    # natural next question
             │
             ├── not done ──▶ TwiML <Gather> next question ──▶ (loop)
             │
             └── done ──▶ TwiML <Say> closing + <Hangup>
                                   │
                                   ▼
                    store.save_lead(profile)  →  leads/<id>.json
                                                 leads/leads.jsonl
```

Stages: `greeting → intent → budget → location → timeline → financing →
contact → wrap-up`.

## Scoring

`LeadProfile.score()` returns `(temperature, points)`:

- **points (0-100)** measure completeness across the captured fields.
- **temperature** layers in buying signals. A lead is **hot** when it is
  substantially complete *and* has a budget, an urgent timeline (≤3 months),
  and clear financing (pre-approved or cash); **warm** at ≥45 points; otherwise
  **cold**.

## What is not here

The production RealVoice from DM WebSoft uses a proprietary prompt,
qualification-eval, and voice-tuning layer that is not part of this public
reference. See `prompts.py` for the note, and the README for how to have it set
up for you.
