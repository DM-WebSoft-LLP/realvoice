"""Flask webhook server for Twilio voice calls.

Guarded so importing the package never requires Flask. A session dict keyed by
Twilio's ``CallSid`` keeps one :class:`QualificationAgent` per live call.

Routes:
  * ``POST/GET /voice``  - call entry; greets the caller and gathers speech.
  * ``POST     /gather`` - each turn; feeds speech to the agent, replies.
  * ``GET      /status`` - health check.
"""
from __future__ import annotations

from typing import Dict

from realvoice import telephony
from realvoice.agent import QualificationAgent
from realvoice.config import load_config
from realvoice.engine import get_engine
from realvoice.store import save_lead


def create_app(config: dict = None):
    """Build and return the Flask app. Raises a clear error if Flask is absent."""
    try:
        from flask import Flask, request
    except ImportError as exc:  # pragma: no cover - needs Flask
        raise RuntimeError(
            "The 'flask' package is not installed. Install it with "
            "`pip install flask` to run the webhook server."
        ) from exc

    config = config or load_config()
    engine = get_engine(config)
    app = Flask(__name__)

    sessions: Dict[str, QualificationAgent] = {}

    @app.route("/voice", methods=["POST", "GET"])
    def voice():
        call_sid = request.values.get("CallSid", "local-call")
        agent = QualificationAgent(config, engine)
        sessions[call_sid] = agent
        greeting = agent.greeting()
        return (
            telephony.gather_twiml(greeting, action="/gather"),
            200,
            {"Content-Type": "text/xml"},
        )

    @app.route("/gather", methods=["POST"])
    def gather():
        call_sid = request.values.get("CallSid", "local-call")
        speech = (request.values.get("SpeechResult") or "").strip()
        agent = sessions.get(call_sid)
        if agent is None:
            agent = QualificationAgent(config, engine)
            sessions[call_sid] = agent
            greeting = agent.greeting()
            return (
                telephony.gather_twiml(greeting, action="/gather"),
                200,
                {"Content-Type": "text/xml"},
            )

        if not speech:
            # Caller stayed silent; gently re-prompt.
            return (
                telephony.gather_twiml(
                    "Sorry, I didn't catch that. Could you say that again?",
                    action="/gather",
                ),
                200,
                {"Content-Type": "text/xml"},
            )

        reply = agent.respond(speech)
        if agent.is_done():
            card_path, lead_id = save_lead(agent.result())
            print(f"[server] Lead {lead_id} saved to {card_path}")
            sessions.pop(call_sid, None)
            return (
                telephony.say_and_hangup(reply),
                200,
                {"Content-Type": "text/xml"},
            )

        return (
            telephony.gather_twiml(reply, action="/gather"),
            200,
            {"Content-Type": "text/xml"},
        )

    @app.route("/status", methods=["GET"])
    def status():
        return (
            {"status": "ok", "engine": engine.name, "active_calls": len(sessions)},
            200,
        )

    return app


def run(port: int = 5000, config: dict = None) -> None:
    app = create_app(config)
    print(f"[server] RealVoice webhook server listening on port {port}")
    print(f"[server] Point your Twilio number's voice webhook at <PUBLIC_URL>/voice")
    app.run(host="0.0.0.0", port=port)
