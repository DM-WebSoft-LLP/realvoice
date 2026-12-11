"""Command-line interface for RealVoice.

Subcommands: demo, chat, serve, call, plus --version.
Everything except ``serve``/``call`` runs on bare stdlib Python 3.9+.
"""
from __future__ import annotations

import argparse
import sys

from realvoice import __version__
from realvoice.agent import QualificationAgent
from realvoice.config import load_config
from realvoice.engine import MockEngine, get_engine
from realvoice.store import save_lead

# A realistic, deterministic buyer persona for the `demo` command.
DEMO_SCRIPT = [
    "Hi there — I saw one of your listings online and wanted to find out more. "
    "I'm looking to buy, actually.",
    "We're after a 3-bedroom house, ideally something around 950k.",
    "Mostly focused on Brunswick, or somewhere close to it.",
    "We'd love to move pretty quickly — within the next month if we can.",
    "Yeah, we're already pre-approved with our bank.",
    "Sure — it's Daniel Okafor. You can call me this evening, after 6 is best.",
]

_RULE = "=" * 64


def _print_turn(speaker: str, text: str) -> None:
    label = "Agent " if speaker == "agent" else "Caller"
    print(f"  {label} | {text}")
    print()


def cmd_demo(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    engine = MockEngine(config)
    print(_RULE)
    print(f"  RealVoice demo call  —  {config['agency_name']} ({config['market']})")
    print(f"  Engine: {engine.name} (deterministic, zero API keys)")
    print(_RULE)
    print()

    agent = QualificationAgent(config, engine)
    _print_turn("agent", agent.greeting())

    for caller_line in DEMO_SCRIPT:
        _print_turn("caller", caller_line)
        reply = agent.respond(caller_line)
        _print_turn("agent", reply)
        if agent.is_done():
            break

    profile = agent.result()
    print(_RULE)
    print(profile.summary())
    print(_RULE)
    print()

    card_path, lead_id = save_lead(profile, base_dir=args.leads_dir)
    print(f"  Lead {lead_id} saved to {card_path}")
    print(f"  Appended to {args.leads_dir}/leads.jsonl")
    return 0


def cmd_chat(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    engine = get_engine(config)
    agent = QualificationAgent(config, engine)

    print()
    print("RealVoice interactive qualifying call. Type as the lead would speak.")
    print("(Ctrl-C or an empty line to end early.)")
    print()

    print(f"Agent  > {agent.greeting()}")
    try:
        while not agent.is_done():
            try:
                user_text = input("You    > ").strip()
            except EOFError:
                break
            if not user_text:
                break
            reply = agent.respond(user_text)
            print(f"Agent  > {reply}")
    except KeyboardInterrupt:
        print("\n(ended)")

    profile = agent.result()
    print()
    print(profile.summary())
    card_path, lead_id = save_lead(profile, base_dir=args.leads_dir)
    print()
    print(f"Saved lead {lead_id} to {card_path}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    try:
        from realvoice.server import run
    except Exception as exc:  # pragma: no cover
        print(f"Could not start server: {exc}")
        return 1
    try:
        run(port=args.port, config=config)
    except RuntimeError as exc:
        print(f"\n{exc}\n")
        print("Install the optional server dependencies with:")
        print("    pip install flask twilio")
        return 1
    return 0


def cmd_call(args: argparse.Namespace) -> int:
    from realvoice.telephony import place_call

    try:
        sid = place_call(to=args.to, from_=args.from_, base_url=args.base_url)
    except RuntimeError as exc:
        print(f"\n{exc}\n")
        print("Outbound calling needs Twilio credentials and a public URL:")
        print("    export TWILIO_ACCOUNT_SID=ACxxxx")
        print("    export TWILIO_AUTH_TOKEN=xxxx")
        print("    export TWILIO_FROM_NUMBER=+1XXXXXXXXXX")
        print("    export PUBLIC_BASE_URL=https://your-public-host")
        print("    pip install twilio")
        return 1
    print(f"Outbound call started. Call SID: {sid}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="realvoice",
        description="RealVoice — a free AI voice agent that qualifies "
                    "real-estate leads. A free AI Pod by DMAI (DM WebSoft).",
    )
    parser.add_argument(
        "--version", action="version", version=f"RealVoice {__version__}"
    )
    parser.add_argument(
        "--config", default="realvoice.config.json",
        help="Path to a config JSON file (optional).",
    )
    parser.add_argument(
        "--leads-dir", default="leads",
        help="Directory to save captured lead cards (default: leads/).",
    )

    sub = parser.add_subparsers(dest="command")

    p_demo = sub.add_parser("demo", help="Run a scripted qualifying call (no keys needed).")
    p_demo.set_defaults(func=cmd_demo)

    p_chat = sub.add_parser("chat", help="Qualify interactively; you type as the lead.")
    p_chat.set_defaults(func=cmd_chat)

    p_serve = sub.add_parser("serve", help="Start the Twilio webhook server (needs flask).")
    p_serve.add_argument("--port", type=int, default=5000)
    p_serve.set_defaults(func=cmd_serve)

    p_call = sub.add_parser("call", help="Place an outbound call (needs twilio + creds).")
    p_call.add_argument("--to", required=True, help="Destination number, e.g. +14155550123")
    p_call.add_argument("--from", dest="from_", default=None, help="Your Twilio number.")
    p_call.add_argument("--base-url", default=None, help="Public base URL of your server.")
    p_call.set_defaults(func=cmd_call)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        # Default to the demo so `python3 -m realvoice` does something useful.
        return cmd_demo(args)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
