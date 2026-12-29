"""Offline Sparkov graph commands."""

import argparse
import json
from pathlib import Path

from neo4j.exceptions import DriverError, Neo4jError

from .context import context
from .report import render
from .store import connect, project, ready


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    build = commands.add_parser("project", help="create or resume and verify the graph")
    build.add_argument("--batch-size", type=int, default=2000)
    commands.add_parser("status", help="inspect the completed snapshot watermark")
    inspect = commands.add_parser("context", help="look back from a Sparkov event")
    inspect.add_argument("--event-id", required=True)
    inspect.add_argument("--hours", type=int, default=24)
    inspect.add_argument("--limit", type=int, default=10)
    inspect.add_argument("--report", type=Path, help="new local HTML report path")
    args = parser.parse_args()
    try:
        with connect() as session:
            if args.action == "project":
                result = project(session, args.batch_size)
            elif args.action == "context":
                result = context(session, args.event_id, args.hours, args.limit)
                if args.report:
                    render(args.report, result)
            else:
                result = ready(session)
        print(json.dumps(result, indent=2))
    except (DriverError, Neo4jError) as exc:
        parser.error(f"Neo4j operation failed ({getattr(exc, 'code', type(exc).__name__)})")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
