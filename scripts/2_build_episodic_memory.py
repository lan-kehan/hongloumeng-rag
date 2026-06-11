"""Step 2: Build episodic memory (paragraph + chapter scales)."""
import sys
import json
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dotenv import load_dotenv
load_dotenv()

from src.memory.schema import init_db
from src.memory.episodic_memory import build_episodic_memory

PROCESSED_DIR = Path(os.getenv("PROCESSED_PATH", "data/processed"))


def main():
    print("=" * 50)
    print("Step 2: Building Episodic Memory")
    print("=" * 50)

    # Load ingested data
    with open(PROCESSED_DIR / "chapter_units.jsonl", encoding="utf-8") as f:
        chapter_units = [json.loads(line) for line in f if line.strip()]

    with open(PROCESSED_DIR / "paragraphs.jsonl", encoding="utf-8") as f:
        paragraphs = [json.loads(line) for line in f if line.strip()]

    with open(PROCESSED_DIR / "entities.json", encoding="utf-8") as f:
        entities = json.load(f)

    # Build paragraph-level units
    para_units = []
    for p in paragraphs:
        para_units.append({
            "scale": "paragraph",
            "unit_id": p["paragraph_id"],
            "chapter_start": p["chapter_id"],
            "chapter_end": p["chapter_id"],
            "paragraph_start": p["paragraph_index"],
            "paragraph_end": p["paragraph_index"],
            "text": p["text"],
            "source_ref": p["source_ref"],
        })

    print(f"\nParagraph units: {len(para_units)}")
    print(f"Chapter units: {len(chapter_units)}")

    conn = init_db()

    # Only process first 10 chapters + first 50 paragraphs for quick test
    # Remove slicing for full run
    test_mode = False
    if test_mode:
        print("\n*** TEST MODE: processing first 10 chapters, 30 paragraphs ***")
        para_units = para_units[:30]
        chapter_units = chapter_units[:10]

    units_by_scale = {
        "paragraph": para_units,
        "chapter": chapter_units,
    }

    graphs = build_episodic_memory(conn, units_by_scale, entities)
    conn.close()

    print("\n=== Episodic Memory Complete ===")


if __name__ == "__main__":
    main()
