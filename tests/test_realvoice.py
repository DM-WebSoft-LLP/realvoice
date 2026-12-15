"""Tests for RealVoice — all pass on stdlib Python 3.9+ in mock mode.

Runnable two ways:
    python3 -m pytest tests/
    python3 tests/test_realvoice.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

# Make the repo root importable when run directly.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from realvoice import __version__
from realvoice.agent import QualificationAgent
from realvoice.config import load_config
from realvoice.engine import MockEngine, get_engine
from realvoice.qualify import LeadProfile
from realvoice.store import save_lead


class TestVersion(unittest.TestCase):
    def test_version_string(self):
        self.assertEqual(__version__, "0.1.0")


class TestExtraction(unittest.TestCase):
    def setUp(self):
        self.engine = MockEngine(load_config("does-not-exist.json"))

    def _extract(self, text, profile=None):
        profile = profile or LeadProfile()
        self.engine.extract(profile, text)
        return profile

    def test_intent_buyer(self):
        self.assertEqual(self._extract("I'm looking to buy a place").intent, "buyer")

    def test_intent_seller(self):
        self.assertEqual(self._extract("I want to sell my home").intent, "seller")

    def test_intent_renter(self):
        self.assertEqual(self._extract("just looking to rent").intent, "renter")

    def test_budget_k_suffix(self):
        self.assertEqual(self._extract("around 950k").budget, 950_000)

    def test_budget_million(self):
        self.assertEqual(self._extract("up to 1.2 million").budget, 1_200_000)

    def test_budget_plain_number(self):
        self.assertEqual(self._extract("my budget is 700000").budget, 700_000)

    def test_beds(self):
        self.assertEqual(self._extract("a 3-bedroom house").beds, 3)
        self.assertEqual(self._extract("looking for a two bedroom unit").beds, 2)

    def test_property_type(self):
        self.assertEqual(self._extract("a nice townhouse").property_type, "townhouse")

    def test_location_known_suburb(self):
        self.assertEqual(self._extract("somewhere in Brunswick").location, "Brunswick")

    def test_timeline_urgent(self):
        p = self._extract("we want to move next month")
        self.assertEqual(p.timeline_months, 1)
        self.assertTrue(p.is_urgent())

    def test_timeline_browsing(self):
        p = self._extract("honestly just looking for now")
        self.assertFalse(p.is_urgent())

    def test_financing_preapproved(self):
        self.assertEqual(self._extract("we're pre-approved").financing, "pre_approved")

    def test_financing_cash(self):
        self.assertEqual(self._extract("it'll be a cash purchase").financing, "cash")

    def test_name(self):
        self.assertEqual(self._extract("my name is Daniel Okafor").contact_name, "Daniel Okafor")

    def test_multiple_facts_one_turn(self):
        p = self._extract("I'm buying a 4 bedroom house around 1.1m in Fitzroy")
        self.assertEqual(p.intent, "buyer")
        self.assertEqual(p.beds, 4)
        self.assertEqual(p.budget, 1_100_000)
        self.assertEqual(p.property_type, "house")
        self.assertEqual(p.location, "Fitzroy")


class TestScoring(unittest.TestCase):
    def test_hot_lead(self):
        p = LeadProfile(
            intent="buyer", budget=950_000, location="Brunswick",
            property_type="house", beds=3, timeline="next month",
            timeline_months=1, financing="pre_approved",
            contact_name="Daniel Okafor", callback_time="this evening",
        )
        temp, score = p.score()
        self.assertEqual(temp, "hot")
        self.assertEqual(score, 100)

    def test_cold_lead(self):
        p = LeadProfile(intent="buyer")
        temp, score = p.score()
        self.assertEqual(temp, "cold")
        self.assertLess(score, 45)

    def test_warm_not_hot_without_financing(self):
        p = LeadProfile(
            intent="buyer", budget=800_000, location="Carlton",
            timeline="next month", timeline_months=1,
        )
        temp, _ = p.score()
        self.assertEqual(temp, "warm")


class TestRecommendedAction(unittest.TestCase):
    def _hot(self):
        return LeadProfile(
            intent="buyer", budget=950_000, location="Brunswick",
            property_type="house", beds=3, timeline="next month",
            timeline_months=1, financing="pre_approved",
            contact_name="Daniel Okafor", callback_time="this evening",
        )

    def test_hot_lead_is_call_now(self):
        priority, action = self._hot().recommended_action()
        self.assertEqual(priority, "now")
        self.assertIn("Daniel Okafor", action)
        self.assertIn("this evening", action)

    def test_cold_buyer_goes_to_nurture(self):
        priority, action = LeadProfile(intent="buyer").recommended_action()
        self.assertEqual(priority, "nurture")
        self.assertIn("drip", action)

    def test_cold_seller_gets_appraisal_offer(self):
        priority, action = LeadProfile(intent="seller").recommended_action()
        self.assertEqual(priority, "nurture")
        self.assertIn("appraisal", action)

    def test_warm_lead_names_biggest_gap(self):
        # Warm (>=45) but no budget captured -> should ask for budget first.
        p = LeadProfile(
            intent="buyer", location="Carlton", timeline="next month",
            timeline_months=1, financing="pre_approved",
            contact_name="Priya Shah",
        )
        self.assertEqual(p.score()[0], "warm")
        priority, action = p.recommended_action()
        self.assertEqual(priority, "today")
        self.assertIn("budget", action.lower())

    def test_action_in_serialized_card(self):
        data = self._hot().to_dict()
        self.assertEqual(data["recommended_priority"], "now")
        self.assertIn("recommended_action", data)
        self.assertIn("[NOW]", self._hot().summary())

    def test_warm_action_names_timeline_gap(self):
        # Warm lead missing only timeline -> next step should name timeline,
        # since timeline (weight 15) is the biggest remaining gap.
        p = LeadProfile(
            intent="buyer", budget=800_000, location="Carlton",
            financing="pre_approved", contact_name="Mara Lund",
        )
        self.assertEqual(p.score()[0], "warm")
        priority, action = p.recommended_action()
        self.assertEqual(priority, "today")
        self.assertIn("timeline", action.lower())


class TestMissingFields(unittest.TestCase):
    def test_ranked_by_weight(self):
        # budget (20) outranks property_type (5); both are missing here.
        p = LeadProfile(intent="buyer", location="Carlton")
        gaps = [name for name, _ in p.missing_fields()]
        self.assertIn("budget", gaps)
        self.assertIn("property_type", gaps)
        self.assertLess(gaps.index("budget"), gaps.index("property_type"))

    def test_captured_fields_drop_out(self):
        p = LeadProfile(intent="buyer", budget=650_000)
        names = [name for name, _ in p.missing_fields()]
        self.assertNotIn("intent", names)
        self.assertNotIn("budget", names)

    def test_complete_profile_has_no_gaps(self):
        p = LeadProfile(
            intent="buyer", budget=950_000, location="Brunswick",
            property_type="house", beds=3, timeline="next month",
            timeline_months=1, financing="pre_approved",
            contact_name="Daniel Okafor", callback_time="this evening",
        )
        self.assertEqual(p.missing_fields(), [])

    def test_missing_fields_in_serialized_card(self):
        data = LeadProfile(intent="buyer").to_dict()
        self.assertIn("missing_fields", data)
        self.assertIn("budget", data["missing_fields"])


class TestAgentFlow(unittest.TestCase):
    def test_full_flow_qualifies_hot(self):
        config = load_config("none.json")
        agent = QualificationAgent(config, MockEngine(config))
        agent.greeting()
        agent.respond("I'm looking to buy a 3 bedroom house around 950k")
        agent.respond("in Brunswick")
        agent.respond("hopefully within the next month")
        agent.respond("we're pre-approved")
        agent.respond("I'm Daniel Okafor, call me this evening")
        self.assertTrue(agent.is_done())
        temp, _ = agent.result().score()
        self.assertEqual(temp, "hot")

    def test_skips_answered_questions(self):
        config = load_config("none.json")
        agent = QualificationAgent(config, MockEngine(config))
        agent.greeting()
        # Volunteer intent + budget + location at once.
        agent.respond("buying a house around 800k in Richmond")
        # Next question should be about timeline, not budget or location.
        p = agent.result()
        self.assertEqual(p.location, "Richmond")
        self.assertIsNotNone(p.budget)


class TestStore(unittest.TestCase):
    def test_save_lead_writes_files(self):
        p = LeadProfile(intent="buyer", budget=650_000, contact_name="Sam Lee")
        with tempfile.TemporaryDirectory() as tmp:
            card_path, lead_id = save_lead(p, base_dir=tmp)
            self.assertTrue(os.path.exists(card_path))
            with open(card_path) as fh:
                data = json.load(fh)
            self.assertEqual(data["intent"], "buyer")
            self.assertEqual(data["id"], lead_id)
            self.assertTrue(os.path.exists(os.path.join(tmp, "leads.jsonl")))


class TestEngineSelection(unittest.TestCase):
    def test_get_engine_returns_mock_without_key(self):
        # Ensure no key is seen for this check.
        saved = os.environ.pop("ANTHROPIC_API_KEY", None)
        try:
            engine = get_engine(load_config("none.json"))
            self.assertIsInstance(engine, MockEngine)
        finally:
            if saved is not None:
                os.environ["ANTHROPIC_API_KEY"] = saved


if __name__ == "__main__":
    unittest.main(verbosity=2)
