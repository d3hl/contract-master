import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ORCA_VM_DIR = Path(__file__).resolve().parents[1] / "scripts" / "orca-vm"


@unittest.skipUnless(os.name == "posix", "the instabox recipe requires a POSIX shell environment")
class InstaboxNameTests(unittest.TestCase):
    def box_name(self, instance_id, *, box_prefix=None):
        env = {"HOME": str(Path.home()), "PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C"}
        if box_prefix is not None:
            env["INSTABOX_BOX_PREFIX"] = box_prefix
        command = 'source "$1"; name="$(box_name_for_instance "$2")"; printf "%s" "$name"'
        result = subprocess.run(
            ["bash", "-c", command, "instabox-test", str(ORCA_VM_DIR / "instabox-lib.sh"), instance_id],
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=5,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_removes_one_leading_orca_prefix_after_normalizing(self):
        for instance_id, expected in (
            ("orca-workspace-42", "orca-cm-workspace-42"),
            ("--ORCA__Workspace 42!!", "orca-cm-workspace-42"),
            ("orca-orca-workspace", "orca-cm-orca-workspace"),
        ):
            with self.subTest(instance_id=instance_id):
                self.assertEqual(self.box_name(instance_id), expected)

    def test_preserves_ids_without_leading_orca_prefix(self):
        for instance_id in ("workspace-42", "team-orca-workspace", "orchestra", "orca"):
            with self.subTest(instance_id=instance_id):
                self.assertEqual(self.box_name(instance_id), f"orca-cm-{instance_id}")

    def test_removes_orca_prefix_with_custom_box_prefix(self):
        self.assertEqual(self.box_name("orca-workspace", box_prefix="custom"), "custom-workspace")

    def test_shortens_normalized_name_to_63_characters_without_a_trailing_hyphen(self):
        for instance_id, expected_suffix in (
            ("orca-" + "a" * 54 + "bc", "a" * 54 + "b"),
            ("orca-" + "a" * 54 + "-tail", "a" * 54),
        ):
            with self.subTest(instance_id=instance_id):
                self.assertEqual(self.box_name(instance_id), f"orca-cm-{expected_suffix}")


class InstaboxStateTests(unittest.TestCase):
    def test_default_snapshot_is_distinct_from_the_base_it_was_built_from(self):
        state = json.loads((ORCA_VM_DIR / "instabox-state.json").read_text(encoding="utf-8"))
        snapshot = state["snapshotId"]
        base = state["baseSnapshotId"]
        for snapshot_id in (snapshot, base):
            self.assertIsInstance(snapshot_id, str)
            self.assertTrue(snapshot_id.strip(), "the recipe requires a configured snapshot ID")
        self.assertNotEqual(snapshot, base)
        self.assertEqual(state["authSourceSnapshotId"], base)


WORKER_DIR = Path(__file__).resolve().parents[1] / "scripts" / "instabox-worker"


@unittest.skipUnless(os.name == "posix", "the worker box scripts require a POSIX shell environment")
class InstaboxWorkerCreateTests(unittest.TestCase):
    """create.sh must never put a Secret on the worker box (docs/plans/instabox-worker.md)."""

    def create(self, **env_overrides):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            record = bin_dir / "argv"
            fake = bin_dir / "instabox"
            fake.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "' + str(record) + '"\necho "{}"\n')
            fake.chmod(0o755)
            env = {"HOME": tmp, "PATH": str(bin_dir) + os.pathsep + os.environ.get("PATH", os.defpath),
                   "LC_ALL": "C", "INSTABOX_WORKER_ORG": "cm-workers"}
            env.update(env_overrides)
            env = {k: v for k, v in env.items() if v is not None}
            result = subprocess.run(["bash", str(WORKER_DIR / "create.sh")], env=env, stdin=subprocess.DEVNULL,
                                    capture_output=True, text=True, timeout=5)
            argv = record.read_text().splitlines() if record.exists() else None
            return result, argv

    def test_create_refuses_secrets_and_vault_in_the_worker_org(self):
        result, argv = self.create()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(argv[0], "create")
        flag = lambda name: argv[argv.index(name) + 1]
        self.assertEqual(flag("--org"), "cm-workers")
        self.assertEqual(flag("--secrets"), "none")
        self.assertIn("--no-vault", argv)
        self.assertEqual(flag("--name"), "orca-cmw-worker")
        self.assertEqual(flag("--auto-suspend"), "15m")
        self.assertEqual((flag("--vcpus"), flag("--mem-mib")), ("4", "8192"))
        self.assertEqual(argv.count("--secrets"), 1)

    def test_create_needs_the_worker_org_and_a_worker_box_name(self):
        for overrides in ({"INSTABOX_WORKER_ORG": None}, {"INSTABOX_WORKER_BOX": "orca-cm-workspace"},
                          {"INSTABOX_WORKER_BOX": "orca-cmw-"}):
            with self.subTest(overrides=overrides):
                result, argv = self.create(**overrides)
                self.assertNotEqual(result.returncode, 0)
                self.assertIsNone(argv, "instabox must not be called")


class InstaboxWorkerTunnelUnitTests(unittest.TestCase):
    # Starting the tunnel requests an SSH certificate, which wakes a paused box. The unit must
    # therefore never start or restart on its own: only the coordinator starts it, after a wake.
    def unit(self):
        return (WORKER_DIR / "instabox-worker-tunnel.service").read_text(encoding="utf-8")

    def test_tunnel_unit_never_restarts_itself(self):
        lines = [line.strip() for line in self.unit().splitlines()]
        restart = [line for line in lines if line.startswith("Restart=")]
        self.assertEqual(restart, ["Restart=no"])

    def test_tunnel_unit_cannot_be_enabled(self):
        self.assertNotIn("[Install]", self.unit())
        self.assertNotIn("WantedBy", self.unit())


if __name__ == "__main__":
    unittest.main()
