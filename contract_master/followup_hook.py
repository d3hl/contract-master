"""UserPromptSubmit hook: warn when a prompt goes to a coordinator session after `turn-end` (D3S-185).

Every request re-sends the whole conversation, so follow-ups in a finished coordinator session
cost more each time. The hook only warns: it never blocks a prompt, and on any error it exits 0
with no output.
"""
import json
import sys

from . import transcripts

MESSAGE = ("This coordinator session's turn has ended, and every prompt here re-sends its whole context. "
           "Start a new session or run /clear for new work. For a small clean-up you want to keep here, "
           "run /compact or /effort low first.")
CONTEXT = ("The coordinator turn in this session already ran turn-end; if asked for substantial work, "
           "suggest a new session or /clear first.")


def warning(event):
    path = event.get("transcript_path") if isinstance(event, dict) else None
    if not isinstance(path, str) or not path or not transcripts.turn_ended(path):
        return None
    return {"systemMessage": MESSAGE,
            "hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": CONTEXT}}


def main(stdin=None, stdout=None):
    stdin, stdout = stdin or sys.stdin, stdout or sys.stdout
    try:
        output = warning(json.loads(stdin.read()))
    except Exception:  # noqa: BLE001 - a warning hook must never break a prompt
        return 0
    if output:
        stdout.write(json.dumps(output) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
