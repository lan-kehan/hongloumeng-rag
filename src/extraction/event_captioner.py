from src.utils.llm_client import chat
from src.utils.cache import get as cache_get, set as cache_set
from src.extraction.prompts import EVENT_CAPTION_PROMPT


def generate_event_caption(unit_text, model=None):
    prompt = EVENT_CAPTION_PROMPT.format(unit_text=unit_text[:3000])
    cached = cache_get(prompt, model)
    if cached:
        return cached
    caption = chat([{"role": "user", "content": prompt}], model=model)
    caption = caption.strip()
    cache_set(prompt, model, caption)
    return caption
