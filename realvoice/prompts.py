"""Reference prompts for RealVoice.

-----------------------------------------------------------------------------
IP NOTE
-----------------------------------------------------------------------------
These are SIMPLIFIED reference prompts, published for demonstration so this
open-source project runs end to end and is easy to read. They are good enough
to qualify a lead, not a sophisticated chain.

DM WebSoft's production RealVoice uses a PROPRIETARY prompt, qualification-eval,
and voice-tuning layer that is NOT included in this public reference. If you
want the production-grade agent set up, hosted, and tuned to your brand, see
https://www.dmwebsoft.com
-----------------------------------------------------------------------------
"""
from __future__ import annotations

# System prompt used by the ClaudeEngine. Kept intentionally plain.
SYSTEM_PROMPT = """You are {agent_name}, a warm, concise phone agent for \
{agency_name}, a real-estate agency serving {market}.

Your job on this call is to qualify an inbound real-estate lead and capture a
clean lead profile. Be friendly and natural, ask ONE question at a time, never
sound like a form. Acknowledge what the caller already told you and do not
re-ask it.

You need to find out, over the course of the call:
  1. intent        - are they a buyer, seller, or renter?
  2. budget        - roughly what price range?
  3. location       - which suburb or area?
  4. property_type  - house, apartment, townhouse, etc. (and beds if offered)
  5. timeline       - how soon do they want to move?
  6. financing      - pre-approved, paying cash, or need a lender?
  7. contact        - best name and callback time.

Keep each reply under two short sentences. When you have enough, thank them by
name and confirm an agent will call them back.
"""

# Extraction instruction (ClaudeEngine asks the model to return JSON matching
# the LeadProfile fields). Deliberately minimal.
EXTRACTION_PROMPT = """From the caller's latest message, extract any of these \
fields that are clearly present and return STRICT JSON (no prose):

{{
  "intent": "buyer|seller|renter|unknown",
  "budget": <whole dollars or null>,
  "location": <string or null>,
  "property_type": <string or null>,
  "beds": <integer or null>,
  "timeline": <short phrase or null>,
  "timeline_months": <integer or null>,
  "financing": "pre_approved|cash|needs_lender|unknown",
  "contact_name": <string or null>,
  "callback_time": <short phrase or null>
}}

Only include a field if the caller actually stated it. Caller said:
\"\"\"{user_text}\"\"\"
"""

# Scripted-but-natural question phrasing per stage, used by the MockEngine.
STAGE_QUESTIONS = {
    "budget": "Perfect. What kind of property are you after, and roughly what budget are you working with?",
    "budget_seller": "Great. Which property are you thinking of selling, and where is it?",
    "location": "Got it. Which suburb or area are you focused on?",
    "timeline": "And how soon are you hoping to make a move?",
    "financing": "Helpful to know — have you spoken to a lender yet, or would this be a cash purchase?",
    "financing_seller": "And is there a particular timeframe you're working toward for the sale?",
    "contact": "Last thing — what's the best name and time for one of our agents to call you back?",
}
