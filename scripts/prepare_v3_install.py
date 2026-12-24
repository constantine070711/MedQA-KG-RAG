"""Prepare an independent V3 cache or check local installation prerequisites."""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE_FILES = (
    "graph_chunk_entity_relation.graphml",
    "kv_store_doc_status.json", "kv_store_entity_chunks.json",
    "kv_store_full_docs.json", "kv_store_full_entities.json",
    "kv_store_full_relations.json", "kv_store_relation_chunks.json",
    "kv_store_text_chunks.json",
    "vdb_chunks.json", "vdb_entities.json", "vdb_relationships.json",
)


def validate_cache(source: Path) -> None:
    """Reject incomplete or malformed caches before creating a destination."""
    for name in CACHE_FILES:
        path = source / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing regular cache file: {name}")
        if path.suffix == ".json":
            value = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(value, dict) or not value:
                raise ValueError(f"Empty or invalid cache: {name}")
    graph = ET.parse(source / CACHE_FILES[0])
    ns = {"g": "http://graphml.graphdrawing.org/xmlns"}
    if not graph.findall(".//g:node", ns) or not graph.findall(".//g:edge", ns):
        raise ValueError("Medical GraphML must contain nodes and edges")


def copy_cache(source: Path, destination: Path) -> int:
    """Copy only index stores, never response histories, logs or backups."""
    source = source.resolve(strict=True)
    destination = destination.resolve()
    validate_cache(source)
    # mkdir without exist_ok also protects against concurrent initializers.
    destination.mkdir(parents=True, exist_ok=False)
    for name in CACHE_FILES:
        shutil.copyfile(source / name, destination / name)
    validate_cache(destination)
    return len(CACHE_FILES)


def command_ok(command: list[str]) -> bool:
    try:
        return subprocess.run(
            command, capture_output=True, timeout=30, check=False,
        ).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def check_install(root: Path = ROOT) -> dict[str, object]:
    """Return readiness flags only; never render credentials or command output."""
    checks = {
        "python_3_11_plus": sys.version_info >= (3, 11),
        "private_model_config": (root / ".env").is_file(),
        "private_graph_config": False,
        "local_embedding_model": (root / "models/bge-small-zh-v1.5/config.json").is_file(),
        "independent_cache": False,
        "graph_seed": all((root / "deploy/graph-v3/seed" / name).is_file()
                          for name in ("seed.cypher", "seed.sha256", "manifest.json")),
        "node": command_ok(["node", "--version"]),
        "npm": command_ok(["npm.cmd" if sys.platform == "win32" else "npm", "--version"]),
        "docker_daemon": command_ok(["docker", "info"]),
        "compose": command_ok(["docker", "compose", "version"]),
    }
    dependencies: dict[str, str | None] = {}
    for package in ("lightrag-hku", "openai", "sentence-transformers",
                    "neo4j", "langgraph", "fastapi", "uvicorn", "python-dotenv", "mcp"):
        try:
            dependencies[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            dependencies[package] = None
    checks["runtime_dependencies"] = all(dependencies.values())
    try:
        from dotenv import dotenv_values
        local = dotenv_values(root / ".env.v3-knowledge.local")
        password = local.get("MEDQA_V3_GRAPH_PASSWORD") or ""
        checks["private_graph_config"] = len(password) >= 8 and not password.startswith("replace-")
        model = dotenv_values(root / ".env")
        key = model.get("DEEPSEEK_API_KEY") or ""
        checks["private_model_config"] = bool(key) and "your-deepseek" not in key
    except ImportError:
        checks["private_model_config"] = False
    try:
        validate_cache(root / "lightrag_cache_v3")
        checks["independent_cache"] = True
    except (OSError, ValueError, ET.ParseError):
        pass
    return {"ready": all(checks.values()), "checks": checks, "dependencies": dependencies,
            "scope": "Local prerequisites only; not a connectivity or medical-quality check"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    cache = sub.add_parser("cache", help="Copy an authorized index into a NEW V3 directory")
    cache.add_argument("--from", dest="source", type=Path, required=True)
    check = sub.add_parser("check", help="Check prerequisites without printing secrets")
    check.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.command == "cache":
        try:
            count = copy_cache(args.source, ROOT / "lightrag_cache_v3")
        except (OSError, ValueError, ET.ParseError) as error:
            parser.exit(1, f"Cache preparation failed: {error}\n")
        print(f"Copied {count} index stores. Response caches and backups were excluded.")
    else:
        result = check_install()
        text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(text, encoding="utf-8")
        print(text)
        raise SystemExit(0 if result["ready"] else 1)


if __name__ == "__main__":
    main()
