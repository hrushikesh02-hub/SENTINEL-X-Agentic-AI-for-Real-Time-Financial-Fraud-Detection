"""Label-free projection of the immutable Phase 02 payment snapshot."""

from dataclasses import dataclass
from pathlib import Path

from data_engineering.contract import DataError, Transaction
from data_engineering.pipeline import load_input

DATA = Path(__file__).resolve().parents[1] / "datasets" / "sparkov-2019q1" / "events.csv"
SOURCE = "1e01fcef37ec5ca31f874aadf9dc5399f6d2fb587a03972c216699bf14047f64"
TENANT = "sparkov"
TOTAL = 173330


@dataclass(frozen=True, slots=True)
class Payment:
    tenant: str
    event_id: str
    card: str
    merchant: str
    event_time: int
    received_at: int
    amount_minor: int
    currency: str

    @classmethod
    def from_event(cls, event: Transaction):
        return cls(event.tenant_id, event.event_id, event.account_id, event.counterparty_id,
                   int(event.event_time.timestamp()), int(event.received_at.timestamp()),
                   event.amount_minor, event.currency)


def snapshot(path: Path = DATA) -> list[Payment]:
    batch, checksum = load_input(path)
    if checksum != SOURCE or len(batch.events) != TOTAL or batch.duplicates:
        raise DataError("expected the original Phase 02 Sparkov Q1 events.csv")
    if any(e.tenant_id != TENANT or e.currency != "USD" or e.device_id for e in batch.events):
        raise DataError("incompatible Sparkov payment schema")
    return [Payment.from_event(e) for e in batch.events]
