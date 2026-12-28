"""Generate an offline fixture. Labels are random plumbing checks only."""

import csv
from datetime import timedelta
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from .contract import COLUMNS, SCHEMA_VERSION, DataError, timestamp, utc_text
from .features import Cutoffs
from .pipeline import Source, prepare

START = timestamp("2026-01-01T00:00:00Z")
DEMO_CUTS = Cutoffs(*(START + timedelta(days=n) for n in (18, 24, 30)))


def generate(path: Path, seed: int) -> None:
    rng = Random(seed)
    rows = []
    for i in range(9000):
        # One first receipt per slot, delayed occurrence and occasional missing fields.
        receipt = START + timedelta(seconds=288 * i + rng.randrange(288))
        occurred = receipt - timedelta(seconds=rng.randrange(3600))
        account = rng.randrange(40)
        device = "" if rng.randrange(10) == 0 else f"dev-{account}-{rng.randrange(2)}"
        label = available = ""
        if rng.randrange(10):
            label = str(int(rng.randrange(20) == 0))
            available = utc_text(receipt + timedelta(hours=rng.randrange(1, 73)))
        rows.append((
            SCHEMA_VERSION, f"tenant-{rng.randrange(2)}", f"event-{i:05d}",
            f"account-{account}", f"dest-{rng.randrange(25)}", device,
            utc_text(occurred), utc_text(receipt), rng.randrange(1, 100001),
            rng.choice(("INR", "USD")), label, available,
        ))
    rows.extend(rows[::100])
    rng.shuffle(rows)
    with path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(COLUMNS)
        writer.writerows(rows)


def demo(output: Path, seed: int = 42) -> dict:
    if not 0 <= seed < 2**32:
        raise DataError("seed must be an unsigned 32-bit integer")
    if output.exists() or output.is_symlink():
        raise DataError("demo output already exists")
    source = Source(f"synthetic-v1-seed-{seed}", "generated-locally", "disposable-fixture")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".demo-") as temporary:
        folder = Path(temporary) / "demo"
        folder.mkdir()
        path = folder / "events.csv"
        generate(path, seed)
        manifest = prepare(path, folder / "prepared", source, DEMO_CUTS)
        folder.rename(output)
    return manifest
