"""Start the real API using a temporary copy of existing retrieval storage."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> None:
    """Only copy caches; no reindex, Neo4j writes, or production log writes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8330)
    parser.add_argument("--web-port", type=int, default=3319)
    parser.add_argument("--models-dir", type=Path, help="Existing read-only local model directory")
    args = parser.parse_args()
    from src.config import get_config

    config = get_config()
    if args.models_dir:
        config.embedding_local_path = str(args.models_dir / "bge-small-zh-v1.5")
    original = config.cache_dir.resolve()
    with tempfile.TemporaryDirectory(prefix="medqa-product-isolated-") as directory:
        destination = Path(directory) / "retrieval"
        shutil.copytree(original, destination)
        config.cache_dir = destination
        os.environ["APP_ORIGINS"] = f"http://127.0.0.1:{args.web_port},http://localhost:{args.web_port}"
        os.environ["RATE_LIMIT_CHAT_PER_MINUTE"] = "200"
        from src import monitoring

        monitoring._DEFAULT_LOG_NAME = Path(directory) / "test-run.jsonl"
        import uvicorn

        from api.main import app

        print(
            json.dumps(
                {
                    "isolated": True,
                    "cache_files": len(list(destination.rglob("*"))),
                    "neo4j": "existing read-only retriever, availability observed during requests",
                    "port": args.port,
                }
            ),
            flush=True,
        )
        uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
