from src.utils.llm_client import chat, extract_json
from src.utils.cache import get as cache_get, set as cache_set
from src.extraction.prompts import EPISODIC_TRIPLE_PROMPT


def extract_episodic_triples(unit_text, event_caption, alias_table, model=None):
    prompt = EPISODIC_TRIPLE_PROMPT.format(
        unit_text=unit_text[:3000],
        event_caption=event_caption,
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
