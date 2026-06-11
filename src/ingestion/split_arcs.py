import json


def split_arcs(chapters, chapters_per_arc=5, output_path="data/processed/arcs.jsonl"):
    """Merge consecutive chapters into narrative arcs."""
    arcs = []
    arc_id = 1
    buf = []
    start_ch = 1

    for ch in chapters:
        buf.append(ch)
        if len(buf) == chapters_per_arc or ch == chapters[-1]:
            arc_text = " ".join(c["text"] for c in buf)
            arcs.append({
                "scale": "arc",
                "unit_id": f"arc_{arc_id:03d}",
                "chapter_start": start_ch,
                "chapter_end": ch["chapter_id"],
                "text": arc_text[:8000],  # truncated summary placeholder
                "source_ref": f"第{start_ch}-{ch['chapter_id']}回",
            })
            buf = []
            start_ch = ch["chapter_id"] + 1
            arc_id += 1

    with open(output_path, "w", encoding="utf-8") as f:
        for a in arcs:
            f.write(json.dumps(a, ensure_ascii=False) + "\n")

    return arcs
