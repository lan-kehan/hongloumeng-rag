from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from src.retrieval.hybrid_retriever import retrieve
from src.generation.answer_generator import generate_answer
from src.memory.schema import init_db
from src.memory.graph_store import load_graph
from src.memory.vector_store import get_client
from src.extraction.entity_normalizer import build_alias_map
import json
import os
import time
import uuid
from pathlib import Path

router = APIRouter()

# Eager-load state at startup
GRAPH_PATH = Path(os.getenv("GRAPH_PATH", "data/memory"))
PROCESSED_PATH = Path(os.getenv("PROCESSED_PATH", "data/processed"))

with open(PROCESSED_PATH / "entities.json", encoding="utf-8") as f:
    _entities = json.load(f)
_alias_map = build_alias_map(_entities)
_conn = init_db()
_client = get_client()
_episodic_graphs = {
    "paragraph": load_graph(GRAPH_PATH / "episodic" / "paragraph.graphml"),
}
_semantic_graph = load_graph(GRAPH_PATH / "semantic" / "semantic.graphml")
_unit_lookup = {}
_fallback_paragraphs = []

with open(PROCESSED_PATH / "paragraphs.jsonl", encoding="utf-8") as f:
    for line in f:
        unit = json.loads(line)
        unit_id = unit.get("unit_id") or unit.get("paragraph_id")
        if not unit_id:
            continue
        _unit_lookup[unit_id] = {
            "text": unit.get("text", ""),
            "source_ref": unit.get("source_ref", ""),
            "chapter_id": unit.get("chapter_id"),
            "chapter_title": unit.get("chapter_title", ""),
        }
        _fallback_paragraphs.append({
            "text": unit.get("text", ""),
            "unit_id": unit_id,
            "paragraph_id": unit.get("paragraph_id", ""),
            "chapter_id": unit.get("chapter_id"),
            "chapter_title": unit.get("chapter_title", ""),
            "source_ref": unit.get("source_ref", ""),
        })
print("State loaded: para={}e sem={}e entities={} raw_paras={}".format(
    _episodic_graphs["paragraph"].number_of_edges(),
    _semantic_graph.number_of_edges(), len(_entities), len(_fallback_paragraphs)))


def _load_state():
    return {
        "entities": _entities,
        "alias_map": _alias_map,
        "conn": _conn,
        "client": _client,
        "episodic_graphs": _episodic_graphs,
        "semantic_graph": _semantic_graph,
        "unit_lookup": _unit_lookup,
        "fallback_paragraphs": _fallback_paragraphs,
    }


class AskRequest(BaseModel):
    question: str
    top_k: int = 12
    use_episodic: bool = True
    use_semantic: bool = True
    use_raw: bool = True


def _retrieve_for_request(req: AskRequest, state, request_id):
    return retrieve(
        question=req.question, client=state["client"],
        episodic_graphs=state["episodic_graphs"],
        semantic_graph=state["semantic_graph"],
        entities=state["entities"], alias_map=state["alias_map"],
        top_k=req.top_k, conn=state["conn"],
        unit_lookup=state["unit_lookup"],
        use_episodic=req.use_episodic, use_semantic=req.use_semantic,
        use_raw=req.use_raw,
        fallback_paragraphs=state["fallback_paragraphs"],
        profile_id=request_id,
    )


def _contexts_by_type(contexts):
    return (
        [c for c in contexts if c.get("memory_type") == "episodic"],
        [c for c in contexts if c.get("memory_type") == "semantic"],
        [c for c in contexts if c.get("memory_type") == "raw"],
    )


def _build_answer_payload(req: AskRequest, result):
    epi_ctx, sem_ctx, raw_ctx = _contexts_by_type(result["contexts"])
    answer = generate_answer(req.question, epi_ctx, sem_ctx, raw_ctx)
    return {
        "answer": answer.get("answer", ""),
        "used_memory": answer.get("used_memory", ["episodic", "semantic", "raw"]),
        "retrieved_contexts": result["contexts"][:req.top_k],
        "citations": answer.get("citations", []),
        "route": result["route"],
        "seed_entities": result["seed_entities"],
    }


@router.post("/api/ask")
def ask(req: AskRequest):
    """Non-streaming endpoint (kept for compatibility)."""
    request_id = uuid.uuid4().hex[:8]
    state = _load_state()
    result = _retrieve_for_request(req, state, request_id)
    return _build_answer_payload(req, result)


@router.post("/api/ask/stream")
def ask_stream(req: AskRequest):
    """Streaming endpoint: emits progress events then final result as NDJSON."""
    request_id = uuid.uuid4().hex[:8]
    state = _load_state()

    def generate():
        started = time.perf_counter()

        # stage 1: entity linking
        yield json.dumps({"stage": "entity", "label": "识别实体..."}, ensure_ascii=False) + "\n"

        result = _retrieve_for_request(req, state, request_id)

        # stage 2: episodic done → semantic done → raw done (report what was retrieved)
        epi_n = sum(1 for c in result["contexts"] if c.get("memory_type") == "episodic")
        sem_n = sum(1 for c in result["contexts"] if c.get("memory_type") == "semantic")
        raw_n = sum(1 for c in result["contexts"] if c.get("memory_type") == "raw")
        yield json.dumps({
            "stage": "retrieve",
            "label": f"已检索: 情节{epi_n}条 语义{sem_n}条 原文{raw_n}条",
        }, ensure_ascii=False) + "\n"

        # stage 3: generating answer
        yield json.dumps({"stage": "generate", "label": "生成答案..."}, ensure_ascii=False) + "\n"

        payload = _build_answer_payload(req, result)
        total_s = time.perf_counter() - started
        payload.update({"stage": "done", "total_s": round(total_s, 1)})
        yield json.dumps(payload, ensure_ascii=False) + "\n"

    return StreamingResponse(
        generate(),
        media_type="application/x-ndjson; charset=utf-8",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
            "Transfer-Encoding": "chunked",
        },
    )
