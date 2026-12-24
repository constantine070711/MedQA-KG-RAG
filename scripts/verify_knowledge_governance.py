"""Exercise source holds, conflicts and rollback on a disposable Neo4j.

Requires the isolated test port. The daily V3 and original graph are excluded.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
from typing import Any
from unittest.mock import patch

from src.family_evidence_graph import (
    activate_family_release,
    import_family_graph,
    retrieve_family_edges,
)
from src.knowledge_governance import apply_governance
from src.knowledge_topics import topic_chunks, topic_data
from src.neo4j_utils import Neo4jConnection


def verify(conn: Neo4jConnection) -> dict[str, Any]:
    baseline = copy.deepcopy(topic_data())
    initial = import_family_graph(conn)
    chunks = topic_chunks("每天饮水量多少合适", rank_family=False)
    expected = {c["chunk_id"].removeprefix("topic-") for c in chunks}
    assert expected <= {e["properties"]["fact_id"] for e in retrieve_family_edges(conn, chunks)}
    before = conn.execute("MATCH (n) RETURN count(n) AS count")[0]["count"]
    assert import_family_graph(conn) == initial
    assert conn.execute("MATCH (n) RETURN count(n) AS count")[0]["count"] == before
    governance = {"schema_version": "1.0", "fact_states": {"WAT-01": {"state": "withdrawn", "reason": "synthetic withdrawal"}},
                  "source_states": {}, "conflicts": [{"id": "synthetic-conflict", "fact_ids": ["WAT-02", "WAT-03"], "status": "open", "reason": "synthetic review"}], "history": []}
    held = apply_governance(baseline, governance)
    with patch("src.family_evidence_graph.topic_data", return_value=held):
        held_version = import_family_graph(conn)
        assert not retrieve_family_edges(conn, chunks)
    # Restoring only an old graph while serving another source package refuses
    # cross-version graph evidence until both installed packages agree again.
    assert not retrieve_family_edges(conn, chunks)
    assert activate_family_release(conn, initial)
    assert expected <= {e["properties"]["fact_id"] for e in retrieve_family_edges(conn, chunks)}
    empty = copy.deepcopy(baseline)
    empty["topics"] = []
    with patch("src.family_evidence_graph.topic_data", return_value=empty):
        empty_version = import_family_graph(conn)
        assert not retrieve_family_edges(conn, chunks)
    assert activate_family_release(conn, initial)
    return {"scope": "Disposable real Neo4j, synthetic operational states; daily/original graphs excluded",
            "checks": {"idempotent_import": True, "withdrawn_and_conflicted_facts_withheld": True,
                       "package_version_mismatch_withheld": True, "stored_release_rollback": True,
                       "empty_release_deactivates_all_facts": True},
            "versions": {"baseline": initial, "held": held_version, "empty": empty_version}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    password = os.getenv("MEDQA_GOVERNANCE_TEST_PASSWORD")
    if not password or args.output.exists():
        parser.error("Set MEDQA_GOVERNANCE_TEST_PASSWORD and use a new report path")
    with Neo4jConnection(uri="bolt://127.0.0.1:17698", user="neo4j", password=password) as conn:
        report = verify(conn)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Disposable governance checks:", len(report["checks"]))


if __name__ == "__main__":
    main()
