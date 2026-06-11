"""Embedding API client.

Uses an OpenAI-compatible embeddings endpoint. Configure with:
- EMBEDDING_BASE_URL, falling back to LLM_BASE_URL
- EMBEDDING_API_KEY, falling back to LLM_API_KEY
- EMBEDDING_MODEL
"""
import os

import httpx
import numpy as np
from openai import OpenAI


_client = None


def get_client():
    global _client
    if _client is None:
        _client = OpenAI(
            api_key=os.getenv("EMBEDDING_API_KEY") or os.getenv("LLM_API_KEY", "sk-xxx"),
            base_url=os.getenv("EMBEDDING_BASE_URL") or os.getenv("LLM_BASE_URL", "https://api.deepseek.com"),
            http_client=httpx.Client(trust_env=True, timeout=60),
        )
    return _client


def embed_texts(texts, batch_size=64):
    if not texts:
        return np.empty((0, 0), dtype=np.float32)

    model = os.getenv("EMBEDDING_MODEL", "Qwen/Qwen3-Embedding-0.6B")
    client = get_client()
    all_embeddings = []

    for i in range(0, len(texts), batch_size):
        batch = [str(text or "") for text in texts[i:i + batch_size]]
        resp = client.embeddings.create(model=model, input=batch)
        all_embeddings.extend(item.embedding for item in resp.data)

    return np.asarray(all_embeddings, dtype=np.float32)


def embed_query(query):
    return embed_texts([query])[0]


def get_embedding_dim():
    return int(embed_texts(["dimension probe"]).shape[1])
