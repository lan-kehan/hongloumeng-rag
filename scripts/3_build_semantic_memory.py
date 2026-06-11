"""Step 3: Build semantic memory from chapter-level units."""
import sys
import json
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dotenv import load_dotenv
load_dotenv()

from src.memory.schema import init_db
from src.memory.semantic_memory import build_semantic_memory

PROCESSED_DIR = Path(os.getenv("PROCESSED_PATH", "data/processed"))
GRAPH_PATH = Path(os.getenv("GRAPH_PATH", "data/memory"))


def main():
    print("=" * 50)
    print("Step 3: Building Semantic Memory")
    print("=" * 50)

    with open(PROCESSED_DIR / "chapter_units.jsonl", encoding="utf-8") as f:
        chapter_units = [json.loads(line) for line in f if line.strip()]

    with open(PROCESSED_DIR / "entities.json", encoding="utf-8") as f:
        entities = json.load(f)

    conn = init_db()

    # TEST MODE: first 10 chapters
    test_mode = False
    if test_mode:
        print("\n*** TEST MODE: processing first 10 chapters ***")
        chapter_units = chapter_units[:10]

    G, all_triples = build_semantic_memory(conn, chapter_units, entities)

    # Save triples for vector index
    semantic_dir = GRAPH_PATH / "semantic"
    semantic_dir.mkdir(parents=True, exist_ok=True)
    with open(semantic_dir / "semantic_triples.jsonl", "w", encoding="utf-8") as f:
        for t in all_triples:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")

    conn.close()
    print("\n=== Semantic Memory Complete ===")


if __name__ == "__main__":
    main()
