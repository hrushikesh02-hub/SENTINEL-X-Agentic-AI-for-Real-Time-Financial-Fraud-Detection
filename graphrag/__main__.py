"""Ask a bounded question about one payment in the local Sparkov graph."""

import argparse
import json
from pathlib import Path

from neo4j.exceptions import DriverError, Neo4jError

from graph_intelligence.payments import TENANT

from .evidence import Scope, authorize_export, retrieve
from .report import render
from .search import TOPICS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event-id", required=True)
    parser.add_argument("--question", required=True)
    parser.add_argument("--hours", type=int, default=24)
    parser.add_argument("--graph-only", action="store_true", help="omit review notes")
    parser.add_argument("--report", type=Path, help="new local HTML file")
    args = parser.parse_args()
    scope = Scope(TENANT, args.event_id, frozenset() if args.graph_only else TOPICS)
    try:
        result = retrieve(scope, args.event_id, args.question, args.hours)
        authorize_export(scope, result)
        if args.report:
            render(args.report, scope, result)
        print(json.dumps(result, indent=2))
    except (DriverError, Neo4jError) as exc:
        parser.error(f"Neo4j operation failed ({getattr(exc, 'code', type(exc).__name__)})")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
