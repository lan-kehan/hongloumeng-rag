"""Arc-level retrieval: keyword search on paragraph text.

Provides direct text-level evidence as a complement to episodic and semantic
retrieval. Uses entity-name-based keyword overlap — zero API calls, < 50ms.
Normalizes queries to traditional Chinese internally since the text corpus
is in traditional Chinese.
"""
import re
from src.utils.chinese_norm import normalize_query


def retrieve_raw(client, question, top_k=8, fallback_paragraphs=None):
    """Entity-name-based keyword search on paragraph text.

    Returns list of dicts with memory_type='raw'.
    The `client` parameter is kept for interface compatibility but unused.
    """
    if not fallback_paragraphs:
        return []

    # Normalize to traditional Chinese and extract candidate entity names
    q = normalize_query(question)
    keywords = _extract_names(q)
    if not keywords:
        return []

    scored = []
    for p in fallback_paragraphs:
        text = p.get("text", "")
        if not text:
            continue
        hits = sum(1 for kw in keywords if kw in text)
        if hits == 0:
            continue
        # Score: hit ratio weighted by keyword length (longer = more specific)
        score = hits / len(keywords)
        scored.append({
            "id": p.get("unit_id") or p.get("paragraph_id", ""),
            "memory_type": "raw",
            "retrieval_method": "lexical",
            "text": text,
            "chapter_id": p.get("chapter_id"),
            "chapter_title": p.get("chapter_title", ""),
            "source_ref": p.get("source_ref", ""),
            "score": score * 0.7,
        })

    scored.sort(key=lambda x: -x["score"])
    return scored[:top_k]


def _extract_names(text):
    """Extract 2-3 char Chinese n-grams as candidate entity names.
    Filters out common function words and question particles."""
    stop = re.compile(
        r"[的了么呢吗吧啊是有什么怎这不那请直接回答时道能会来着过去到说"
        r"就也很都才又在比和与而"
        r"\u3000-\u303f\uff00-\uffef]"
    )
    names = set()
    for n in (3, 2):
        for i in range(len(text) - n + 1):
            seg = text[i:i + n]
            if re.fullmatch(r"[\u4e00-\u9fff]{%d}" % n, seg):
                if not stop.search(seg):
                    names.add(seg)
    # Keep only the longer form when both 2-char and 3-char exist
    # e.g. keep "刘姥姥" over "刘姥" or "姥姥"
    filtered = set()
    for name in sorted(names, key=lambda x: -len(x)):
        if not any(name in other and name != other for other in names):
            filtered.add(name)
    return list(filtered)
