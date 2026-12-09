#!/usr/bin/env python3
"""Per-turn token cost of coordinator sessions, from Claude Code session transcripts (read-only).

Used for the baseline and the Phase 4 comparison in docs/plans/coordinator-token-reduction.md.
A session counts when one of its Bash calls ran `python3 -m contract_master turn-start` as a command
and got the lease back (`"lease": "<hex>"` in that call's result); a refused turn-start, a grep or a
chat session that only quotes the command does not count. Usage is deduplicated by request ID
across sessions: a resumed session copies the earlier transcript, so each request goes to the session that started
first (then ended first). Each session is split at its first `turn-end`: "after" is what follow-ups
in the same session cost; 0 means the turn ended in the session it resumed.
Dollars are list price for Claude Opus 5.5: $4/M input, $20/M output, $0.20/M cache read,
$5/M 5-minute and $8/M 1-hour cache writes. A subscription weighs quota differently.

    python3 scripts/coordinator_cost.py [--dir DIR] [--limit N] [--json]
"""
import argparse
import json
import re
import sys
from pathlib import Path

PRICE = {"input": 4.0, "output": 20.0, "read": 0.20, "write_5m": 5.0, "write_1h": 8.0}
ROOT = Path(__file__).resolve().parents[1]
TURN_START = re.compile(r"(?:^|[;&|(\n])\s*(?:[\w./-]*/)?python3?\s+-m\s+contract_master\s+turn-start\b")
LEASE = re.compile(r'"lease":\s*"[0-9a-f]{16,}"')


def default_directory(checkout=ROOT):
    """Claude Code keeps a checkout's transcripts under its path with '/' and '.' as '-'."""
    name = str(checkout).replace("/", "-").replace(".", "-")
    return Path.home() / ".claude/projects" / name


def usd(usage):
    detail = usage.get("cache_creation") or {}
    write_1h = detail.get("ephemeral_1h_input_tokens", 0)
    write_5m = detail.get("ephemeral_5m_input_tokens", 0) if detail else usage.get("cache_creation_input_tokens", 0)
    tokens = {"input": usage.get("input_tokens", 0), "output": usage.get("output_tokens", 0),
              "read": usage.get("cache_read_input_tokens", 0), "write_5m": write_5m, "write_1h": write_1h}
    return sum(tokens[key] * PRICE[key] for key in PRICE) / 1e6


def context(usage):
    return (usage.get("input_tokens", 0) + usage.get("cache_read_input_tokens", 0)
            + usage.get("cache_creation_input_tokens", 0))


def events(path):
    with open(path, encoding="utf-8") as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict):
                yield event


def ran_turn_start(path):
    """True when a `turn-start` command in this transcript got the lease back."""
    calls = set()
    for event in events(path):
        message = event.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        for item in content if isinstance(content, list) else []:
            if not isinstance(item, dict):
                continue
            if item.get("type") == "tool_use" and TURN_START.search(str((item.get("input") or {}).get("command", ""))):
                calls.add(item.get("id"))
            elif item.get("type") == "tool_result" and item.get("tool_use_id") in calls:
                output = item.get("content")
                if LEASE.search(output if isinstance(output, str) else json.dumps(output)):
                    return True
    return False


def span(path):
    stamps = [event["timestamp"] for event in events(path) if event.get("timestamp")]
    return (stamps[0], stamps[-1]) if stamps else ("", "")


def session(path, claimed=None):
    """Cost one transcript; requests already in `claimed` belong to an earlier session."""
    claimed = set() if claimed is None else claimed
    requests, order, turn_end, start = {}, [], None, None
    for event in events(path):
        start = start or event.get("timestamp")
        message = event.get("message")
        if event.get("type") != "assistant" or not isinstance(message, dict):
            continue
        request = event.get("requestId") or message.get("id")
        if request and message.get("usage") and (request in requests or request not in claimed):
            if request not in requests:
                claimed.add(request)
                order.append(request)
            requests[request] = message["usage"]
        for item in message.get("content") or []:
            command = (item.get("input") or {}).get("command", "") if isinstance(item, dict) else ""
            if turn_end is None and item.get("type") == "tool_use" and "turn-end" in str(command):
                turn_end = len(order)
    usages = [requests[request] for request in order]
    split = len(usages) if turn_end is None else turn_end
    turn, after = sum(usd(u) for u in usages[:split]), sum(usd(u) for u in usages[split:])
    return {"session": path.stem[:8], "start": (start or "")[:16], "requests": len(usages),
            "turn_end_request": turn_end, "first_context": context(usages[0]) if usages else 0,
            "peak_context": max((context(u) for u in usages), default=0), "usd_turn": turn, "usd_after": after,
            "after_share": after / (turn + after) if turn + after else 0}


def sessions(directory, limit):
    rows, claimed, paths = [], set(), []
    for path in Path(directory).glob("*.jsonl"):
        with open(path, encoding="utf-8") as stream:
            mentioned = "turn-start" in stream.read()
        if mentioned and ran_turn_start(path):
            paths.append(path)
    for path in sorted(paths, key=lambda path: (span(path), path.name)):
        row = session(path, claimed)
        if row["requests"]:
            rows.append(row)
    rows.sort(key=lambda row: row["start"], reverse=True)
    return rows[:limit]


def thousands(value):
    return "{:.1f}K".format(value / 1000)


def table(rows):
    lines = ["| Session | Start | Requests (turn-end at) | First context | Peak context | $ turn | $ after | After share |",
             "|---|---|---|---|---|---|---|---|"]
    for row in rows:
        lines.append("| `{}` | {} | {} ({}) | {} | {} | {:.2f} | {:.2f} | {:.0%} |".format(
            row["session"], row["start"], row["requests"], "-" if row["turn_end_request"] is None else row["turn_end_request"],
            thousands(row["first_context"]), thousands(row["peak_context"]), row["usd_turn"], row["usd_after"],
            row["after_share"]))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--dir", type=Path, default=default_directory())
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if not args.dir.is_dir():
        print("No transcript directory: " + str(args.dir), file=sys.stderr)
        return 1
    rows = sessions(args.dir, args.limit)
    print(json.dumps(rows, indent=2) if args.json else table(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
