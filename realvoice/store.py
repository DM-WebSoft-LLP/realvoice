"""Persist qualified leads as JSON cards and an append-only JSONL log."""
from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Tuple

from realvoice.qualify import LeadProfile

DEFAULT_DIR = "leads"


def _ensure_dir(base_dir: str) -> None:
    os.makedirs(base_dir, exist_ok=True)


def new_lead_id() -> str:
    return "lead_" + datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:-3]


def save_lead(
    profile: LeadProfile,
    base_dir: str = DEFAULT_DIR,
    lead_id: str = "",
) -> Tuple[str, str]:
    """Write ``leads/<id>.json`` and append to ``leads/leads.jsonl``.

    Returns ``(card_path, lead_id)``.
    """
    _ensure_dir(base_dir)
    lead_id = lead_id or new_lead_id()

    record = {"id": lead_id, "captured_at": datetime.now().isoformat(timespec="seconds")}
    record.update(profile.to_dict())

    card_path = os.path.join(base_dir, f"{lead_id}.json")
    with open(card_path, "w", encoding="utf-8") as fh:
        json.dump(record, fh, indent=2)
        fh.write("\n")

    jsonl_path = os.path.join(base_dir, "leads.jsonl")
    with open(jsonl_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")

    return card_path, lead_id
