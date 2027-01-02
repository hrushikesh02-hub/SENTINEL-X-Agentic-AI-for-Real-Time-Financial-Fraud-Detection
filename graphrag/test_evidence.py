from dataclasses import replace
import os
import unittest
from unittest.mock import Mock, patch

from graph_intelligence.payments import SOURCE, TENANT, snapshot

from .evidence import Scope, authorize_export, retrieve
from .search import MiniLM, corpus, TOPICS


def fixture():
    return {
        "tenant": TENANT, "event_id": "anchor", "source_sha256": SOURCE,
        "amount_minor": 1250, "merchant": "shop",
        "start_inclusive": "2019-01-01T00:00:00Z", "receipt_exclusive": "2019-01-02T00:00:00Z",
        "snapshot_through": "2019-03-31T23:59:48Z", "currency": "USD", "card": "primary",
        "recent_card_payments": [], "other_cards": [],
        "merchant_history": dict(cards=0, payments=0, total_minor=0, prior_payments_by_card=0),
    }


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.scope = Scope(TENANT, "anchor", frozenset())
        self.connect = self.enter_patch("graphrag.evidence.connect")
        self.graph = fixture()
        self.context = self.enter_patch("graphrag.evidence.context")
        self.context.return_value = self.graph

    def enter_patch(self, name):
        item = patch(name)
        self.addCleanup(item.stop)
        return item.start()

    def test_access_before_io(self):
        embed = Mock()
        for scope in [Scope("other", "anchor"), Scope(TENANT, "other")]:
            with self.assertRaises(PermissionError):
                retrieve(scope, "anchor", "recent payments", embed=embed)
        self.connect.assert_not_called()
        embed.assert_not_called()

    def test_invalid_requests_before_io(self):
        for q, hours in [("", 24), ("x" * 501, 24), ("recent payments", 169), ("x", 0)]:
            with self.assertRaises(ValueError):
                retrieve(self.scope, "anchor", q, hours)
        self.connect.assert_not_called()

    def test_wrong_result_scope(self):
        self.graph["event_id"] = "other"
        with self.assertRaises(PermissionError):
            retrieve(self.scope, "anchor", "card")

    def test_invalid_watermark_or_source(self):
        for change in (dict(snapshot_through="2019-01-01T00:00:00Z"), dict(source_sha256="old")):
            self.context.return_value = {**self.graph, **change}
            with self.assertRaisesRegex(ValueError, "stale"):
                retrieve(self.scope, "anchor", "card")

    def test_both_path_receipts_are_checked(self):
        row = dict(event_id="a", peer_event_id="b", receipt=self.graph["start_inclusive"],
                   peer_receipt=self.graph["start_inclusive"])
        self.graph["other_cards"] = [dict(card="second", examples=[row], shared_merchants=1)]
        result = retrieve(self.scope, "anchor", "shared merchants")
        self.assertEqual(result["answer"][0]["cite"], "overlap")
        for key in ("receipt", "peer_receipt"):
            row[key] = self.graph["receipt_exclusive"]
            with self.assertRaisesRegex(ValueError, "outside"):
                retrieve(self.scope, "anchor", "shared merchants")
            row[key] = self.graph["start_inclusive"]

    def test_empty_and_unsupported(self):
        result = retrieve(self.scope, "anchor", "Where is the Eiffel Tower?")
        self.assertEqual(result["history"], "empty")
        self.assertEqual(result["guidance_status"], "disabled")
        self.assertFalse(result["answer"])
        with self.assertRaises(PermissionError):
            authorize_export(replace(self.scope, event_id="other"), result)

    def test_revoked_note(self):
        result = retrieve(self.scope, "anchor", "merchant total")
        result["guidance"] = [{"source": "graphrag/guidance.md#merchant"}]
        with self.assertRaises(PermissionError):
            authorize_export(self.scope, result)


@unittest.skipUnless(os.getenv("SENTINEL_GRAPHRAG_INTEGRATION") == "1",
                     "requires the Sparkov projection, CSV and local MiniLM")
class LiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.edges = snapshot()
        cls.model = MiniLM()

    def test_no_prior_history(self):
        event = self.edges[0].event_id
        result = retrieve(Scope(TENANT, event), event, "Could missing history look new?",
                          embed=self.model)
        self.assertEqual(result["history"], "empty")
        self.assertEqual(result["guidance"][0]["source"], "graphrag/guidance.md#coverage")

    def test_graph_only_and_augmented_citations(self):
        event = "be59daf8e9e41a4d57fc1e6c59b63828"
        scope = Scope(TENANT, event)
        question = "How many merchants did the closest other card share, and does this prove coordination?"
        baseline = retrieve(replace(scope, notes=frozenset()), event, question, hours=168)
        result = retrieve(scope, event, question, hours=168, embed=self.model)
        authorize_export(scope, result)
        self.assertEqual(baseline["graph"], result["graph"])
        self.assertEqual(baseline["answer"], result["answer"][:1])
        self.assertEqual([a["cite"] for a in result["answer"]], ["overlap", "note-1"])
        self.assertEqual(result["answer"][1]["text"], next(
            p.text for p in corpus(TOPICS) if p.topic == "overlap"))
        payments = {p.event_id: p for p in self.edges}
        anchor = payments[event]
        prior = [p for p in self.edges
                 if anchor.received_at - 168 * 3600 <= p.received_at < anchor.received_at]
        shops = {p.merchant for p in prior if p.card == anchor.card}
        for peer in result["graph"]["other_cards"]:
            shared = shops & {p.merchant for p in prior if p.card == peer["card"]}
            self.assertEqual(len(shared), peer["shared_merchants"])
            for path in peer["examples"]:
                for key, card in [("event_id", anchor.card), ("peer_event_id", peer["card"])]:
                    edge = payments[path[key]]
                    self.assertEqual((edge.card, edge.merchant), (card, path["merchant"]))
                    self.assertIn(edge, prior)
        self.assertIn("4 distinct merchants", result["answer"][0]["text"])
