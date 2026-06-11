import json
import re
import os
import time
import httpx
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential


_client = None


def get_client():
    global _client
    if _client is None:
        _client = OpenAI(
            api_key=os.getenv("LLM_API_KEY", "sk-xxx"),
            base_url=os.getenv("LLM_BASE_URL", "https://api.deepseek.com"),
            http_client=httpx.Client(trust_env=True),
        )
    return _client


@retry(stop=stop_after_attempt(5), wait=wait_exponential(multiplier=1, min=2, max=60))
def chat(messages, model=None, temperature=0.3, max_tokens=4096, response_format=None):
    client = get_client()
    selected_model = model or os.getenv("LLM_MODEL", "deepseek/deepseek-v4-pro")
    kwargs = dict(
        model=selected_model,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    if response_format:
        kwargs["response_format"] = response_format
    started = time.perf_counter()
    print(
        "llm_start model={} messages={} max_tokens={}".format(
            selected_model, len(messages), max_tokens,
        ),
        flush=True,
    )
    resp = client.chat.completions.create(**kwargs)
    print(
        "llm_done model={} elapsed_s={:.3f}".format(
            selected_model, time.perf_counter() - started,
        ),
        flush=True,
    )
    return resp.choices[0].message.content


def extract_json(text):
    """Robust JSON extraction from LLM output."""
    text = text.strip()
    # Try direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Try to find JSON in markdown code blocks
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass
    # Try to find JSON array or object
    for pattern in [r"\[[\s\S]*\]", r"\{[\s\S]*\}"]:
        m = re.search(pattern, text)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
    return None
