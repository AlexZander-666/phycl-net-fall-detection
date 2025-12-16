#!/usr/bin/env python
"""Build the local Safe-RAG vector store as mandated by plan.md §3.4."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.safe_rag.vector_store import (  # noqa: E402
    CorpusLoader,
    LocalVectorStore,
    VectorStoreConfig,
    dump_manifest,
)

DEFAULT_CORPUS = REPO_ROOT / "assets" / "rag" / "corpus"
DEFAULT_VECTOR_DIR = REPO_ROOT / "assets" / "rag" / "vector_store"
DEFAULT_MANIFEST = DEFAULT_VECTOR_DIR / "manifest.json"
DEFAULT_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"
LOG_FILE = REPO_ROOT / "logs" / "build_local_rag.log"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build or refresh the local Safe-RAG vector store.")
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS, help="Folder containing markdown/txt/docx corpora")
    parser.add_argument("--output", type=Path, default=DEFAULT_VECTOR_DIR, help="Directory for Chroma persistence")
    parser.add_argument("--collection", type=str, default="care_rag", help="Chroma collection name")
    parser.add_argument("--model", type=str, default=DEFAULT_MODEL, help="SentenceTransformer model name")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST, help="Manifest JSON output path")
    parser.add_argument("--limit", type=int, default=0, help="Ingest only the first N documents (0 = all)")
    return parser.parse_args()


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
        ],
    )


def build_vector_store(args: argparse.Namespace) -> Dict[str, Any]:
    loader = CorpusLoader()
    documents = loader.load_documents(args.corpus)
    if args.limit:
        documents = documents[: args.limit]

    config = VectorStoreConfig(
        persist_dir=args.output,
        collection=args.collection,
        model_name=args.model,
    )
    store = LocalVectorStore(config=config)
    manifest = store.rebuild(documents)
    manifest.update(
        {
            "corpus": str(args.corpus),
            "limit": args.limit,
        }
    )
    return manifest


def main() -> int:
    args = parse_args()
    setup_logging()
    logger = logging.getLogger("build_local_rag")
    args.corpus = args.corpus.expanduser().resolve()
    args.output = args.output.expanduser().resolve()
    args.manifest = args.manifest.expanduser().resolve()

    try:
        manifest = build_vector_store(args)
    except Exception as exc:
        logger.error("Failed to build vector store: %s", exc)
        return 1

    dump_manifest(manifest, args.manifest)
    logger.info(
        "Vector store ready: %s docs -> %s (collection=%s, model=%s)",
        manifest["document_count"],
        manifest["persist_dir"],
        manifest["collection"],
        manifest["model_name"],
    )
    logger.info("Manifest saved to %s", args.manifest)
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
