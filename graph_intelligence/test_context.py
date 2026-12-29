import os
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from unittest.mock import MagicMock, patch

from graph_intelligence.context import context, iso
from graph_intelligence.payments import SOURCE, TOTAL, snapshot
from graph_intelligence.report import render
from graph_intelligence.store import connect, ready


class BoundaryTests(unittest.TestCase):
    def test_empty_report_and_no_overwrite(self):
        row = dict(merchant_history=dict(payments=0, cards=0, prior_payments_by_card=0),
                   other_cards=[], amount_minor=430, merchant="merchant-a", start_inclusive="t1",
                   receipt_exclusive="t2", event_id="<bad>", interpretation="test",
                   snapshot_through="t3", source_sha256="source")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.html"
            render(path, row)
            html = path.read_text(encoding="utf-8")
            self.assertIn("No shared merchants", html)
            self.assertIn("$4.30", html)
            self.assertIn("&lt;bad&gt;", html)
            with self.assertRaises(FileExistsError):
                render(path, row)

    def test_bounds_before_query(self):
        session = MagicMock()
        for event, hours, limit in (("event", 0, 1), ("event", 169, 10), ("event", 1, 51),
                                    ("event", 24, 0), ("bad id", 24, 1)):
            with self.assertRaises(ValueError):
                context(session, event, hours, limit)
        session.run.assert_not_called()

    def test_absent_event_and_stale_watermark(self):
        session = MagicMock()
        with patch("graph_intelligence.context.ready", return_value={"last_receipt": 5}):
            session.run.return_value.single.return_value = None
            with self.assertRaisesRegex(ValueError, "missing"):
                context(session, "example")
            session.run.return_value.single.return_value = {"receipt": 6}
            with self.assertRaisesRegex(ValueError, "watermark"):
                context(session, "example")


@unittest.skipUnless(os.getenv("SENTINEL_GRAPH_INTEGRATION") == "1",
                     "requires the verified Neo4j Sparkov projection")
class GraphIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.edges = snapshot()
        cls.index = {e.event_id: e for e in cls.edges}
        cls.connection = connect()
        cls.session = cls.connection.__enter__()
        cls.addClassCleanup(cls.connection.__exit__, None, None, None)

    def test_checkpoint_and_first_event(self):
        meta = ready(self.session)
        self.assertEqual((meta["source"], meta["applied"]), (SOURCE, TOTAL))
        self.assertEqual(meta["last_receipt"], self.edges[-1].received_at)
        row = context(self.session, self.edges[0].event_id)
        self.assertFalse(row["other_cards"] or row["recent_card_payments"])
        self.assertEqual(row["merchant_history"]["payments"], 0)

    def test_paths_against_source(self):
        for edge, hours in [(self.edges[55000], 1), (self.edges[91425], 24),
                            (self.index["be59daf8e9e41a4d57fc1e6c59b63828"], 168)]:
            result = context(self.session, edge.event_id, hours, 5)
            start = edge.received_at - 3600 * hours
            prior = [p for p in self.edges if start <= p.received_at < edge.received_at]
            merchant = [p for p in prior if p.merchant == edge.merchant]
            self.assertEqual(result["merchant_history"], {
                "payments": len(merchant), "cards": len({p.card for p in merchant}),
                "total_minor": sum(p.amount_minor for p in merchant),
                "prior_payments_by_card": sum(p.card == edge.card for p in merchant),
            })
            purchases = sorted((p for p in prior if p.card == edge.card),
                               key=lambda p: (-p.received_at, p.event_id))
            self.assertEqual([r["event_id"] for r in result["recent_card_payments"]],
                             [p.event_id for p in purchases[:5]])
            shops = {p.merchant for p in purchases}
            by_card = defaultdict(set)
            for p in prior:
                if p.card != edge.card and p.merchant in shops:
                    by_card[p.card].add(p.merchant)
            expected = sorted(((card, len(m)) for card, m in by_card.items()),
                              key=lambda pair: (-pair[1], pair[0]))[:5]
            self.assertEqual([(p["card"], p["shared_merchants"]) for p in result["other_cards"]],
                             expected)
            for peer in result["other_cards"]:
                self.assertEqual(len(peer["examples"]), min(3, peer["shared_merchants"]))
                for path in peer["examples"]:
                    for prefix, card in (("", edge.card), ("peer_", peer["card"])):
                        witness = self.index[path[prefix + "event_id"]]
                        self.assertEqual((witness.card, witness.merchant), (card, path["merchant"]))
                        self.assertTrue(start <= witness.received_at < edge.received_at)
                        self.assertEqual(path[prefix + "receipt"], iso(witness.received_at))
