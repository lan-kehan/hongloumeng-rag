"""Step 1: Download text and split into chapters + paragraphs + arcs."""
import os
import sys
import json
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dotenv import load_dotenv
load_dotenv()

from src.ingestion.clean_text import load_raw, clean
from src.ingestion.split_chapters import split_chapters
from src.ingestion.split_paragraphs import split_paragraphs
from src.ingestion.split_arcs import split_arcs
DATA_DIR = Path("data")
RAW_PATH = Path(os.getenv("DATA_PATH", str(DATA_DIR / "raw" / "hongloumeng.txt")))
PROCESSED_DIR = Path(os.getenv("PROCESSED_PATH", str(DATA_DIR / "processed")))
ALIAS_SEED_PATH = DATA_DIR / "alias_seed.json"

# URLs for the novel text (trying multiple sources)
URLS = [
    "https://raw.githubusercontent.com/chinese-poetry/hongloumeng/master/hongloumeng.txt",
    "https://raw.githubusercontent.com/open-source-society/hongloumeng/master/hlm.txt",
]


def download_text():
    if RAW_PATH.exists() and RAW_PATH.stat().st_size > 100000:
        print(f"Text already exists at {RAW_PATH} ({RAW_PATH.stat().st_size} bytes)")
        return

    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    for url in URLS:
        try:
            print(f"Downloading from {url}...")
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                text = resp.read().decode("utf-8")
                if len(text) > 100000:
                    RAW_PATH.write_text(text, encoding="utf-8")
                    print(f"Downloaded {len(text)} chars to {RAW_PATH}")
                    return
        except Exception as e:
            print(f"  Failed: {e}")
    print("ERROR: Could not download text. Please place hongloumeng.txt manually.")
    sys.exit(1)


def main():
    print("=" * 50)
    print("Step 1: Ingestion")
    print("=" * 50)

    # 1. Download
    print("\n[1/5] Downloading text...")
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    download_text()

    # 2. Load + Clean
    print("\n[2/5] Loading and cleaning text...")
    text = load_raw(str(RAW_PATH))
    text = clean(text)
    print(f"  Cleaned text: {len(text)} chars")

    # 3. Split chapters
    print("\n[3/5] Splitting chapters...")
    chapters = split_chapters(text, output_path=str(PROCESSED_DIR / "chapters.jsonl"))
    print(f"  Found {len(chapters)} chapters")

    # 4. Split paragraphs
    print("\n[4/5] Splitting paragraphs...")
    paragraphs = split_paragraphs(chapters, output_path=str(PROCESSED_DIR / "paragraphs.jsonl"))
    print(f"  Found {len(paragraphs)} paragraphs")

    # 5. Split arcs
    print("\n[5/5] Splitting arcs...")
    arcs = split_arcs(chapters, chapters_per_arc=5, output_path=str(PROCESSED_DIR / "arcs.jsonl"))
    print(f"  Found {len(arcs)} arcs")

    # Summary
    print(f"\n=== Ingestion Complete ===")
    print(f"  Chapters:   {len(chapters)}")
    print(f"  Paragraphs: {len(paragraphs)}")
    print(f"  Arcs:       {len(arcs)}")

    # Save chapter units for downstream
    chapter_units = []
    for ch in chapters:
        chapter_units.append({
            "scale": "chapter",
            "unit_id": f"ch{ch['chapter_id']:03d}",
            "chapter_start": ch["chapter_id"],
            "chapter_end": ch["chapter_id"],
            "text": ch["text"],
            "source_ref": f"第{ch['chapter_id']}回",
        })
    with open(PROCESSED_DIR / "chapter_units.jsonl", "w", encoding="utf-8") as f:
        for u in chapter_units:
            f.write(json.dumps(u, ensure_ascii=False) + "\n")

    if ALIAS_SEED_PATH.exists():
        entities = json.loads(ALIAS_SEED_PATH.read_text(encoding="utf-8"))
        with open(PROCESSED_DIR / "entities.json", "w", encoding="utf-8") as f:
            json.dump(entities, f, ensure_ascii=False, indent=2)
    else:
        raise FileNotFoundError(f"Missing required entity seed: {ALIAS_SEED_PATH}")

    print("\nOutputs:")
    print("  data/raw/hongloumeng.txt")
    print(f"  {PROCESSED_DIR / 'chapters.jsonl'}")
    print(f"  {PROCESSED_DIR / 'paragraphs.jsonl'}")
    print(f"  {PROCESSED_DIR / 'arcs.jsonl'}")
    print(f"  {PROCESSED_DIR / 'chapter_units.jsonl'}")
    print(f"  {PROCESSED_DIR / 'entities.json'}")


if __name__ == "__main__":
    main()
