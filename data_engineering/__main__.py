"""Command-line interface for offline data preparation."""

import argparse
from pathlib import Path

from .contract import DataError, timestamp
from .features import Cutoffs
from .pipeline import Source, prepare


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("prepare", help="validate an authorized CSV and export splits")
    build.add_argument("--input", type=Path, required=True)
    build.add_argument("--output", type=Path, required=True, help="new run directory")
    build.add_argument("--source-id", required=True)
    build.add_argument("--permission-ref", required=True)
    build.add_argument("--retention-ref", required=True)
    for flag in ("validation-start", "test-start", "as-of"):
        build.add_argument(f"--{flag}", required=True, help="exclusive UTC split end")
    args = parser.parse_args()
    try:
        source = Source(args.source_id, args.permission_ref, args.retention_ref)
        cuts = Cutoffs(timestamp(args.validation_start), timestamp(args.test_start),
                       timestamp(args.as_of))
        manifest = prepare(args.input, args.output, source, cuts)
    except DataError as exc:
        parser.error(str(exc))
    except OSError as exc:
        parser.error(f"file operation failed ({type(exc).__name__})")
    for name, stats in manifest["splits"].items():
        print(f"{name}: {stats['rows']} rows, {stats['known_labels']} available labels")


if __name__ == "__main__":
    main()
