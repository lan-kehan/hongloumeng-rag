from src.utils.llm_client import chat, extract_json
from src.utils.cache import get as cache_get, set as cache_set
from src.extraction.prompts import SEMANTIC_TRIPLE_PROMPT


def extract_semantic_triples(chapter_id, chapter_title, chapter_text, alias_table, model=None):
    prompt = SEMANTIC_TRIPLE_PROMPT.format(
        chapter_id=chapter_id,
        chapter_title=chapter_title,
        chapter_text=chapter_text[:4000],
        alias_table=alias_table,
    )
    cached = cache_get(prompt, model)
    if cached:
        return cached

    resp = chat([{"role": "user", "content": prompt}], model=model, max_tokens=4096)
    result = extract_json(resp)
    if result is None:
        result = []
    cache_set(prompt, model, result)
    return result
