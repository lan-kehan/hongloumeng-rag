import time

from src.retrieval.episodic_retriever import _is_paragraph_unit, retrieve_episodic
from src.retrieval.entity_linker import link_query_entities
from src.retrieval.semantic_retriever import retrieve_semantic
from src.retrieval.raw_retriever import retrieve_raw
from src.memory.schema import insert_retrieval_log


def retrieve(question, client, episodic_graphs, semantic_graph,
             entities, alias_map, top_k=12, conn=None, unit_lookup=None,
             use_episodic=None, use_semantic=None, use_raw=None,
             fallback_paragraphs=None, profile_id=None):
    """Full hybrid retrieval pipeline."""
    times = {}

    route = {
        "use_episodic": True if use_episodic is None else use_episodic,
        "use_semantic": True if use_semantic is None else use_semantic,
        "use_raw": True if use_raw is None else use_raw,
        "query_type": "hybrid",
        "rewritten_queries": [question],
        "seed_entities": [],
    }
    times["route_llm"] = 0.0

    t = time.perf_counter()
    seed_entities = link_query_entities(question, entities, alias_map)
    times["entity_link"] = time.perf_counter() - t

    # Add entities from router
    for e in route.get("seed_entities", []):
        if e not in seed_entities:
            seed_entities.append(e)

    contexts = []

    if route.get("use_episodic", True):
        t = time.perf_counter()
        epi_results = retrieve_episodic(
            client, episodic_graphs, question, seed_entities,
        )
        times["episodic"] = time.perf_counter() - t
        for r in epi_results:
            r["memory_type"] = "episodic"
        contexts.extend(epi_results)

    if route.get("use_semantic", True):
        t = time.perf_counter()
        sem_results = retrieve_semantic(
            semantic_graph, question, seed_entities, client,
        )
        times["semantic"] = time.perf_counter() - t
        for r in sem_results:
            r["memory_type"] = "semantic"
        contexts.extend(sem_results)

    if route.get("use_raw", True):
        t = time.perf_counter()
        raw_results = retrieve_raw(
            client, question, top_k=top_k,
            fallback_paragraphs=fallback_paragraphs,
        )
        times["raw"] = time.perf_counter() - t
        contexts.extend(raw_results)

    t = time.perf_counter()
    contexts = _dedupe_contexts(_enrich_contexts(contexts, unit_lookup or {}))
    times["enrich_dedupe"] = time.perf_counter() - t

    # Sort by score instead of LLM rerank
    contexts.sort(key=lambda x: x.get("score", 0), reverse=True)
    contexts = contexts[:top_k]
    times["rerank_llm"] = 0.0

    if conn:
        t = time.perf_counter()
        insert_retrieval_log(conn, question, route, seed_entities, contexts)
        times["retrieval_log"] = time.perf_counter() - t

    if profile_id:
        total = sum(times.values())
        ordered = sorted(times.items(), key=lambda item: -item[1])
        breakdown = " ".join(f"{name}={secs:.3f}s" for name, secs in ordered)
        print(
            "retrieve_profile id={} total={:.3f}s {}".format(
                profile_id, total, breakdown,
            ),
            flush=True,
        )

    return {
        "route": route,
        "seed_entities": seed_entities,
        "contexts": contexts,
    }


def _enrich_contexts(contexts, unit_lookup):
    enriched = []
    for ctx in contexts:
        if ctx.get("memory_type") == "raw":
            # Raw contexts already have text populated
            enriched.append(ctx)
            continue
        if ctx.get("memory_type") != "episodic":
            enriched.append(ctx)
            continue

        item = dict(ctx)
        unit_id = item.get("unit_id") or item.get("id")
        if not _is_paragraph_unit(unit_id):
            continue
        unit = unit_lookup.get(unit_id, {})
        if unit:
            item.setdefault("source_ref", unit.get("source_ref", ""))
            item.setdefault("chapter_id", unit.get("chapter_id"))
            item.setdefault("chapter_title", unit.get("chapter_title", ""))
            item["text"] = unit.get("text", "")
        enriched.append(item)
    return enriched


def _dedupe_contexts(contexts):
    by_key = {}
    order = []
    for ctx in contexts:
        if ctx.get("memory_type") == "episodic":
            key = ("episodic", ctx.get("unit_id") or ctx.get("id"))
        elif ctx.get("memory_type") == "raw":
            key = ("raw", ctx.get("id"))
        else:
            key = ("semantic", ctx.get("triple_id") or (
                ctx.get("subject"), ctx.get("predicate"), ctx.get("object")
            ))
        if key[1] is None:
            order.append(key)
            by_key[key] = ctx
            continue

        existing = by_key.get(key)
        if existing is None:
            order.append(key)
            by_key[key] = ctx
            continue

        if ctx.get("score", 0) > existing.get("score", 0):
            merged = dict(existing)
            merged.update({k: v for k, v in ctx.items() if v not in (None, "")})
            by_key[key] = merged

    return [by_key[key] for key in order if key in by_key]
