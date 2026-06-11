import os
import json
import hashlib
from pathlib import Path


CACHE_DIR = Path("data/memory/.llm_cache")


def _cache_key(prompt, model):
    raw = f"{model}::{prompt}"
    return hashlib.sha256(raw.encode()).hexdigest()


def get(prompt, model="default"):
    if not os.getenv("CACHE_LLM_OUTPUT", "").lower() == "true":
        return None
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = _cache_key(prompt, model)
    f = CACHE_DIR / f"{key}.json"
    if f.exists():
        return json.loads(f.read_text())
    return None


def set(prompt, model, value):
    if not os.getenv("CACHE_LLM_OUTPUT", "").lower() == "true":
        return
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = _cache_key(prompt, model)
    f = CACHE_DIR / f"{key}.json"
    f.write_text(json.dumps(value, ensure_ascii=False))
