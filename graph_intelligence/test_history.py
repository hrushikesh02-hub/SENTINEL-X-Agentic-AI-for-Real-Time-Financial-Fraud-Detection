import unittest
from dataclasses import fields, replace
from random import Random

from graph_intelligence.history import features
from graph_intelligence.payments import Payment


BASE = Payment("tenant", "a", "card", "shop", 0, 0, 200, "USD")


class HistoryTests(unittest.TestCase):
    def test_projection_has_no_labels_or_model_outputs(self):
        self.assertEqual([f.name for f in fields(Payment)],
                         ["tenant", "event_id", "card", "merchant", "event_time",
                          "received_at", "amount_minor", "currency"])

    def test_isolation_and_ties(self):
        edges = [BASE, replace(BASE, event_id="b", tenant="other"),
                 replace(BASE, event_id="c", currency="INR"),
                 replace(BASE, event_id="d", merchant="other"),
                 replace(BASE, event_id="e", received_at=10),
                 replace(BASE, event_id="f", received_at=10)]
        rows = [r for _, r in features(edges)]
        self.assertEqual(rows[-2], rows[-1])
        self.assertEqual(rows[-1]["merchant_total_minor_24h"], 200)
        self.assertEqual(rows[-1]["card_merchant_payments_24h"], 1)

    def test_window_boundaries_and_order(self):
        edges = [BASE, replace(BASE, event_id="b", card="b", received_at=3600),
                 replace(BASE, event_id="c", received_at=86400),
                 replace(BASE, event_id="d", received_at=86401)]
        rows = [r for _, r in features(edges)]
        self.assertEqual(rows[1]["merchant_payments_1h"], 1)
        self.assertEqual(rows[2]["merchant_cards_24h"], 2)
        self.assertEqual(rows[3]["card_merchant_payments_24h"], 1)
        with self.assertRaises(ValueError):
            list(features(reversed(edges)))

    def test_against_direct_history_with_late_arrivals(self):
        rng = Random(42)
        edges = [replace(BASE, event_id=str(i), received_at=rng.randrange(70) * 3600,
                         merchant=str(i % 3), card=str(i % 8), amount_minor=i + 1)
                 for i in range(300)]
        edges.sort(key=lambda e: e.received_at)
        for edge, row in features(edges):
            for hours in (1, 24):
                prior = [p for p in edges if p.merchant == edge.merchant
                         and edge.received_at - hours * 3600 <= p.received_at < edge.received_at]
                self.assertEqual(row[f"merchant_payments_{hours}h"], len(prior))
                self.assertEqual(row[f"merchant_cards_{hours}h"], len({p.card for p in prior}))
            self.assertEqual(row["merchant_total_minor_24h"], sum(p.amount_minor for p in prior))
            self.assertEqual(row["card_merchant_payments_24h"],
                             sum(p.card == edge.card for p in prior))
