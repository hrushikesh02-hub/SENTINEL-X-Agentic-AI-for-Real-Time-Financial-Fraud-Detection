import unittest
from dataclasses import replace
from datetime import timedelta
from random import Random

from data_engineering.contract import Batch, DataError, Transaction, timestamp
from data_engineering.features import FEATURES, Cutoffs, snapshots

START = timestamp("2026-01-01T00:00:00Z")
HOUR = 3600
DAY = 24 * HOUR
CUTS = Cutoffs(*(START + timedelta(days=i) for i in (1, 2, 3)))


def event(name, seconds, **changes):
    now = START + timedelta(seconds=seconds)
    return replace(Transaction("t", name, "a", "b", "d", now, now, 100, "INR", None, None),
                   **changes)


def collect(*events):
    return list(snapshots(Batch(list(events), 0), CUTS))


class FeatureTests(unittest.TestCase):
    def test_simultaneous_and_late_events(self):
        a, b, c = collect(event("a", 0), event("b", 0), event("c", 10, event_time=START))
        self.assertEqual(a.values, b.values)
        self.assertEqual(a.values["count_1h"], 0)
        self.assertEqual(c.values["count_1h"], 2)
        self.assertEqual(c.values["receipt_delay_seconds"], 10)
        self.assertEqual(c.values["sum_minor_1h"], 200)
        self.assertEqual(tuple(c.values), FEATURES)

    def test_isolation_and_device_missing(self):
        rows = collect(event("a", 0, currency="USD"), event("b", 1, tenant_id="other"),
                       event("c", 2, account_id="other"), event("d", 3, device_id=""),
                       event("e", 4, device_id=""))
        self.assertEqual(rows[3].values["count_24h"], 0)
        self.assertEqual(rows[4].values["device_missing"], 1)
        self.assertEqual(rows[4].values["device_seen_24h"], 0)
        self.assertEqual(rows[4].values["counterparty_seen_24h"], 1)

    def test_inclusive_lower_bound_and_expiry(self):
        for size, name in ((HOUR, "count_1h"), (DAY, "count_24h")):
            rows = collect(event("a", 0), event("b", size, counterparty_id="c"),
                           event("c", size + 1))
            self.assertEqual(rows[1].values[name], 1)
            self.assertEqual(rows[2].values[name], 1)
        self.assertEqual(rows[2].values["counterparty_seen_24h"], 0)
        self.assertEqual(rows[2].values["distinct_counterparties_24h"], 1)

    def test_split_boundaries_and_label_embargo(self):
        rows = collect(event("a", 0, label=1, label_available_at=CUTS.validation_start),
                       event("b", DAY, label=0, label_available_at=CUTS.validation_start),
                       event("c", 2 * DAY, label=1, label_available_at=CUTS.as_of),
                       event("d", 3 * DAY))
        self.assertEqual([(r.split, r.label) for r in rows],
                         [("train", None), ("validation", 0), ("test", None)])
        self.assertEqual(rows[1].values["count_24h"], 1)

    def test_labels_and_future_activity_cannot_change_features(self):
        original = collect(event("a", 0), event("b", 1))
        changed = collect(event("a", 0, label=1, label_available_at=START),
                          event("b", 1), event("c", 2, amount_minor=99999))
        self.assertEqual([r.values for r in original], [r.values for r in changed[:2]])

    def test_invalid_order(self):
        with self.assertRaises(DataError):
            Cutoffs(START, START, CUTS.as_of)
        with self.assertRaises(DataError):
            collect(event("a", 2), event("b", 1))

    def test_rolling_history_matches_brute_force(self):
        rng = Random(32)
        events = [event(str(i), rng.randrange(72) * HOUR, amount_minor=i + 1,
                        counterparty_id=str(i % 7), device_id=str(i % 3))
                  for i in range(250)]
        events.sort(key=lambda e: e.received_at)
        for e, row in zip(events, collect(*events), strict=True):
            for hours in (1, 24):
                prior = [p for p in events if e.received_at - timedelta(hours=hours)
                         <= p.received_at < e.received_at]
                self.assertEqual(row.values[f"count_{hours}h"], len(prior))
                self.assertEqual(row.values[f"sum_minor_{hours}h"], sum(p.amount_minor for p in prior))
            self.assertEqual(row.values["distinct_counterparties_24h"],
                             len({p.counterparty_id for p in prior}))
