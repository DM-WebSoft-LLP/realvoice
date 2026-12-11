"""Lead profile model, scoring, and serialization.

The :class:`LeadProfile` is the structured output of a qualifying call. It is
plain stdlib (dataclasses + json) so it works on Python 3.9 with zero extra
dependencies.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

# Fields that count toward "completeness" and their point weights (max 100).
_WEIGHTS = {
    "intent": 15,
    "budget": 20,
    "location": 15,
    "property_type": 5,
    "timeline": 15,
    "financing": 15,
    "contact_name": 10,
    "callback_time": 5,
}


@dataclass
class LeadProfile:
    """A real-estate lead captured turn by turn during a qualifying call."""

    intent: str = "unknown"  # buyer | seller | renter | unknown
    budget: Optional[int] = None  # whole dollars
    location: Optional[str] = None
    property_type: Optional[str] = None  # house | apartment | townhouse | ...
    beds: Optional[int] = None
    timeline: Optional[str] = None  # human phrase, e.g. "next month"
    timeline_months: Optional[int] = None  # normalized urgency in months
    financing: str = "unknown"  # pre_approved | cash | needs_lender | unknown
    contact_name: Optional[str] = None
    callback_time: Optional[str] = None
    notes: List[str] = field(default_factory=list)

    # -- helpers ---------------------------------------------------------

    def is_urgent(self) -> bool:
        """True when the lead wants to move within three months."""
        return self.timeline_months is not None and self.timeline_months <= 3

    def has_strong_financing(self) -> bool:
        return self.financing in ("pre_approved", "cash")

    def budget_display(self) -> str:
        if self.budget is None:
            return "—"
        if self.budget >= 1_000_000:
            return f"${self.budget / 1_000_000:.2f}M".replace(".00M", "M")
        if self.budget >= 1_000:
            return f"${self.budget / 1_000:.0f}k"
        return f"${self.budget}"

    # -- scoring ---------------------------------------------------------

    def score(self) -> Tuple[str, int]:
        """Return a ``(temperature, points)`` tuple.

        Points (0-100) measure how complete the profile is. The temperature
        label layers in buying signals: a lead with a budget, an urgent
        timeline (<3 months) and clear financing is "hot".
        """
        points = 0
        if self.intent and self.intent != "unknown":
            points += _WEIGHTS["intent"]
        if self.budget is not None:
            points += _WEIGHTS["budget"]
        if self.location:
            points += _WEIGHTS["location"]
        if self.property_type:
            points += _WEIGHTS["property_type"]
        if self.timeline:
            points += _WEIGHTS["timeline"]
        if self.financing and self.financing != "unknown":
            points += _WEIGHTS["financing"]
        if self.contact_name:
            points += _WEIGHTS["contact_name"]
        if self.callback_time:
            points += _WEIGHTS["callback_time"]

        hot = (
            points >= 70
            and self.budget is not None
            and self.is_urgent()
            and self.has_strong_financing()
        )
        if hot:
            return "hot", points
        if points >= 45:
            return "warm", points
        return "cold", points

    # -- next best action ------------------------------------------------

    def recommended_action(self) -> Tuple[str, str]:
        """Return a ``(priority, action)`` recommendation for the agent.

        ``priority`` is ``now`` | ``today`` | ``nurture``. ``action`` is one
        short, concrete next step phrased for a human agent. For a warm lead
        it names the single biggest gap still holding the lead back, so the
        agent knows exactly what to ask on the follow-up.
        """
        temperature, _ = self.score()
        name = self.contact_name or "the caller"

        if temperature == "hot":
            when = self.callback_time or "within the hour"
            return "now", (
                f"Call {name} back {when} — hot lead, strong financing and "
                "ready to move."
            )

        if temperature == "warm":
            if self.budget is None:
                return "today", (
                    f"Follow up with {name} today to confirm budget, then "
                    "send matching listings."
                )
            if self.financing == "unknown":
                return "today", (
                    f"Follow up with {name} today to check financing, then "
                    "book a viewing."
                )
            if not self.location:
                return "today", (
                    f"Follow up with {name} today to pin down preferred "
                    "areas, then send matching listings."
                )
            return "today", (
                f"Send {name} listings that match their brief and offer a "
                "viewing this week."
            )

        # cold
        if self.intent == "seller":
            return "nurture", (
                f"Add {name} to the seller nurture list and send a free "
                "appraisal offer."
            )
        return "nurture", (
            f"Add {name} to the buyer nurture drip and re-engage when "
            "they're closer to moving."
        )

    # -- serialization ---------------------------------------------------

    def to_dict(self) -> dict:
        temperature, points = self.score()
        priority, action = self.recommended_action()
        return {
            "intent": self.intent,
            "budget": self.budget,
            "budget_display": self.budget_display(),
            "location": self.location,
            "property_type": self.property_type,
            "beds": self.beds,
            "timeline": self.timeline,
            "timeline_months": self.timeline_months,
            "financing": self.financing,
            "contact_name": self.contact_name,
            "callback_time": self.callback_time,
            "notes": list(self.notes),
            "score": points,
            "temperature": temperature,
            "recommended_priority": priority,
            "recommended_action": action,
        }

    def to_json(self, indent: Optional[int] = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    def summary(self) -> str:
        """Human-readable multi-line lead card."""
        temperature, points = self.score()
        beds = f"{self.beds}-bed " if self.beds else ""
        prop = self.property_type or "property"
        lines = [
            "  Lead Card",
            "  ---------",
            f"  Temperature : {temperature.upper()}  ({points}/100)",
            f"  Intent      : {self.intent}",
            f"  Looking for : {beds}{prop}",
            f"  Budget      : {self.budget_display()}",
            f"  Location    : {self.location or '—'}",
            f"  Timeline    : {self.timeline or '—'}",
            f"  Financing   : {self.financing}",
            f"  Contact     : {self.contact_name or '—'}",
            f"  Callback    : {self.callback_time or '—'}",
        ]
        if self.notes:
            lines.append(f"  Notes       : {'; '.join(self.notes)}")
        priority, action = self.recommended_action()
        lines.append(f"  Next step   : [{priority.upper()}] {action}")
        return "\n".join(lines)
