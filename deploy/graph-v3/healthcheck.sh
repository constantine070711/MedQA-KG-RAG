#!/bin/bash
set -euo pipefail
cmp -s /opt/medqa/seed/seed.sha256 /data/.medqa-v3-ready
export NEO4J_USERNAME=neo4j
export NEO4J_PASSWORD="${MEDQA_GRAPH_PASSWORD:?}"
cypher-shell --format plain 'MATCH (p:MedqaKnowledgePackage {id: "medqa-v3-combined"}) RETURN p.fingerprint' >/dev/null
