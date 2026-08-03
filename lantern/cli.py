"""Lantern CLI entry point.

Run `lantern` from inside the folder you want to use as the desk. That
directory (captured once at startup) becomes the entire sandbox boundary for
the session.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from lantern import agent
from lantern import session as sess
from lantern import ui
from lantern.ui import Fore, Style

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def _print_pending(pending: dict) -> None:
    tag = ui.confidence_tag(pending.get("confidence", "MEDIUM"))
    print(f"\n{tag} {pending['message']}")
    if pending.get("consequence"):
        print(f"  {ui.colorize('Consequence:', Fore.RED, bold=True)} {pending['consequence']}")
    options = pending.get("options") or []
    if options:
        print(f"  {ui.colorize('Options:', Fore.YELLOW, bold=True)}")
        for i, opt in enumerate(options, 1):
            print(f"    {ui.colorize(str(i) + '.', Fore.YELLOW)} {opt}")
    print()


def _print_final(text: str) -> None:
    label = ui.colorize("Lantern:", Fore.MAGENTA, bold=True)
    print(f"\n{label} {text}\n")


def _make_client():
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print(
            ui.colorize(
                "ANTHROPIC_API_KEY is not set. Put it in a .env file or export it "
                "in your shell before running lantern.",
                Fore.RED,
            ),
            file=sys.stderr,
        )
        sys.exit(1)

    import anthropic
    return anthropic.Anthropic(api_key=api_key)


def _cmd_list(root: Path) -> None:
    summaries = sess.list_sessions(root)
    if not summaries:
        print("No saved sessions in this desk yet.")
        return
    for s in summaries:
        pending_flag = (
            ui.colorize(" (has a pending question)", Fore.YELLOW, bold=True)
            if s["has_pending"]
            else ""
        )
        print(f"{ui.colorize(s['id'], Fore.CYAN)}  updated {s['updated_at']}{pending_flag}")
        if s["last_user_message"]:
            print(f"    last: {s['last_user_message']}")


def _repl(client, root: Path, session: dict) -> None:
    print(ui.colorize(f"Lantern desk: {root}", Fore.BLUE))
    print(f"Session: {session['id']}  (resume later with: lantern --resume {session['id']})")
    print("Type 'exit' or 'quit' to stop.\n")

    you_prompt = ui.colorize("You: ", Fore.GREEN, bold=True)
    answer_prompt = ui.colorize("Your answer: ", Fore.YELLOW, bold=True)

    while True:
        if session.get("pending"):
            pending = session["pending"]
            _print_pending(pending)
            try:
                answer = input(answer_prompt).strip()
            except (EOFError, KeyboardInterrupt):
                print("\nSession saved. Resume later with the command above.")
                return
            if answer.lower() in ("exit", "quit"):
                print("Session saved with the question still pending.")
                return
            with ui.Spinner("Lantern is thinking"):
                result = agent.resolve_pending_answer(client, root, session, answer)
        else:
            try:
                user_text = input(you_prompt).strip()
            except (EOFError, KeyboardInterrupt):
                print("\nSession saved. Resume later with the command above.")
                return
            if not user_text:
                continue
            if user_text.lower() in ("exit", "quit"):
                print("Session saved.")
                return
            with ui.Spinner("Lantern is thinking"):
                result = agent.run_turn(client, root, session, user_text)

        if result["type"] == "pending":
            continue  # loop back around and print the new pending question
        _print_final(result["text"])


def main() -> None:
    parser = argparse.ArgumentParser(prog="lantern", description="Lantern editorial desk assistant")
    parser.add_argument("--resume", metavar="SESSION_ID", help="Resume a saved session by id")
    parser.add_argument("--list", action="store_true", help="List saved sessions in this desk")
    args = parser.parse_args()

    root = Path.cwd().resolve()

    if args.list:
        _cmd_list(root)
        return

    client = _make_client()

    if args.resume:
        try:
            session = sess.load_session(root, args.resume)
        except FileNotFoundError:
            print(
                ui.colorize(f"No session '{args.resume}' found in this desk.", Fore.RED),
                file=sys.stderr,
            )
            sys.exit(1)
    else:
        session = sess.new_session(root)
        sess.save_session(root, session)

    _repl(client, root, session)


if __name__ == "__main__":
    main()
