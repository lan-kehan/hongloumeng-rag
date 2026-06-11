import re
import json


def split_chapters(text, output_path="data/processed/chapters.jsonl"):
    """Split text into 120 chapters based on 回目 markers."""
    # Match patterns like "第一回", "第二回", ..., "第一百二十回"
    pattern = r"(第[一二三四五六七八九十百零\d]+回\s.*?)(?=\n第[一二三四五六七八九十百零\d]+回\s|\Z)"

    matches = list(re.finditer(pattern, text, re.DOTALL))
    chapters = []

    for i, m in enumerate(matches):
        block = m.group(1).strip()
        title_match = re.match(r"(第[一二三四五六七八九十百零\d]+回\s[^\n]*)", block)
        title = title_match.group(1) if title_match else f"第{i+1}回"
        body = block[len(title):].strip() if title_match else block

        # Skip non-content (preface etc.)
        if i == 0 and len(body) < 500:
            continue

        chapter_id = i + 1 if i < len(matches) else len(chapters) + 1
        chapters.append({
            "chapter_id": chapter_id,
            "chapter_title": title.strip(),
            "text": body,
        })

    # Write
    with open(output_path, "w", encoding="utf-8") as f:
        for ch in chapters:
            f.write(json.dumps(ch, ensure_ascii=False) + "\n")

    return chapters
