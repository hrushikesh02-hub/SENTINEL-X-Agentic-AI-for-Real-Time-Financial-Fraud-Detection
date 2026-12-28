"""Strict, versioned CSV input contract. Errors never include raw field values."""

import csv
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import TextIO

SCHEMA_VERSION = "1"
COLUMNS = (
    "schema_version", "tenant_id", "event_id", "account_id", "counterparty_id",
    "device_id", "event_time", "received_at", "amount_minor", "currency",
    "label", "label_available_at",
)
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(Z|[+-][0-9]{2}:[0-9]{2})")


class DataError(ValueError):
    """A safe validation error suitable for display to an operator."""


def timestamp(value: str) -> datetime:
    if not TIMESTAMP.fullmatch(value) or value.endswith("-00:00"):
        raise DataError("expected a timestamp with explicit UTC offset")
    if not value.endswith("Z") and int(value[-2:]) >= 60:
        raise DataError("invalid offset minutes")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise DataError("invalid timestamp") from None


def utc_text(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True, slots=True)
class Transaction:
    tenant_id: str
    event_id: str
    account_id: str
    counterparty_id: str
    device_id: str
    event_time: datetime
    received_at: datetime
    amount_minor: int
    currency: str
    label: int | None
    label_available_at: datetime | None


@dataclass(frozen=True)
class Batch:
    events: list[Transaction]
    duplicates: int


def parse(row: dict[str, str]) -> Transaction:
    if row["schema_version"] != SCHEMA_VERSION:
        raise DataError("unsupported schema_version")
    for name in ("tenant_id", "event_id", "account_id", "counterparty_id", "device_id"):
        if name == "device_id" and not row[name]:
            continue
        if not IDENTIFIER.fullmatch(row[name]):
            raise DataError(f"invalid {name}")
    if not re.fullmatch(r"[1-9][0-9]{0,17}", row["amount_minor"]):
        raise DataError("expected positive integer amount_minor of at most 18 digits")
    if not re.fullmatch(r"[A-Z]{3}", row["currency"]):
        raise DataError("invalid currency format")

    event = timestamp(row["event_time"])
    receipt = timestamp(row["received_at"])
    if event > receipt:
        raise DataError("event_time after received_at")
    label = row["label"]
    available = row["label_available_at"]
    if label not in ("", "0", "1") or bool(label) != bool(available):
        raise DataError("invalid label or missing paired label timestamp")
    known = timestamp(available) if available else None
    if known and known < receipt:
        raise DataError("label precedes receipt")

    return Transaction(
        row["tenant_id"], row["event_id"], row["account_id"], row["counterparty_id"],
        row["device_id"], event, receipt, int(row["amount_minor"]), row["currency"],
        int(label) if label else None, known,
    )


def read_batch(stream: TextIO) -> Batch:
    reader = csv.reader(stream, strict=True)
    unique: dict[tuple[str, str], Transaction] = {}
    duplicates = 0
    try:
        header = next(reader, [])
        if sorted(header) != sorted(COLUMNS):
            raise DataError("expected the exact version 1 column set")
        for fields in reader:
            if len(fields) != len(header):
                raise DataError("wrong number of fields")
            event = parse(dict(zip(header, fields)))
            key = event.tenant_id, event.event_id
            previous = unique.get(key)
            if previous is None:
                unique[key] = event
            elif previous != event:
                raise DataError("conflicting tenant and event ID")
            else:
                duplicates += 1
    except DataError as exc:
        raise DataError(f"line {reader.line_num}: {exc}") from None
    except (csv.Error, UnicodeError):
        raise DataError(f"invalid UTF-8 or CSV near line {reader.line_num}") from None
    if not unique:
        raise DataError("empty transaction batch")
    ordered = sorted(unique.values(), key=lambda e: (e.received_at, e.tenant_id, e.event_id))
    return Batch(ordered, duplicates)
