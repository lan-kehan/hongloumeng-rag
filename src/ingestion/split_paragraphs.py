import json
import re


MIN_PARAGRAPH_CHARS = 100
MAX_PARAGRAPH_CHARS = 1000


def _split_text_into_paragraphs(text):
    """Split chapter text into meaningful paragraphs."""
    # Remove chapter separator lines
    text = re.sub(r"^-{3,}", "", text)
    # Split by single newlines (Gutenberg format)
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    # Merge short lines into paragraphs
    paragraphs = []
    buf = ""
    for line in lines:
        if len(buf) + len(line) > MAX_PARAGRAPH_CHARS and len(buf) > MIN_PARAGRAPH_CHARS:
            paragraphs.append(buf)
            buf = line
        else:
            buf += line
    if len(buf) >= MIN_PARAGRAPH_CHARS or (buf and not paragraphs):
        paragraphs.append(buf)
    elif buf and paragraphs:
        paragraphs[-1] += buf
    return paragraphs


def split_paragraphs(chapters, output_path="data/processed/paragraphs.jsonl"):
    """Split each chapter into paragraphs."""
    paragraphs = []
    pid = 0

    for ch in chapters:
        paras = _split_text_into_paragraphs(ch["text"])
        for j, para_text in enumerate(paras):
            if len(para_text) < 50:
                continue
            pid += 1
            paragraphs.append({
                "paragraph_id": f"ch{ch['chapter_id']:03d}_p{pid:04d}",
                "chapter_id": ch["chapter_id"],
                "chapter_title": ch["chapter_title"],
                "paragraph_index": j + 1,
                "text": para_text,
                "source_ref": f"第{ch['chapter_id']}回，第{j+1}段",
            })

    with open(output_path, "w", encoding="utf-8") as f:
        for p in paragraphs:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")

    return paragraphs
