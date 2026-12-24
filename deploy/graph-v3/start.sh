#!/bin/bash
set -euo pipefail
cd /opt/medqa/seed
sha256sum -c seed.sha256
rm -f /data/.medqa-v3-ready
/startup/docker-entrypoint.sh neo4j &
server_pid=$!
trap 'kill -TERM "$server_pid" 2>/dev/null || true; wait "$server_pid" || true' TERM INT
export NEO4J_USERNAME=neo4j
export NEO4J_PASSWORD="${MEDQA_GRAPH_PASSWORD:?MEDQA_GRAPH_PASSWORD is required}"
ready=false
for attempt in $(seq 1 120); do
    if ! kill -0 "$server_pid" 2>/dev/null; then
        wait "$server_pid"
        exit 1
    fi
    if cypher-shell --format plain 'RETURN 1' >/dev/null 2>&1; then
        ready=true
        break
    fi
    sleep 2
done
if [ "$ready" != true ]; then
    echo 'Neo4j startup timed out' >&2
    kill -TERM "$server_pid" 2>/dev/null || true
    wait "$server_pid" || true
    exit 1
fi
if ! cypher-shell --format plain --file seed.cypher; then
    echo 'MedQA knowledge package import failed' >&2
    kill -TERM "$server_pid" 2>/dev/null || true
    wait "$server_pid" || true
    exit 1
fi
cp seed.sha256 /data/.medqa-v3-ready
echo 'MedQA V3 combined knowledge package is ready'
wait "$server_pid"
