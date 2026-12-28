"""Build offline, receipt-time snapshots without consulting future activity."""

from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import groupby
from operator import attrgetter
from typing import Iterator

from .contract import Batch, DataError, Transaction

FEATURE_VERSION = "1"
SPLITS = ("train", "validation", "test")
FEATURES = (
    "amount_minor", "currency", "event_hour_utc", "event_weekday_utc",
    "receipt_delay_seconds", "device_missing", "count_1h", "sum_minor_1h",
    "count_24h", "sum_minor_24h", "distinct_counterparties_24h",
    "counterparty_seen_24h", "device_seen_24h",
)


@dataclass(frozen=True)
class Cutoffs:
    validation_start: datetime
    test_start: datetime
    as_of: datetime

    def __post_init__(self) -> None:
        times = (self.validation_start, self.test_start, self.as_of)
        if any(t.utcoffset() is None or t.microsecond for t in times):
            raise DataError("cutoffs require offset-aware whole seconds")
        if not self.validation_start < self.test_start < self.as_of:
            raise DataError("expected validation_start < test_start < as_of")

    def window(self, receipt: datetime) -> tuple[str, datetime]:
        if receipt < self.validation_start:
            return "train", self.validation_start
        if receipt < self.test_start:
            return "validation", self.test_start
        if receipt < self.as_of:
            return "test", self.as_of
        raise DataError("receipt is outside snapshot")


@dataclass
class History:
    hour: deque[Transaction] = field(default_factory=deque)
    day: deque[Transaction] = field(default_factory=deque)
    parties: Counter[str] = field(default_factory=Counter)
    devices: Counter[str] = field(default_factory=Counter)
    hour_sum: int = 0
    day_sum: int = 0

    def add(self, event: Transaction) -> None:
        self.hour.append(event)
        self.day.append(event)
        self.hour_sum += event.amount_minor
        self.day_sum += event.amount_minor
        self.parties[event.counterparty_id] += 1
        if event.device_id:
            self.devices[event.device_id] += 1

    def expire(self, now: datetime) -> None:
        while self.hour and now - self.hour[0].received_at > timedelta(hours=1):
            self.hour_sum -= self.hour.popleft().amount_minor
        while self.day and now - self.day[0].received_at > timedelta(days=1):
            old = self.day.popleft()
            self.day_sum -= old.amount_minor
            for counts, key in ((self.parties, old.counterparty_id), (self.devices, old.device_id)):
                if key:
                    counts[key] -= 1
                    if not counts[key]:
                        del counts[key]

    def values(self, event: Transaction) -> dict[str, int | str]:
        self.expire(event.received_at)
        return {
            "amount_minor": event.amount_minor,
            "currency": event.currency,
            "event_hour_utc": event.event_time.hour,
            "event_weekday_utc": event.event_time.weekday(),
            "receipt_delay_seconds": int((event.received_at - event.event_time).total_seconds()),
            "device_missing": int(not event.device_id),
            "count_1h": len(self.hour),
            "sum_minor_1h": self.hour_sum,
            "count_24h": len(self.day),
            "sum_minor_24h": self.day_sum,
            "distinct_counterparties_24h": len(self.parties),
            "counterparty_seen_24h": int(event.counterparty_id in self.parties),
            "device_seen_24h": int(event.device_id in self.devices),
        }


@dataclass(frozen=True)
class Snapshot:
    split: str
    tenant_id: str
    event_id: str
    received_at: datetime
    values: dict[str, int | str]
    label: int | None


def snapshots(batch: Batch, cutoffs: Cutoffs) -> Iterator[Snapshot]:
    """Consume a normalized batch in receipt order. Ties never observe each other."""
    histories: dict[tuple[str, str, str], History] = defaultdict(History)
    previous = None
    for now, group in groupby(batch.events, attrgetter("received_at")):
        if previous is not None and now < previous:
            raise DataError("batch must be ordered by receipt")
        previous = now
        if now >= cutoffs.as_of:
            break
        split, end = cutoffs.window(now)
        pending = []
        for event in group:
            history = histories[event.tenant_id, event.account_id, event.currency]
            known = event.label_available_at
            label = event.label if known is not None and known < end else None
            yield Snapshot(split, event.tenant_id, event.event_id, now, history.values(event), label)
            pending.append((history, event))
        for history, event in pending:
            history.add(event)
