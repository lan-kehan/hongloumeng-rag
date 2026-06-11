"""Build only the vector indexes used by /api/ask."""
import json
import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv

from src.memory.vector_store import (
    get_client,
    index_episode_units,
    index_paragraph_units,
    index_semantic_triples,
)

PROCESSED_DIR = Path(os.getenv("PROCESSED_PATH", "data/processed"))
SQLITE_PATH = os.getenv("SQLITE_PATH", "data/memory/memory.sqlite")


def main():
    load_dotenv()
    print("=" * 50)
    print("Building runtime vector index")
    print("=" * 50)

    client = get_client()

    with open(PROCESSED_DIR / "paragraphs.jsonl", encoding="utf-8") as f:
        paragraphs = [json.loads(line) for line in f if line.strip()]

    with open(PROCESSED_DIR / "chapter_units.jsonl", encoding="utf-8") as f:
        chapter_units = [json.loads(line) for line in f if line.strip()]

    print("\n[1/3] Indexing paragraph episode units...")
    index_paragraph_units(client, paragraphs, batch_size=64)

    print("\n[2/3] Indexing chapter episode units...")
    index_episode_units(client, chapter_units, batch_size=64)

    conn = sqlite3.connect(SQLITE_PATH)
    cur = conn.execute("SELECT * FROM semantic_triples")
    rows = cur.fetchall()
    cols = [d[0] for d in cur.description]
    conn.close()

    semantic_triples = [dict(zip(cols, row)) for row in rows]
    print("\n[3/3] Indexing semantic triples...")
    index_semantic_triples(client, semantic_triples, batch_size=64)

    print("\n=== Runtime Vector Index Complete ===")


if __name__ == "__main__":
    main()
