"""Dialog engines.

An ``Engine`` does two things:
  * ``extract(profile, user_text)`` - pull fields out of what the caller said.
  * ``phrase(stage, profile, config)`` - produce the agent's next line.

``MockEngine`` is pure stdlib (regex + keywords), deterministic, and needs no
network or API key. ``ClaudeEngine`` uses Anthropic's API when the SDK and a
key are available, and otherwise falls back to the mock.
"""
from __future__ import annotations

import os
import re
from typing import Optional

from realvoice import prompts
from realvoice.qualify import LeadProfile

# Model id used by ClaudeEngine when available.
CLAUDE_MODEL = "claude-sonnet-5-5"

_WORD_NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "a": 1, "an": 1, "studio": 0,
}


class Engine:
    """Interface for dialog engines."""

    name = "engine"

    def extract(self, profile: LeadProfile, user_text: str) -> None:
        raise NotImplementedError

    def phrase(self, stage: str, profile: LeadProfile, config: dict) -> str:
        raise NotImplementedError


# ---------------------------------------------------------------------------
# MockEngine
# ---------------------------------------------------------------------------


class MockEngine(Engine):
    """Deterministic, stdlib-only engine. Good for demos, tests, and offline."""

    name = "MockEngine"

    def __init__(self, config: Optional[dict] = None) -> None:
        self.config = config or {}

    # -- extraction ------------------------------------------------------

    def extract(self, profile: LeadProfile, user_text: str) -> None:
        text = user_text.strip()
        low = text.lower()

        self._extract_intent(profile, low)
        self._extract_property(profile, low)
        self._extract_beds(profile, low)
        self._extract_budget(profile, low)
        self._extract_location(profile, text, low)
        self._extract_timeline(profile, low)
        self._extract_financing(profile, low)
        self._extract_name(profile, text, low)
        self._extract_callback(profile, low)

    def _extract_intent(self, profile: LeadProfile, low: str) -> None:
        if profile.intent != "unknown":
            # Allow an explicit correction only, otherwise keep first signal.
            pass
        if re.search(r"\b(sell|selling|list(ing)? my|put .* on the market)\b", low):
            profile.intent = "seller"
        elif re.search(r"\b(rent|renting|lease|tenant)\b", low):
            profile.intent = "renter"
        elif re.search(r"\b(buy|buying|purchase|purchasing|looking (to buy|for a (home|house|place)))\b", low):
            profile.intent = "buyer"

    def _extract_property(self, profile: LeadProfile, low: str) -> None:
        for kind in ("townhouse", "apartment", "condo", "house", "unit",
                     "villa", "duplex", "land", "studio"):
            if re.search(r"\b" + kind + r"s?\b", low):
                profile.property_type = "apartment" if kind == "condo" else kind
                return

    def _extract_beds(self, profile: LeadProfile, low: str) -> None:
        m = re.search(
            r"\b(\d+|one|two|three|four|five|six)\s*[-\s]?(?:bed(?:room)?s?|br|bdr)\b",
            low,
        )
        if m:
            token = m.group(1)
            profile.beds = int(token) if token.isdigit() else _WORD_NUMBERS.get(token)

    def _extract_budget(self, profile: LeadProfile, low: str) -> None:
        if profile.budget is not None:
            return
        best = None
        # Match $650k, 650k, $650,000, 1.2m, 1.2 million, 700000, "950 k".
        for m in re.finditer(
            r"\$?\s*(\d[\d,]*(?:\.\d+)?)\s*(k|m|million|thousand|mil)?",
            low,
        ):
            raw, suffix = m.group(1), (m.group(2) or "")
            try:
                value = float(raw.replace(",", ""))
            except ValueError:
                continue
            if suffix in ("k", "thousand"):
                value *= 1_000
            elif suffix in ("m", "million", "mil"):
                value *= 1_000_000
            else:
                # No suffix: only treat as budget when clearly a price.
                had_dollar = m.group(0).strip().startswith("$")
                if not had_dollar and value < 1_000:
                    continue
            # Ignore bed counts / tiny numbers and absurd values.
            if value < 1_000 or value > 100_000_000:
                continue
            best = value if best is None else max(best, value)
        if best is not None:
            profile.budget = int(best)

    def _extract_location(self, profile: LeadProfile, text: str, low: str) -> None:
        if profile.location:
            return
        for suburb in self.config.get("suburbs", []):
            if re.search(r"\b" + re.escape(suburb.lower()) + r"\b", low):
                profile.location = suburb
                return
        # Fall back to "in/around/near <Capitalised Place>".
        m = re.search(
            r"\b(?:in|around|near|close to)\s+([A-Z][a-zA-Z]+(?:\s[A-Z][a-zA-Z]+)?)",
            text,
        )
        if m:
            profile.location = m.group(1).strip()

    def _extract_timeline(self, profile: LeadProfile, low: str) -> None:
        if profile.timeline:
            return
        table = [
            (r"\b(asap|immediately|right away|straight away|as soon as possible)\b", "as soon as possible", 0),
            (r"\b(this|next)\s+month\b", "within the next month", 1),
            (r"\b(a couple|couple)\s+of\s+months\b", "in a couple of months", 2),
            (r"\b(a few|few)\s+months\b", "in a few months", 3),
            (r"\b(\d+)\s+months?\b", None, None),
            (r"\b(this|next)\s+quarter\b", "this quarter", 3),
            (r"\b(6|six)\s+months\b", "in about six months", 6),
            (r"\bthis year\b", "later this year", 9),
            (r"\bnext year\b", "next year", 12),
            (r"\b(just looking|browsing|no rush|no hurry|not in a hurry|early days|just starting)\b",
             "just browsing for now", 18),
        ]
        for pattern, phrase, months in table:
            m = re.search(pattern, low)
            if not m:
                continue
            if phrase is None:  # explicit "N months"
                months = int(m.group(1))
                phrase = f"in about {months} month" + ("s" if months != 1 else "")
            profile.timeline = phrase
            profile.timeline_months = months
            return

    def _extract_financing(self, profile: LeadProfile, low: str) -> None:
        if profile.financing != "unknown":
            return
        if re.search(r"\b(pre[\s-]?approved|preapproved|pre[\s-]?approval|approved with (?:my|our) bank)\b", low):
            profile.financing = "pre_approved"
        elif re.search(r"\b(cash|paying cash|all cash|no (?:loan|mortgage|finance) needed)\b", low):
            profile.financing = "cash"
        elif re.search(r"\b(need (?:a )?(?:loan|lender|mortgage|finance)|not (?:yet )?approved|haven'?t spoken to a lender|need financing)\b", low):
            profile.financing = "needs_lender"

    def _extract_name(self, profile: LeadProfile, text: str, low: str) -> None:
        if profile.contact_name:
            return
        # Prefix is case-insensitive; the captured name stays case-sensitive so
        # "I'm looking" does not look like a name.
        m = re.search(
            r"\b(?i:my name is|name's|i am|i'm|this is|it's|its|call me)\s+"
            r"([A-Z][a-z]+(?:\s[A-Z][a-z]+)?)",
            text,
        )
        if m:
            candidate = m.group(1).strip()
            # Avoid false positives like "I'm Looking".
            if candidate.lower() not in ("looking", "after", "hoping", "keen", "interested"):
                profile.contact_name = candidate

    def _extract_callback(self, profile: LeadProfile, low: str) -> None:
        if profile.callback_time:
            return
        found = []
        for pattern in [
            r"this (?:evening|morning|afternoon)",
            r"tonight",
            r"tomorrow(?: morning| afternoon| evening)?",
            r"after \d{1,2}(?:\s?[ap]\.?m\.?)?",
            r"before \d{1,2}(?:\s?[ap]\.?m\.?)?",
            r"\d{1,2}\s?[ap]\.?m\.?",
            r"\d{1,2}\s?o'?clock",
            r"this weekend",
            r"\bweekend\b",
            r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
        ]:
            m = re.search(pattern, low)
            if m:
                found.append(m.group(0).strip())
        if found:
            # De-duplicate while preserving order.
            seen = []
            for item in found:
                if item not in seen:
                    seen.append(item)
            profile.callback_time = ", ".join(seen[:2])

    # -- phrasing --------------------------------------------------------

    def phrase(self, stage: str, profile: LeadProfile, config: dict) -> str:
        if stage == "budget":
            if profile.intent == "seller":
                return prompts.STAGE_QUESTIONS["budget_seller"]
            if profile.property_type and profile.beds is None:
                return (
                    f"Nice — a {profile.property_type}. Roughly what budget are "
                    "you working with?"
                )
            if profile.property_type:
                return (
                    f"A {profile.beds}-bed {profile.property_type}, lovely. "
                    "Roughly what budget are you working with?"
                )
            return prompts.STAGE_QUESTIONS["budget"]
        if stage == "location":
            return prompts.STAGE_QUESTIONS["location"]
        if stage == "timeline":
            return prompts.STAGE_QUESTIONS["timeline"]
        if stage == "financing":
            if profile.intent == "seller":
                return prompts.STAGE_QUESTIONS["financing_seller"]
            return prompts.STAGE_QUESTIONS["financing"]
        if stage == "contact":
            return prompts.STAGE_QUESTIONS["contact"]
        return "Thanks — anything else I can note for the agent?"


