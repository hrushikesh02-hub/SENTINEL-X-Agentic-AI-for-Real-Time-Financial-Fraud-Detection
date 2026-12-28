"""Normalize the Q1 2019 slice of kartik2112/fraud-detection v1."""

import csv
import io
import json
import re
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from .contract import COLUMNS, SCHEMA_VERSION, DataError, timestamp
from .features import Cutoffs
from .pipeline import Source, digest, prepare

START = "2019-01-01"
END = "2019-04-01"
CUTS = Cutoffs(*(timestamp(day + "T00:00:00Z") for day in ("2019-02-24", "2019-03-14", END)))
MEMBER = "fraudTrain.csv"
REQUIRED = {"trans_date_trans_time", "trans_num", "cc_num", "merchant", "amt", "is_fraud"}


def alias(kind: str, value: str) -> str:
    if not value.strip():
        raise DataError(f"missing Sparkov {kind}")
    return kind + "-" + sha256(value.encode("utf-8")).hexdigest()[:24]


def normalize(archive: Path, destination: Path) -> None:
    """Read the training member without extracting the original personal fields."""
    try:
        with ZipFile(archive) as z, z.open(MEMBER) as raw, destination.open(
            "x", encoding="utf-8", newline=""
        ) as out:
            reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""),
                                    strict=True)
            fields = reader.fieldnames or []
            if not REQUIRED.issubset(fields) or len(fields) != len(set(fields)):
                raise DataError("invalid Sparkov header")
            writer = csv.writer(out, lineterminator="\n")
            writer.writerow(COLUMNS)
            for row in reader:
                if None in row or None in row.values():
                    raise DataError(f"malformed Sparkov line {reader.line_num}")
                when = row["trans_date_trans_time"]
                if not START <= when[:10] < END:
                    continue
                if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}", when):
                    raise DataError(f"invalid Sparkov time on line {reader.line_num}")
                if not re.fullmatch(r"[0-9]{1,16}(\.[0-9]{1,2})?", row["amt"]):
                    raise DataError(f"invalid Sparkov amount on line {reader.line_num}")
                if row["is_fraud"] not in ("0", "1"):
                    raise DataError(f"invalid Sparkov label on line {reader.line_num}")
                utc = when.replace(" ", "T") + "Z"
                writer.writerow((
                    SCHEMA_VERSION, "sparkov", row["trans_num"], alias("card", row["cc_num"]),
                    alias("merchant", row["merchant"]), "", utc, utc,
                    int(Decimal(row["amt"]) * 100), "USD", row["is_fraud"], utc,
                ))
    except (KeyError, BadZipFile, UnicodeError, csv.Error):
        raise DataError("expected a valid Sparkov ZIP containing fraudTrain.csv") from None


def prepare_sparkov(archive: Path, output: Path) -> dict:
    if output.exists() or output.is_symlink():
        raise DataError("benchmark output already exists")
    source = Source("sparkov-v1-2019q1", "Kaggle-CC0", "local-research")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".sparkov-") as temp:
        folder = Path(temp) / "benchmark"
        folder.mkdir()
        events = folder / "events.csv"
        normalize(archive, events)
        manifest = prepare(events, folder / "prepared", source, CUTS)
        provenance = {
            "dataset": "https://www.kaggle.com/datasets/kartik2112/fraud-detection/versions/1",
            "archive_sha256": digest(archive),
            "adapter_sha256": digest(Path(__file__)),
            "member": MEMBER,
            "start_inclusive": START,
            "end_exclusive": END,
            "events_sha256": manifest["input_sha256"],
            "assumptions": [
                "USD amounts and simulation clock interpreted as UTC",
                "Immediate receipt and label availability for offline benchmarking only",
                "Device not provided",
            ],
        }
        (folder / "source.json").write_text(
            json.dumps(provenance, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        folder.rename(output)
    return manifest
