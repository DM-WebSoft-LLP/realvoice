"""The qualification agent: a deterministic stage machine.

The agent drives a call through stages (greeting -> intent -> budget ->
location -> timeline -> financing -> contact -> wrap-up). Each caller turn is
fed to an :class:`~realvoice.engine.Engine` which both extracts fields and
phrases the next question. Stages whose fields are already filled are skipped,
so a caller who volunteers several facts at once is handled gracefully.
"""
from __future__ import annotations

from typing import List, Optional, Tuple

from realvoice.engine import Engine, MockEngine
from realvoice.qualify import LeadProfile

# Order of the question stages after the greeting.
STAGES = ["intent", "budget", "location", "timeline", "financing", "contact"]


class QualificationAgent:
    def __init__(
        self,
        config: dict,
        engine: Optional[Engine] = None,
        profile: Optional[LeadProfile] = None,
    ) -> None:
        self.config = config
        self.engine = engine or MockEngine(config)
        self.profile = profile or LeadProfile()
        self.transcript: List[Tuple[str, str]] = []
        self._done = False
        self._greeted = False

    # -- stage completion checks ----------------------------------------

    def _answered(self, stage: str) -> bool:
        p = self.profile
        if stage == "intent":
            return p.intent != "unknown"
        if stage == "budget":
            # Sellers may not state a budget; property/location is enough.
            if p.intent == "seller":
                return p.property_type is not None or p.location is not None
            return p.budget is not None
        if stage == "location":
            return bool(p.location)
        if stage == "timeline":
            return bool(p.timeline)
        if stage == "financing":
            # Financing is a buyer/renter concept; skip it for sellers.
            if p.intent == "seller":
                return True
            return p.financing != "unknown"
        if stage == "contact":
            return bool(p.contact_name)
        return False

    def _next_stage(self) -> Optional[str]:
        for stage in STAGES:
            if not self._answered(stage):
                return stage
        return None

    # -- public API ------------------------------------------------------

    def greeting(self) -> str:
        self._greeted = True
        line = self.config.get("greeting", "Hi, how can I help with your property search?")
        text = line.format(
            agent_name=self.config.get("agent_name", "Ava"),
            agency_name=self.config.get("agency_name", "Skyline Realty"),
            market=self.config.get("market", "Melbourne"),
        )
        self.transcript.append(("agent", text))
        return text

    def respond(self, user_text: str) -> str:
        """Record the caller turn, update the profile, return the next line."""
        self.transcript.append(("caller", user_text))
        self.engine.extract(self.profile, user_text)

        stage = self._next_stage()
        if stage is None:
            reply = self._wrap_up()
        else:
            reply = self.engine.phrase(stage, self.profile, self.config)

        self.transcript.append(("agent", reply))
        return reply

    def _wrap_up(self) -> str:
        self._done = True
        closing = self.config.get(
            "closing",
            "Thanks {contact_name}, an agent will call you back {callback_time}.",
        )
        return closing.format(
            contact_name=self.profile.contact_name or "there",
            callback_time=self.profile.callback_time or "shortly",
            market=self.config.get("market", "Melbourne"),
            agency_name=self.config.get("agency_name", "Skyline Realty"),
            agent_name=self.config.get("agent_name", "Ava"),
        )

    def is_done(self) -> bool:
        return self._done

    def result(self) -> LeadProfile:
        return self.profile
