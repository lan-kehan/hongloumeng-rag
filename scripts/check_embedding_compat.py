"""Compare local build-time embeddings vs API / official Qwen pooling."""
import json
import os
import sys
from pathlib import Path

import httpx
import numpy as np
from dotenv import load_dotenv
from sklearn.metrics.pairwise import cosine_similarity

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from src.utils.embedding_client import embed_texts as embed_local_mean


def cosine(a, b):
    a = np.asarray(a, dtype=np.float64).reshape(1, -1)
    b = np.asarray(b, dtype=np.float64).reshape(1, -1)
    return float(cosine_similarity(a, b)[0, 0])


def embed_api(texts, base_url, api_key, model, dimensions=1024):
    url = base_url.rstrip("/") + "/embeddings"
    payload = {"model": model, "input": texts, "encoding_format": "float"}
    if dimensions:
        payload["dimensions"] = dimensions
    resp = httpx.post(
        url,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json=payload,
        timeout=120.0,
        trust_env=False,
    )
    resp.raise_for_status()
    data = resp.json()["data"]
    data.sort(key=lambda x: x["index"])
    return [np.array(item["embedding"], dtype=np.float64) for item in data]


def embed_official_last_token(texts):
    """Qwen official transformers recipe (last-token pool, left padding)."""
    import torch
    from transformers import AutoModel, AutoTokenizer

    model_name = os.getenv("EMBEDDING_MODEL", "Qwen/Qwen3-Embedding-0.6B")
    tokenizer = AutoTokenizer.from_pretrained(model_name, padding_side="left", trust_remote_code=True)
    model = AutoModel.from_pretrained(model_name, trust_remote_code=True)
    if torch.cuda.is_available():
        device = "cuda"
    elif torch.backends.mps.is_available():
        device = "mps"
    else:
        device = "cpu"
    model = model.to(device).eval()

    out = []
    with torch.no_grad():
        for text in texts:
            inputs = tokenizer(
                text,
                padding=True,
                truncation=True,
                max_length=8192,
                return_tensors="pt",
            ).to(device)
            outputs = model(**inputs)
            hidden = outputs.last_hidden_state
            left_padding = (inputs["attention_mask"][:, -1].sum() == inputs["attention_mask"].shape[1])
            if left_padding:
                pooled = hidden[:, -1]
            else:
                seq_lens = inputs["attention_mask"].sum(dim=1) - 1
                pooled = hidden[torch.arange(hidden.shape[0], device=device), seq_lens]
            pooled = torch.nn.functional.normalize(pooled, p=2, dim=1)
            out.append(pooled.float().cpu().numpy()[0])
    return out


def load_sample_texts(n=8):
    samples = [
        "贾宝玉和林黛玉是什么关系？",
        "王熙凤管家",
        "刘姥姥进大观园",
        "黛玉葬花",
        "宝玉 --喜欢--> 黛玉",
        "第27回 滴翠亭杨妃戏彩蝶 埋香冢飞燕泣残红",
    ]
    path = ROOT / "data/processed/paragraphs.jsonl"
    if path.exists():
        with open(path, encoding="utf-8") as f:
            for i, line in enumerate(f):
                if i >= n:
                    break
                unit = json.loads(line)
                text = unit.get("text", "").strip()
                if text:
                    samples.append(text[:200])
    return samples


def summarize(label, sims):
    arr = np.array(sims, dtype=np.float64)
    print(f"\n{label}")
    print(f"  count={len(arr)}  min={arr.min():.4f}  mean={arr.mean():.4f}  max={arr.max():.4f}")
    if arr.mean() >= 0.95:
        verdict = "PASS — 可直接用 API 查询现有 Chroma"
    elif arr.mean() >= 0.90:
        verdict = "WARN — 可用但检索质量可能下降，建议抽测 recall"
    else:
        verdict = "FAIL — 需用同一 backend 重跑 4_build_runtime_vector_index.py"
    print(f"  => {verdict}")
    return arr.mean()


def main():
    texts = load_sample_texts()
    print("=" * 60)
    print("Embedding compatibility check")
    print(f"Model: {os.getenv('EMBEDDING_MODEL', 'Qwen/Qwen3-Embedding-0.6B')}")
    print(f"Samples: {len(texts)}")
    print("=" * 60)

    print("\n[1/3] Local mean-pool (build-time behavior)...")
    local = embed_local_mean(texts)

    print("[2/3] Official Qwen last-token pool (reference)...")
    official = embed_official_last_token(texts)
    sims_official = [cosine(local[i], official[i]) for i in range(len(texts))]
    for i, s in enumerate(sims_official[:6]):
        print(f"  [{i}] cos={s:.4f}  {texts[i][:40]}...")
    summarize("local mean-pool vs official last-token", sims_official)

    api_key = os.getenv("EMBEDDING_API_KEY") or os.getenv("SILICONFLOW_API_KEY")
    base_url = os.getenv("EMBEDDING_BASE_URL", "https://api.siliconflow.cn/v1")
    api_model = os.getenv("EMBEDDING_API_MODEL", "Qwen/Qwen3-Embedding-0.6B")
    dims = int(os.getenv("EMBEDDING_DIMENSIONS", "1024"))

    if not api_key:
        print("\n[3/3] API check skipped — set EMBEDDING_API_KEY or SILICONFLOW_API_KEY")
        return

    print(f"\n[3/3] API: {base_url}  model={api_model}  dims={dims}")
    try:
        api_vecs = embed_api(texts, base_url, api_key, api_model, dimensions=dims)
    except httpx.HTTPStatusError as e:
        print(f"  API error: {e.response.status_code} {e.response.text[:300]}")
        return
    except Exception as e:
        print(f"  API error: {e}")
        return

    if len(api_vecs[0]) != local.shape[1]:
        print(f"  Dimension mismatch: local={local.shape[1]} api={len(api_vecs[0])}")
        return

    sims_api = [cosine(local[i], api_vecs[i]) for i in range(len(texts))]
    for i, s in enumerate(sims_api[:6]):
        print(f"  [{i}] cos={s:.4f}  {texts[i][:40]}...")
    summarize("local mean-pool vs API", sims_api)


if __name__ == "__main__":
    main()
