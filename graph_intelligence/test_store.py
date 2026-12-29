import unittest
from dataclasses import asdict
from unittest.mock import MagicMock, patch

from graph_intelligence.payments import SOURCE, TENANT, TOTAL
from graph_intelligence.store import ready, state, verify, write_batch
from graph_intelligence.test_history import BASE


class StoreTests(unittest.TestCase):
    def test_incomplete_or_stale_source(self):
        session = MagicMock()
        with patch("graph_intelligence.store.state", return_value={"complete": False}):
            with self.assertRaisesRegex(ValueError, "incomplete"):
                ready(session)
        session.run.return_value.single.return_value = {"state": {"source": "other"}}
        with self.assertRaisesRegex(ValueError, "mismatched"):
            state(session)
        session.run.return_value.single.return_value = {
            "state": {"source": SOURCE, "complete": True, "applied": TOTAL}}
        self.assertTrue(ready(session)["complete"])

    def test_changed_offset_stops_before_writes(self):
        tx = MagicMock()
        tx.run.return_value.single.return_value = {"n": 3, "complete": False}
        with self.assertRaisesRegex(ValueError, "advanced"):
            write_batch(tx, [asdict(BASE)], 1)
        self.assertEqual(tx.run.call_count, 1)

    def test_conflict_does_not_move_checkpoint(self):
        tx = MagicMock()
        tx.run.return_value.single.side_effect = [{"n": 0, "complete": False}, {"written": 0}]
        with self.assertRaisesRegex(ValueError, "conflicting"):
            write_batch(tx, [asdict(BASE)], 0)
        self.assertEqual(tx.run.call_count, 2)

    def test_reject_cross_tenant_or_extra_attributes(self):
        for tenant, size in [("other", 6), (TENANT, 7)]:
            session = MagicMock()
            row = MagicMock()
            row.values.return_value = [*asdict(BASE).values(), tenant, TENANT, size]
            session.run.return_value = [row]
            with self.assertRaisesRegex(ValueError, "inconsistent"):
                verify(session, [BASE])

    def test_credential_errors_hide_values(self):
        from graph_intelligence.store import connect
        with patch.dict("os.environ", {"NEO4J_PASSWORD": "fixture"}, clear=True):
            with self.assertRaisesRegex(ValueError, "four Neo4j") as caught:
                with connect():
                    self.fail("unexpected connection")
            self.assertNotIn("fixture", str(caught.exception))
