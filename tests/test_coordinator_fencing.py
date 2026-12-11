import json
import sqlite3
from contextlib import contextmanager
from unittest.mock import patch

from contract_master.__main__ import parser, run
from contract_master.adapters import LinearTransport
from contract_master.contracts import ContractError, ProviderError
from contract_master.manager import Manager
from contract_master.outbox import Outbox
from contract_master.store import Store
from contract_master.turns import DEFAULT_MINUTES, TurnLease
from support import FakeLinear, WorkflowFixture


class CoordinatorFencingTests(WorkflowFixture):
    def test_cli_passes_lease_and_keeps_read_only_show_unleased(self):
        self.start()
        registry = self.root / "registry.json"
        registry.write_text(json.dumps(self.registry))
        issue = self.root / "issue.json"
        issue.write_text(json.dumps(dict(self.issue, issue_id="issue-2", identifier="TEST-2")))
        prefix = ["--registry", str(registry), "--database", str(self.database)]
        args = parser().parse_args(prefix + ["intake", str(issue), "--lease", self.lease])
        self.assertTrue(run(args)["queued"])
        self.takeover()
        with self.assertRaises(ContractError):
            run(args)
        show = parser().parse_args(prefix + ["show", self.task_id])
        self.assertEqual(run(show)["id"], self.task_id)

    def takeover(self):
        store = Store(self.database)
        with store.transaction() as db:
            db.execute("UPDATE turn_lease SET expires=0")
        return TurnLease(store).start()["lease"]

    def test_stale_task_token_cannot_dispatch_after_turn_takeover(self):
        self.start()
        before = self.manager.task(self.task_id)
        new_lease = self.takeover()
        with self.assertRaises(ContractError):
            self.manager.prepare_dispatch(self.task_id, self.token, self.runner)
        self.assertEqual(self.manager.task(self.task_id), before)
        self.manager.lease = new_lease
        self.assertEqual(self.manager.prepare_dispatch(self.task_id, self.token, self.runner)["attempt"], 1)

    def test_expired_lease_blocks_dispatch_before_any_takeover(self):
        self.start()
        with Store(self.database).transaction() as db:
            db.execute("UPDATE turn_lease SET expires=0")
        with self.assertRaises(ContractError):
            self.manager.prepare_dispatch(self.task_id, self.token, self.runner)
        self.assertEqual(self.manager.task(self.task_id)["attempt"], 0)

    def test_stale_turn_cannot_enqueue_or_flush_linear_writes(self):
        outbox = Outbox(self.manager.store)
        outbox.enqueue("one", "TEST-1", {"kind": "comment", "body": "handoff"})
        self.takeover()
        linear = FakeLinear()
        with self.assertRaises(ContractError):
            outbox.enqueue("two", "TEST-1", {"kind": "comment", "body": "stale"})
        with self.assertRaises(ContractError):
            outbox.flush_one(linear)
        self.assertEqual(linear.calls, 0)
        with Store(self.database).transaction() as db:
            rows = db.execute("SELECT key,status FROM outbox").fetchall()
        self.assertEqual([tuple(row) for row in rows], [("one", "pending")])

    def reject_after_reservation(self, outbox, linear):
        original = self.manager.store.transaction
        first = True

        @contextmanager
        def transaction(*args, **kwargs):
            nonlocal first
            with original(*args, **kwargs) as db:
                yield db
            if first:
                first = False
                self.new_lease = self.takeover()

        with patch.object(self.manager.store, "transaction", transaction):
            with self.assertRaises(ContractError) as rejected:
                outbox.flush_one(linear)
        self.assertEqual(linear.calls, 0)
        self.assertTrue(hasattr(rejected.exception, "recovery"))
        return rejected.exception.recovery

    def test_new_turn_can_recover_rejected_pre_send_authorization(self):
        outbox = Outbox(self.manager.store)
        outbox.enqueue("one", "TEST-1", {"kind": "comment", "body": "first"})
        outbox.enqueue("two", "TEST-1", {"kind": "comment", "body": "second"})
        linear = FakeLinear()
        recovery = self.reject_after_reservation(outbox, linear)
        with self.assertRaises(ContractError):
            outbox.recover_not_sent(recovery)
        current = Manager(self.database, self.registry, lease=self.new_lease)
        recovered = Outbox(current.store)
        registry = self.root / "registry.json"
        registry.write_text(json.dumps(self.registry))
        receipt = self.root / "not-sent.json"
        receipt.write_text(json.dumps(recovery))
        args = parser().parse_args(["--registry", str(registry), "--database", str(self.database),
                                    "recover-not-sent", str(receipt), "--lease", self.new_lease])
        self.assertEqual(run(args), "pending")
        self.assertEqual(recovered.recover_not_sent(recovery), "pending")
        self.assertEqual(recovered.flush_all(linear), {"delivered": 2, "status": "empty"})
        self.assertEqual(linear.calls, 2)

    def test_old_not_sent_receipt_cannot_reset_a_later_ambiguous_send(self):
        outbox = Outbox(self.manager.store)
        outbox.enqueue("one", "TEST-1", {"kind": "comment", "body": "first"})
        linear = FakeLinear()
        recovery = self.reject_after_reservation(outbox, linear)
        current = Manager(self.database, self.registry, lease=self.new_lease)
        recovered = Outbox(current.store)
        recovered.recover_not_sent(recovery)
        linear.lose_ack = True
        self.assertEqual(recovered.flush_one(linear), "uncertain")
        with self.assertRaises(ContractError):
            recovered.recover_not_sent(recovery)
        self.assertEqual(recovered.flush_one(linear), "delivered")
        self.assertEqual(linear.calls, 1)

    def test_unleased_manager_cannot_mutate_but_can_inspect(self):
        self.start()
        unleased = Manager(self.database, self.registry)
        self.assertEqual(unleased.task(self.task_id), self.manager.task(self.task_id))
        with self.assertRaises(ContractError):
            unleased.invalidate_issue(self.issue["issue_id"], "unleased caller")

    def test_stale_turn_cannot_reconcile_intake_or_record_handoff(self):
        self.start()
        report = self.handoff()
        self.takeover()
        for action in (lambda: self.manager.intake(self.issue),
                       lambda: self.manager.dependency("new", "done", self.issue["updated_at"]),
                       lambda: self.manager.handoff(self.task_id, self.token, report)):
            with self.assertRaises(ContractError):
                action()
        with Store(self.database).transaction() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM handoffs").fetchone()[0], 0)

    def test_handoff_publication_blocks_a_competing_snapshot_writer(self):
        self.start()
        report = self.handoff()
        self.manager.handoff(self.task_id, self.token, report)
        saved = self.database.parent / "handoffs" / (self.task_id + ".json")
        saved.unlink()  # The second export must publish, rather than leave the first export in place.
        original = type(self.root).replace
        competing = Store(self.database).connect()
        self.addCleanup(competing.close)
        competing.execute("PRAGMA busy_timeout=0")

        def publish(path, destination):
            if path.suffix == ".tmp" and path.parent.name == "handoffs":
                try:
                    with self.assertRaises(sqlite3.OperationalError):
                        competing.execute("BEGIN IMMEDIATE")
                finally:
                    competing.rollback()
            return original(path, destination)

        with patch.object(type(self.root), "replace", publish):
            self.manager.export_handoffs()
        self.assertEqual(json.loads(saved.read_text()), report)

    def test_lost_lease_preserves_ambiguous_provider_error_without_retry(self):
        now = [1000.0]
        with Store(self.database).transaction() as db:
            db.execute("UPDATE turn_lease SET expires=1060")
        lease = TurnLease(self.manager.store, lambda: now[0])
        self.manager.store.authorize = lambda db: lease.require(db, self.lease)
        error = ProviderError("linear_write_unconfirmed writeId=write-123 nextSteps=readback")

        class Ambiguous(FakeLinear):
            def send(self, entry, authorize=None):
                authorize()
                self.calls += 1
                now[0] += DEFAULT_MINUTES * 60 + 1  # outlast the lease the last leased write extended
                raise error

        outbox = Outbox(self.manager.store)
        outbox.enqueue("one", "TEST-1", {"kind": "comment", "body": "handoff"})
        transport = Ambiguous()
        with self.assertRaises(ProviderError) as rejected:
            outbox.flush_one(transport)
        self.assertIs(rejected.exception, error)
        self.assertFalse(hasattr(rejected.exception, "recovery"))
        with Store(self.database).transaction() as db:
            row = db.execute("SELECT status,receipt FROM outbox").fetchone()
        self.assertEqual(row["status"], "sending")
        self.assertEqual(set(json.loads(row["receipt"])), {"send_id"})
        current = Manager(self.database, self.registry, lease=self.takeover())
        self.assertEqual(Outbox(current.store).flush_one(transport), "uncertain")
        self.assertEqual(transport.calls, 1)

    def test_stale_turn_cannot_publish_handoff_files(self):
        self.start()
        self.manager.handoff(self.task_id, self.token, self.handoff())
        self.takeover()
        with self.assertRaises(ContractError):
            self.manager.export_handoffs()

    def test_lease_expiry_during_linear_readback_prevents_the_mutation(self):
        for payload in ({"kind": "comment", "body": "handoff"},
                        {"kind": "status", "state": "In Review"}):
            with self.subTest(kind=payload["kind"]):
                self.setUp()
                now = [1000.0]
                with Store(self.database).transaction() as db:
                    db.execute("UPDATE turn_lease SET expires=1060")
                lease = TurnLease(self.manager.store, lambda: now[0])
                self.manager.store.authorize = lambda db: lease.require(db, self.lease)
                calls = []

                class SlowRead:
                    def issue(self, *args):
                        now[0] += DEFAULT_MINUTES * 60 + 1  # outlast the lease the last leased write extended
                        return {"issue": {"state": {"name": "Todo", "type": "unstarted"}}, "comments": []}

                    def call(self, *args, **kwargs):
                        calls.append(args)
                        return {"id": "sent"}

                outbox = Outbox(self.manager.store)
                outbox.enqueue("one", "TEST-1", payload)
                transport = LinearTransport(SlowRead(), "workspace")
                with self.assertRaises(ContractError) as rejected:
                    outbox.flush_one(transport)
                self.assertEqual(calls, [])
                self.assertTrue(hasattr(rejected.exception, "recovery"))
                current = Manager(self.database, self.registry, lease=self.takeover())
                recovered = Outbox(current.store)
                recovered.recover_not_sent(rejected.exception.recovery)
                self.assertEqual(recovered.flush_one(transport), "delivered")
                self.assertEqual(len(calls), 1)