# ---------------------------------------------------------------------------
# ClaudeEngine (guarded import)
# ---------------------------------------------------------------------------


class ClaudeEngine(Engine):
    """Uses Anthropic's API. Falls back to the mock if the SDK/key is missing."""

    name = "ClaudeEngine"

    def __init__(self, config: Optional[dict] = None) -> None:
        self.config = config or {}
        self._fallback = MockEngine(config)
        self._client = None
        try:
            import anthropic  # noqa: F401  (guarded, lazy)

            self._client = anthropic.Anthropic()
        except Exception as exc:  # pragma: no cover - needs real SDK/key
            print(f"[engine] Anthropic SDK unavailable ({exc}); using mock extraction.")
            self._client = None

    def extract(self, profile: LeadProfile, user_text: str) -> None:
        # Always run the deterministic extractor first so we never regress.
        self._fallback.extract(profile, user_text)
        if self._client is None:
            return
        try:  # pragma: no cover - requires live API
            import json as _json

            msg = self._client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=400,
                messages=[{
                    "role": "user",
                    "content": prompts.EXTRACTION_PROMPT.format(user_text=user_text),
                }],
            )
            data = _json.loads(msg.content[0].text)
            for key, value in data.items():
                if value in (None, "", "unknown"):
                    continue
                if hasattr(profile, key):
                    setattr(profile, key, value)
        except Exception as exc:  # pragma: no cover
            print(f"[engine] Claude extraction failed ({exc}); kept mock result.")

    def phrase(self, stage: str, profile: LeadProfile, config: dict) -> str:
        if self._client is None:
            return self._fallback.phrase(stage, profile, config)
        try:  # pragma: no cover - requires live API
            system = prompts.SYSTEM_PROMPT.format(
                agent_name=config.get("agent_name", "Ava"),
                agency_name=config.get("agency_name", "Skyline Realty"),
                market=config.get("market", "Melbourne"),
            )
            known = profile.to_json(indent=None)
            msg = self._client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=120,
                system=system,
                messages=[{
                    "role": "user",
                    "content": (
                        f"Known so far: {known}. Ask the single best next "
                        f"question for stage '{stage}'. One short line only."
                    ),
                }],
            )
            return msg.content[0].text.strip()
        except Exception as exc:  # pragma: no cover
            print(f"[engine] Claude phrasing failed ({exc}); using mock line.")
            return self._fallback.phrase(stage, profile, config)


