"""Prepare a reproducible local dataset and publish only complete runs."""

import csv
import hashlib
import io
import json
from contextlib import ExitStack
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from .contract import IDENTIFIER, SCHEMA_VERSION, Batch, DataError, read_batch, utc_text
from .features import FEATURES, FEATURE_VERSION, SPLITS, Cutoffs, snapshots

KEYS = ("tenant_id", "event_id")


@dataclass(frozen=True)
class Source:
    source_id: str
    permission_ref: str
    retention_ref: str

    def __post_init__(self) -> None:
        if not all(IDENTIFIER.fullmatch(value) for value in asdict(self).values()):
            raise DataError("use short, non-sensitive source and policy identifiers")


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def load_input(path: Path) -> tuple[Batch, str]:
    # Parse exactly the bytes that were hashed, even if the source later changes.
    raw = path.read_bytes()
    with io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", newline="") as stream:
        return read_batch(stream), hashlib.sha256(raw).hexdigest()


def export(batch: Batch, cutoffs: Cutoffs, folder: Path) -> dict:
    profiles = {
        split: {"rows": 0, "missing_device": 0, "known_labels": 0,
                "unknown_labels": 0, "by_currency": {}}
        for split in SPLITS
    }
    with ExitStack() as stack:
        writers = {}
        for split in SPLITS:
            for kind, fields in (("features", (*KEYS, "received_at", *FEATURES)),
                                 ("labels", (*KEYS, "label"))):
                path = folder / f"{split}_{kind}.csv"
                handle = stack.enter_context(path.open("x", encoding="utf-8", newline=""))
                writer = csv.writer(handle, lineterminator="\n")
                writer.writerow(fields)
                writers[split, kind] = writer

        for row in snapshots(batch, cutoffs):
            key = row.tenant_id, row.event_id
            writers[row.split, "features"].writerow(
                (*key, utc_text(row.received_at), *(row.values[name] for name in FEATURES))
            )
            writers[row.split, "labels"].writerow((*key, row.label))
            profile = profiles[row.split]
            when = utc_text(row.received_at)
            profile.setdefault("first_receipt", when)
            profile["last_receipt"] = when
            profile["rows"] += 1
            profile["missing_device"] += row.values["device_missing"]
            profile["unknown_labels" if row.label is None else "known_labels"] += 1
            if row.split == "train" and row.label is not None:
                counts = profile.setdefault("label_counts", {"0": 0, "1": 0})
                counts[str(row.label)] += 1
            amount = row.values["amount_minor"]
            currency = profile["by_currency"].setdefault(
                row.values["currency"], {"rows": 0, "min_minor": amount, "max_minor": amount}
            )
            currency["rows"] += 1
            currency["min_minor"] = min(currency["min_minor"], amount)
            currency["max_minor"] = max(currency["max_minor"], amount)

    for split, profile in profiles.items():
        if not profile["rows"]:
            raise DataError(f"empty {split} split, check receipt times and cutoffs")
    return profiles


def prepare(input_csv: Path, output: Path, source: Source, cutoffs: Cutoffs) -> dict:
    if output.exists() or output.is_symlink():
        raise DataError("output already exists, choose a new run directory")
    batch, checksum = load_input(input_csv)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".preparing-") as temporary:
        folder = Path(temporary) / "result"
        folder.mkdir()
        profiles = export(batch, cutoffs, folder)
        total = len(batch.events)
        manifest = {
            "schema_version": SCHEMA_VERSION,
            "feature_version": FEATURE_VERSION,
            "pipeline_sha256": {
                name: digest(Path(__file__).with_name(name))
                for name in ("contract.py", "features.py", "pipeline.py")
            },
            "source": asdict(source),
            "input_sha256": checksum,
            "cutoffs_exclusive_utc": {k: utc_text(v) for k, v in asdict(cutoffs).items()},
            "feature_columns": list(FEATURES),
            "join_keys": list(KEYS),
            "input_rows": total + batch.duplicates,
            "duplicates_removed": batch.duplicates,
            "excluded_at_or_after_as_of": total - sum(p["rows"] for p in profiles.values()),
            "splits": profiles,
            "output_sha256": {p.name: digest(p) for p in folder.glob("*.csv")},
        }
        (folder / "manifest.json").write_text(
            json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        folder.rename(output)
    return manifest
