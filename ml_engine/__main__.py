"""Run Phase 03 against the fixed local Sparkov snapshot."""

import argparse
import re
from pathlib import Path

from .experiment import ARTIFACTS, freeze, holdout, score, track


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("train", "evaluate", "track", "score"))
    parser.add_argument("--run", required=True, help="local artifact directory name")
    parser.add_argument("--input", type=Path, help="Phase 02 feature CSV for scoring")
    parser.add_argument("--output", type=Path, help="new CSV for local scores")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.run) or args.run == "mlruns":
        parser.error("invalid run name")
    folder = ARTIFACTS / args.run
    try:
        if args.action == "train":
            info = freeze(folder)
            print("Selected on validation:", info["winner"])
            for method, row in info["validation"].items():
                print(method, "AP", round(row["average_precision"], 6))
        elif args.action == "evaluate":
            test = holdout(folder)
            for method, row in test["methods"].items():
                print(method, "AP", round(row["average_precision"], 6), row["frozen"])
        elif args.action == "track":
            print("Local MLflow run:", track(folder))
        else:
            if not args.input or not args.output:
                parser.error("score requires --input and --output")
            score(folder, args.input, args.output)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