# ---------------------------------------------------------------------------
# Selection
# ---------------------------------------------------------------------------


def get_engine(config: Optional[dict] = None, prefer: Optional[str] = None) -> Engine:
    """Return the best available engine and print which one is active.

    Uses :class:`ClaudeEngine` only when ``ANTHROPIC_API_KEY`` is set AND the
    ``anthropic`` SDK imports. Otherwise returns :class:`MockEngine`.
    """
    config = config or {}
    if prefer == "mock":
        print("[engine] Using MockEngine (forced, stdlib-only, zero API calls).")
        return MockEngine(config)

    has_key = bool(os.environ.get("ANTHROPIC_API_KEY"))
    has_sdk = False
    try:
        import anthropic  # noqa: F401
        has_sdk = True
    except Exception:
        has_sdk = False

    if has_key and has_sdk:
        engine = ClaudeEngine(config)
        if engine._client is not None:
            print(f"[engine] Using ClaudeEngine (model {CLAUDE_MODEL}).")
            return engine
        print("[engine] Falling back to MockEngine.")
        return MockEngine(config)

    reason = []
    if not has_key:
        reason.append("no ANTHROPIC_API_KEY")
    if not has_sdk:
        reason.append("anthropic SDK not installed")
    print(f"[engine] Using MockEngine ({', '.join(reason)}).")
    return MockEngine(config)
