"""Twilio voice helpers.

The ``twilio`` import is guarded so importing this module (and the whole
package) never requires the SDK. TwiML is built with plain stdlib string
helpers so inbound call handling works even without the Twilio library; the
SDK is only needed to *place* an outbound call.
"""
from __future__ import annotations

import os
from xml.sax.saxutils import escape
from typing import Optional

# Default voice for <Say>. Twilio's Polly voices give a natural tone.
DEFAULT_VOICE = "Polly.Olivia-Neural"


def build_say(text: str, voice: str = DEFAULT_VOICE) -> str:
    return f'<Say voice="{escape(voice, {chr(34): "&quot;"})}">{escape(text)}</Say>'


def gather_twiml(
    prompt: str,
    action: str,
    voice: str = DEFAULT_VOICE,
    timeout: int = 5,
    speech_timeout: str = "auto",
) -> str:
    """TwiML that speaks ``prompt`` then gathers the caller's speech."""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f'<Gather input="speech" action="{escape(action)}" method="POST" '
        f'timeout="{timeout}" speechTimeout="{escape(speech_timeout)}">'
        f"{build_say(prompt, voice)}"
        "</Gather>"
        # If the caller says nothing, re-prompt by redirecting back.
        f'<Redirect method="POST">{escape(action)}</Redirect>'
        "</Response>"
    )


def say_and_hangup(text: str, voice: str = DEFAULT_VOICE) -> str:
    """TwiML that speaks a final line and ends the call."""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f"{build_say(text, voice)}"
        "<Hangup/>"
        "</Response>"
    )


def place_call(
    to: str,
    from_: Optional[str] = None,
    base_url: Optional[str] = None,
    account_sid: Optional[str] = None,
    auth_token: Optional[str] = None,
):
    """Place an outbound call via Twilio. Requires the ``twilio`` SDK + creds.

    The call's voice webhook points at ``<base_url>/voice`` so the same server
    drives inbound and outbound conversations.
    """
    account_sid = account_sid or os.environ.get("TWILIO_ACCOUNT_SID")
    auth_token = auth_token or os.environ.get("TWILIO_AUTH_TOKEN")
    from_ = from_ or os.environ.get("TWILIO_FROM_NUMBER")
    base_url = base_url or os.environ.get("PUBLIC_BASE_URL")

    missing = [
        n for n, v in [
            ("TWILIO_ACCOUNT_SID", account_sid),
            ("TWILIO_AUTH_TOKEN", auth_token),
            ("TWILIO_FROM_NUMBER", from_),
            ("PUBLIC_BASE_URL", base_url),
        ] if not v
    ]
    if missing:
        raise RuntimeError(
            "Missing required settings for an outbound call: "
            + ", ".join(missing)
            + ". Set them as environment variables (see .env.example)."
        )

    try:
        from twilio.rest import Client
    except ImportError as exc:  # pragma: no cover - needs SDK
        raise RuntimeError(
            "The 'twilio' package is not installed. Install it with "
            "`pip install twilio` to place outbound calls."
        ) from exc

    client = Client(account_sid, auth_token)
    call = client.calls.create(
        to=to,
        from_=from_,
        url=base_url.rstrip("/") + "/voice",
        method="POST",
    )
    return call.sid
