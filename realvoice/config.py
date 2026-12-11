"""Configuration loading for RealVoice.

Defaults -> optional ``realvoice.config.json`` -> environment overrides.
Pure stdlib so it loads with no third-party packages.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict

DEFAULTS: Dict[str, Any] = {
    "agency_name": "Skyline Realty",
    "agent_name": "Ava",
    "market": "Melbourne",
    "greeting": (
        "Hi, you've reached {agent_name} at {agency_name} — we help buyers and "
        "sellers across {market}. I can get you to the right agent fast. "
        "To start, are you looking to buy, sell, or rent?"
    ),
    "closing": (
        "Brilliant, {contact_name}. I've got what I need — one of our {market} "
        "specialists will call you {callback_time}. Thanks so much for calling, "
        "and have a great day!"
    ),
    # Known suburbs help the mock engine recognise a location.
    "suburbs": [
        "Brunswick", "Fitzroy", "Carlton", "Richmond", "St Kilda",
        "Footscray", "Prahran", "Collingwood", "Northcote", "Docklands",
        "South Yarra", "Hawthorn", "Brighton", "Preston", "Coburg",
    ],
    # The qualifying questions, in order (for reference / config surface).
    "questions": [
        "Are you looking to buy, sell, or rent?",
        "What kind of property and what budget?",
        "Which suburb or area?",
        "How soon do you want to move?",
        "Have you spoken to a lender, or paying cash?",
        "Best name and callback time?",
    ],
}

# Map config keys to environment variable names for simple overrides.
_ENV_OVERRIDES = {
    "agency_name": "REALVOICE_AGENCY_NAME",
    "agent_name": "REALVOICE_AGENT_NAME",
    "market": "REALVOICE_MARKET",
}

DEFAULT_CONFIG_PATH = "realvoice.config.json"


def load_config(path: str = DEFAULT_CONFIG_PATH) -> Dict[str, Any]:
    """Load configuration, layering file and environment over the defaults."""
    config: Dict[str, Any] = dict(DEFAULTS)

    if path and os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                file_config = json.load(fh)
            if isinstance(file_config, dict):
                config.update(file_config)
        except (OSError, ValueError) as exc:  # pragma: no cover - defensive
            print(f"[config] Could not read {path}: {exc}. Using defaults.")

    for key, env_name in _ENV_OVERRIDES.items():
        env_value = os.environ.get(env_name)
        if env_value:
            config[key] = env_value

    return config
