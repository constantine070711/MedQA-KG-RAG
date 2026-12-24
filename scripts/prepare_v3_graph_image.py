"""Compile installed medical and family graphs into a local Docker image seed."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from src.family_evidence_graph import graph_snapshot, import_family_graph
from src.graph_import import (
    ensure_entity_id_constraint,
    import_curated_nodes,
    import_entity_nodes,
    import_related_edges,
    parse_curated,
    parse_graphml,
)
from src.neo4j_utils import Neo4jConnection, Neo4jSchema
from src.relation_rebuild import import_relations, parse_curated_relations

ROOT = Path(__file__).resolve().parents[1]


def cypher_literal(value: Any) -> str:
    """Encode JSON-compatible values as Cypher data."""
    if isinstance(value, dict):
        return (
            "{"
            + ", ".join(
                chr(96)
                + key.replace(chr(96), chr(96) * 2)
                + chr(96)
                + ": "
                + cypher_literal(item)
                for key, item in value.items()
            )
            + "}"
        )
    if isinstance(value, list):
        return "[" + ", ".join(cypher_literal(item) for item in value) + "]"
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


class SeedWriter(Neo4jConnection):
    """Reuse normal import operations while recording their parameterized data."""

    def __init__(self) -> None:
        self.schema: list[str] = []
        self.data: list[str] = []

    def execute(
        self, query: str, params: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        params = params or {}
        statement = re.sub(
            r"\$([a-zA-Z_][a-zA-Z_0-9]*)",
            lambda match: cypher_literal(params[match[1]]),
            query,
        )
        destination = self.schema if query.strip().startswith("CREATE ") else self.data
        destination.append(statement.strip().rstrip(";") + ";")
        return []


def build_seed(graphml: Path, output: Path) -> dict[str, Any]:
    """Validate existing input before publishing the combined image seed."""
    graph = parse_graphml(graphml)
    curated = parse_curated(ROOT / "data/entities/entities.json")
    relations = parse_curated_relations(
        ROOT / "data/raw", ROOT / "data/entities/entities.json"
    )
    if graph["skipped_nodes"] or graph["skipped_edges"] or curated["skipped"]:
        raise ValueError("Input graph contains rejected records")
    if not graph["nodes"] or not graph["edges"] or not curated["nodes"]:
        raise ValueError("Combined image requires the existing medical graph")
    recorder = SeedWriter()
    schema = Neo4jSchema().bootstrap(recorder)
    if schema["failed"] or not ensure_entity_id_constraint(recorder)["ok"]:
        raise ValueError("Cannot compile graph schema")
    batches = [
        import_entity_nodes(recorder, graph["nodes"]),
        import_related_edges(recorder, graph["edges"]),
    ]
    for label in sorted({node["label"] for node in curated["nodes"]}):
        batches.append(
            import_curated_nodes(
                recorder, label, [n for n in curated["nodes"] if n["label"] == label]
            )
        )
    batches.extend(import_relations(recorder, relations["relations"]).values())
    if any(batch["errors"] for batch in batches):
        raise ValueError("Cannot compile complete medical graph")
    family_version = import_family_graph(recorder)
    inputs = [
        ROOT / "data/entities/entities.json",
        *sorted((ROOT / "data/raw").rglob("*.md")),
        *sorted((ROOT / "data/topics").glob("*.json")),
    ]
    input_hashes = {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in inputs
    }
    input_hashes["medical_graphml"] = hashlib.sha256(graphml.read_bytes()).hexdigest()
    fingerprint = hashlib.sha256(
        json.dumps(input_hashes, sort_keys=True).encode()
    ).hexdigest()
    marker = {
        "fingerprint": fingerprint,
        "family_version": family_version,
        "medical_entities": len(graph["nodes"]),
        "medical_relationships": len(graph["edges"]),
        "curated_entities": len(curated["nodes"]),
        "curated_relationships": len(relations["relations"]),
        "family_facts": len(graph_snapshot()[1]),
    }
    recorder.execute(
        "MERGE (p:MedqaKnowledgePackage {id: 'medqa-v3-combined'}) SET p += $props",
        {"props": marker},
    )
    body = "\n\n".join([*recorder.schema, ":begin", *recorder.data, ":commit"]) + "\n"
    output.mkdir(parents=True, exist_ok=True)
    (output / "seed.cypher").write_text(body, encoding="utf-8", newline="\n")
    manifest = {
        "schema_version": "1.0",
        **marker,
        "inputs": input_hashes,
        "unresolved_medical_mentions": relations["stats"]["unresolved_mentions"],
        "limitations": [
            "Raw LightRAG extraction is not professional medical verification.",
            "Installed project knowledge only; no research datasets or general model weights.",
        ],
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    checksums = [
        hashlib.sha256((output / name).read_bytes()).hexdigest() + "  " + name
        for name in ("seed.cypher", "manifest.json")
    ]
    (output / "seed.sha256").write_text(
        "\n".join(checksums) + "\n", encoding="utf-8", newline="\n"
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--graphml",
        type=Path,
        required=True,
        help="Read-only graphml from the existing medical index",
    )
    args = parser.parse_args()
    manifest = build_seed(args.graphml, ROOT / "deploy/graph-v3/seed")
    print(
        json.dumps(
            {
                key: value
                for key, value in manifest.items()
                if key not in {"inputs", "limitations"}
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
