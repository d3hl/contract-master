"""scripts/coordinator_cost.py: per-turn cost baseline (docs/plans/coordinator-token-reduction.md)."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from contract_master.contracts import ROOT

SPEC = importlib.util.spec_from_file_location("coordinator_cost", ROOT / "scripts/coordinator_cost.py")
cost = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cost)


def assistant(request, usage, command=None, model="claude-opus-5-5"):
    content = [{"type": "tool_use", "id": "t-" + request, "name": "Bash", "input": {"command": command}}] \
        if command else [{"type": "text", "text": "x"}]
    return {"type": "assistant", "requestId": request, "timestamp": "2026-12-08T20:09:00Z",
            "message": {"model": model, "usage": usage, "content": content}}


def usage(read, write, out, ttl="1h"):
    return {"input_tokens": 1, "cache_read_input_tokens": read, "cache_creation_input_tokens": write,
            "cache_creation": {"ephemeral_" + ttl + "_input_tokens": write}, "output_tokens": out}


class CoordinatorCostTests(unittest.TestCase):
    def write(self, directory, name, events):
        path = Path(directory) / (name + ".jsonl")
        path.write_text("\n".join(json.dumps(event) for event in events) + "\nnot json\n")
        return path

    def test_session_is_split_at_turn_end_and_deduplicated_by_request(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.write(directory, "abcdef12-session", [
                assistant("r1", usage(0, 1000000, 0), "python3 -m contract_master turn-start"),
                assistant("r1", usage(0, 1000000, 0), "python3 -m contract_master turn-start"),
                assistant("r2", usage(1000000, 0, 100000), "python3 -m contract_master turn-end L"),
                assistant("r3", usage(5000000, 0, 0)),
            ])
            row = cost.session(path)
        self.assertEqual(row["session"], "abcdef12")
        self.assertEqual(row["requests"], 3)
        self.assertEqual(row["turn_end_request"], 2)
        self.assertEqual(row["first_context"], 1000001)
        self.assertEqual(row["peak_context"], 5000001)
        # turn: 1M 1h writes ($8) + 1M reads ($0.20) + 100K output ($2) + 2 input tokens
        self.assertAlmostEqual(row["usd_turn"], 10.200008, places=5)
        self.assertAlmostEqual(row["usd_after"], 1.000004, places=5)
        self.assertAlmostEqual(row["after_share"], 1.000004 / 11.200012, places=5)

    def test_five_minute_writes_and_sessions_without_a_turn(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.write(directory, "s5m", [assistant("r1", usage(0, 1000000, 0, ttl="5m"))])
            row = cost.session(path)
            self.assertIsNone(row["turn_end_request"])
            self.assertAlmostEqual(row["usd_turn"], 5.000004, places=5)
            self.assertEqual(row["usd_after"], 0)
            self.write(directory, "turn", [assistant("r1", usage(0, 10, 0), "python3 -m contract_master turn-start")])
            names = [row["session"] for row in cost.sessions(Path(directory), limit=10)]
        self.assertEqual(names, ["turn"])

    def test_resumed_session_counts_each_request_once(self):
        """A resumed session copies the original's requests into its own transcript."""
        with tempfile.TemporaryDirectory() as directory:
            first = [assistant("r1", usage(0, 1000000, 0), "python3 -m contract_master turn-start"),
                     assistant("r2", usage(0, 0, 0), "python3 -m contract_master turn-end L")]
            for event in first:
                event["timestamp"] = "2026-12-08T15:55:00Z"
            copied = [dict(event, requestSessionId="original") for event in first]
            resumed = copied + [dict(assistant("r3", usage(0, 1000000, 0)), timestamp="2026-12-08T17:00:00Z")]
            self.write(directory, "original", first)
            self.write(directory, "resumed", resumed)
            rows = {row["session"]: row for row in cost.sessions(Path(directory), limit=10)}
        self.assertEqual(rows["original"]["requests"], 2)
        self.assertAlmostEqual(rows["original"]["usd_turn"], 8.000008, places=5)
        self.assertEqual(rows["resumed"]["requests"], 1)
        self.assertEqual(rows["resumed"]["turn_end_request"], 0)
        self.assertAlmostEqual(rows["resumed"]["usd_turn"], 0)
        self.assertAlmostEqual(rows["resumed"]["usd_after"], 8.000004, places=5)
        self.assertIn("| 1 (0) |", cost.table([rows["resumed"]]))

    def test_default_directory_follows_the_checkout_path(self):
        self.assertEqual(cost.default_directory(Path("/home/d3/orca/workspaces/Main/contract-master")).name,
                         "-home-d3-orca-workspaces-Main-contract-master")

    def test_table_has_one_row_per_session(self):
        rows = [{"session": "abc", "start": "2026-12-08T20:09", "requests": 3, "turn_end_request": 2,
                 "first_context": 47644, "peak_context": 155784, "usd_turn": 1.71, "usd_after": 0.77,
                 "after_share": 0.31}]
        table = cost.table(rows)
        self.assertEqual(len(table.splitlines()), 3)
        self.assertIn("| `abc` | 2026-12-08T20:09 | 3 (2) | 47.6K | 155.8K | 1.71 | 0.77 | 31% |", table)


if __name__ == "__main__":
    unittest.main()
