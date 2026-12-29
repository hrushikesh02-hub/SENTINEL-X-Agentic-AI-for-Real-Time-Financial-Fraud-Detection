"""Train, score or explain the fixed local Sparkov snapshot."""

import argparse
import re
from pathlib import Path

from .experiment import ARTIFACTS, freeze, holdout, score, track
from .explain import explain


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("train", "evaluate", "track", "score", "explain"))
    parser.add_argument("--run", required=True, help="local artifact directory name")
    parser.add_argument("--input", type=Path, help="Phase 02 feature CSV for scoring")
    parser.add_argument("--output", type=Path, help="new score CSV or explanation directory")
    parser.add_argument("--split", choices=("train", "validation", "test"),
                        help="explanation split (default validation)")
    parser.add_argument("--event-id", help="explain one Sparkov transaction in this split")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.run) or args.run == "mlruns":
        parser.error("invalid run name")
    folder = ARTIFACTS / args.run
    if args.action != "explain" and (args.split or args.event_id is not None):
        parser.error("--split and --event-id apply only to explain")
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
        elif args.action == "explain":
            if not args.output or args.input:
                parser.error("explain requires --output and reads a pinned split instead of --input")
            report = explain(folder, args.output, args.split or "validation", args.event_id)
            print(f"Explained {report['rows']} rows, {report['review_candidates']} review candidates")
            print(f"Maximum score reconstruction error {report['max_score_error']:.3g}")
        else:
            if not args.input or not args.output:
                parser.error("score requires --input and --output")
            score(folder, args.input, args.output)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
