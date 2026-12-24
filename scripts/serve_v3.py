"""Run the daily V3 API with the independent graph and its own retrieval cache."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--web-port", type=int, default=3000)
    args = parser.parse_args()
    from dotenv import dotenv_values

    from src.config import get_config

    local = dotenv_values(ROOT / ".env.v3-knowledge.local")
    password = local.get("MEDQA_V3_GRAPH_PASSWORD")
    if not password:
        parser.error("Missing private .env.v3-knowledge.local graph configuration")
    cfg = get_config()
    cfg.neo4j_uri = "bolt://127.0.0.1:" + str(local.get("MEDQA_V3_BOLT_PORT") or 17687)
    cfg.neo4j_user = "neo4j"
    cfg.neo4j_password = password
    cfg.cache_dir = ROOT / "lightrag_cache_v3"
    if not (cfg.cache_dir / "graph_chunk_entity_relation.graphml").exists():
        parser.error("V3 cache missing. See docs/v3-installation.md for cache preparation or fresh indexing.")
    models = ROOT / "models/bge-small-zh-v1.5"
    if models.exists():
        cfg.embedding_local_path = str(models)
    os.environ["APP_ORIGINS"] = f"http://127.0.0.1:{args.web_port},http://localhost:{args.web_port}"
    import uvicorn

    from api.main import app

    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
