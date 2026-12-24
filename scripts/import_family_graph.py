"""Import the family health evidence package into an explicit local sandbox."""

from __future__ import annotations

import argparse
import os
from urllib.parse import urlsplit

from src.family_evidence_graph import (
    activate_family_release,
    graph_snapshot,
    import_family_graph,
)
from src.neo4j_utils import Neo4jConnection


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--uri",
        required=True,
        help="Dedicated local Bolt endpoint on a non-default port",
    )
    parser.add_argument(
        "--activate", metavar="VERSION", help="Activate a previously imported release"
    )
    args = parser.parse_args()
    uri = urlsplit(args.uri)
    if (
        uri.scheme != "bolt"
        or uri.hostname not in ("127.0.0.1", "localhost", "::1")
        or uri.port is None
        or uri.port in (7473, 7474, 7687)
        or uri.username
        or uri.password
        or uri.path
        or uri.query
        or uri.fragment
    ):
        parser.error(
            "Use the isolated instance explicitly, e.g. bolt://127.0.0.1:17697"
        )
    with Neo4jConnection(
        uri=args.uri,
        user="neo4j",
        password=os.getenv("MEDQA_FAMILY_GRAPH_PASSWORD", ""),
    ) as conn:
        if args.activate:
            if not activate_family_release(conn, args.activate):
                parser.exit(1, "Unknown family graph release\n")
            print(f"Active release {args.activate}")
        else:
            version = import_family_graph(conn)
            print(f"Active release {version} ({len(graph_snapshot()[1])} facts)")


if __name__ == "__main__":
    main()
