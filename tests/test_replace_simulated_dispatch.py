"""A live dispatch may replace a simulated one that never started a worker (contract-master-50o)."""
import unittest

from contract_master.contracts import ContractError
from contract_master.store import Store
from support import WorkflowFixture


class ReplaceSimulatedDispatchTests(WorkflowFixture):
    def setUp(self):
        super().setUp()
        repo = self.registry["repositories"]["example/repo"]
        self.registry["automation_enabled"] = True
        repo["merge_gate_audited"] = True
        self.live = dict(self.runner, mode="live", enabled=True)
        self.start()
        self.manager.prepare_dispatch(self.task_id, self.token, self.runner)
        self.simulated = self.manager.task(self.task_id)

    def receipt(self, request_id):
        return {"run_id": "run", "orca_task_id": "ot", "dispatch_id": "od", "request_id": request_id,
                "status": "started", "recovery": "Inspect original Dispatch"}

    def test_live_dispatch_replaces_unstarted_simulation(self):
        self.assertEqual((self.simulated["phase"], self.simulated["attempt"], self.simulated["dispatch_mode"]),
                         ("implementing", 1, "simulated"))
        envelope = self.manager.prepare_dispatch(self.task_id, self.token, self.live, live=True)
        task = self.manager.task(self.task_id)
        self.assertEqual((envelope["attempt"], envelope["phase"]), (1, "implementing"))
        self.assertEqual((task["attempt"], task["phase"], task["dispatch_mode"]), (1, "implementing", "live"))
        self.assertNotEqual(task["dispatch_request_id"], self.simulated["dispatch_request_id"])
        self.assertEqual(task["replaced_simulated_requests"], [self.simulated["dispatch_request_id"]])
        # The new request is the one an Orca receipt must name.
        self.manager.record_orca_receipt(self.task_id, self.token, self.receipt(task["dispatch_request_id"]))

    def test_simulation_cannot_replace_itself(self):
        with self.assertRaisesRegex(ContractError, "live dispatch"):
            self.manager.prepare_dispatch(self.task_id, self.token, self.runner)
        self.assertEqual(self.manager.task(self.task_id), self.simulated)

    def test_started_simulation_is_not_replaced(self):
        self.manager.record_orca_receipt(self.task_id, self.token, self.receipt(self.simulated["dispatch_request_id"]))
        before = self.manager.task(self.task_id)
        with self.assertRaisesRegex(ContractError, "Orca receipt"):
            self.manager.prepare_dispatch(self.task_id, self.token, self.live, live=True)
        self.assertEqual(self.manager.task(self.task_id), before)

    def test_live_dispatch_is_not_replaced(self):
        self.manager.prepare_dispatch(self.task_id, self.token, self.live, live=True)
        before = self.manager.task(self.task_id)
        with self.assertRaisesRegex(ContractError, "simulated"):
            self.manager.prepare_dispatch(self.task_id, self.token, self.live, live=True)
        self.assertEqual(self.manager.task(self.task_id), before)

    def test_implemented_simulation_is_not_replaced(self):
        with self.manager.store.transaction() as db:
            task = Store.task(db, self.task_id)
            task["output_commit"] = "b" * 40
            Store.save(db, task)
        with self.assertRaisesRegex(ContractError, "output commit"):
            self.manager.prepare_dispatch(self.task_id, self.token, self.live, live=True)


if __name__ == "__main__":
    unittest.main()
