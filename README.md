# HongLouMeng RAG 📖

课程项目：《红楼梦》RAG 问答。原文离线构建三类 memory，运行时混合检索证据，再调用 LLM 生成带引用的答案。

![HongLouMeng RAG 运行时架构示意图](docs/assets/readme-rag-overview.png)

仓库已包含 `data/processed` 和 `data/memory`，配置 API key 即可运行。

由于llm api调用速度的关系，现在延迟问题可能有点严重，可以看运行时日志调试各个阶段的延迟。

![界面](docs/assets/ex.png)

## 快速启动

```bash
cp .env.example .env   # 填写 LLM_API_KEY；embedding 需与构建索引时一致
uv sync
uv run uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload
```

### Docker

```bash
docker build -t hongloumeng-rag-release .
docker run --rm -p 8000:8000 --env-file .env hongloumeng-rag-release
```

挂载本地 data：`-v "$PWD/data:/app/data"`


浏览器访问 **http://localhost:8000**

使用仓库自带 memory 时，`EMBEDDING_MODEL` 需与构建时一致（默认memory用的是Qwen-Emebeddings-8B）。

## 运行时数据流

```text
用户问题
  │
  ├─ 实体链接 (entity_linker)
  │    LLM 抽取问题中的实体 mention
  │    → alias_map 归一化为标准名 (seed_entities)
  │    → 失败时回退到 alias 匹配 + n-gram
  │
  ├─ 情节检索 (episodic)     query = 原问题
  │    Chroma episode_units 向量检索 (paragraph event_caption)
  │    → 用 paragraphs.jsonl 回填段落原文
  │
  ├─ 语义检索 (semantic)     query = 原问题 + seed_entities
  │    Chroma semantic_triples 向量检索
  │    → 若 seed 命中 semantic.graphml，做 PPR 补充关系边
  │
  ├─ 原文检索 (raw)          query = 原问题
  │    段落关键词匹配（无 embedding / LLM）
  │
  ├─ 合并去重 → 按 score 排序 → 截断 top_k
  ├─ 写入 retrieval_logs (SQLite)
  └─ LLM 生成答案 + citations
```

| 路径 | Query | 索引 / 数据源 | 输出 |
| --- | --- | --- | --- |
| episodic | 用户问题 embedding | Chroma `episode_units`（段落 event_caption） | `unit_id` + 段落原文 |
| semantic | 用户问题 embedding；PPR 用 seed_entities | Chroma `semantic_triples` + `semantic.graphml` | 语义三元组 |
| raw | 问题中的实体名关键词 | `paragraphs.jsonl` | 命中段落原文 |


## Memory 构建流程

日常运行无需重建。更换原文、抽取 prompt 或 embedding 模型时再跑：

```bash
# 可选：清理 data/raw data/processed data/memory/*
uv run python scripts/1_ingest.py              # 切分原文 → processed/
uv run python scripts/2_build_episodic_memory.py
uv run python scripts/3_build_semantic_memory.py
uv run python scripts/4_build_runtime_vector_index.py   # Chroma 索引
```

构建大量调用 LLM，建议 `CACHE_LLM_OUTPUT=true`。
