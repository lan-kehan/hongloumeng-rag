import networkx as nx
from src.memory.vector_store import vector_search

# Cache edge index and PPR candidates per graph (immutable between requests)
_edge_index_cache = {}
_ppr_edge_cache = {}


def _get_edge_index(G):
    if G not in _edge_index_cache:
        index = {}
        for u, v, data in G.edges(data=True):
            triple_id = data.get("triple_id")
            if triple_id:
                index[triple_id] = {"u": u, "v": v, "data": data}
        _edge_index_cache[G] = index
    return _edge_index_cache[G]


def _get_ppr_edges(G):
    """Pre-compute (u, v, data, triple_id) list for PPR scoring."""
    if G not in _ppr_edge_cache:
        edges = []
        for u, v, data in G.edges(data=True):
            triple_id = data.get("triple_id") or f"{u}|{data.get('predicate', '')}|{v}"
            edges.append((u, v, data, triple_id))
        _ppr_edge_cache[G] = edges
    return _ppr_edge_cache[G]


def retrieve_semantic(semantic_graph, question, seed_entities, client=None, top_k=12):
    """Retrieve semantic triples with vector recall plus graph PPR scoring."""
    G = semantic_graph
    if G.number_of_nodes() == 0:
        return []

    seed_nodes = [e for e in seed_entities if e in G]
    edge_index = _get_edge_index(G)

    if seed_nodes:
        personalization = {n: 1.0 / len(seed_nodes) for n in seed_nodes}
        try:
            ppr = nx.pagerank(G, personalization=personalization,
                              alpha=0.85, max_iter=50)
        except Exception:
            ppr = {}
    else:
        ppr = {}

    candidates = {}

    # Vector recall
    if client is not None:
        for result in vector_search(client, "semantic_triples", question,
                                    top_k=max(top_k * 10, 50)):
            meta = result.get("metadata", {})
            triple_id = meta.get("triple_id") or result.get("id")
            edge = edge_index.get(triple_id)
            if edge is None:
                continue
            data = edge["data"]
            rel_score = 1.0 - min(result.get("score", 1.0), 1.0)
            candidates[triple_id] = _candidate_from_edge(
                triple_id=triple_id,
                u=edge["u"], v=edge["v"], data=data,
                ppr=ppr, rel_score=rel_score, retrieval_method="vector",
            )

    # PPR scoring (skip if no seeds matched)
    if ppr:
        ppr_scored = []
        for u, v, data, triple_id in _get_ppr_edges(G):
            edge_ppr = ppr.get(u, 0.0) + ppr.get(v, 0.0)
            if edge_ppr > 0:
                ppr_scored.append((edge_ppr, u, v, data, triple_id))

        for _, u, v, data, triple_id in sorted(
            ppr_scored, key=lambda x: -x[0]
        )[:max(top_k * 4, 20)]:
            ppr_candidate = _candidate_from_edge(
                triple_id=triple_id, u=u, v=v, data=data,
                ppr=ppr, rel_score=0.0, retrieval_method="ppr",
            )
            existing = candidates.get(triple_id)
            if existing is None or ppr_candidate["score"] > existing["score"]:
                candidates[triple_id] = ppr_candidate

    ranked = sorted(candidates.values(), key=lambda x: -x["score"])
    return ranked[:top_k]


def _candidate_from_edge(triple_id, u, v, data, ppr, rel_score, retrieval_method):
    edge_ppr = ppr.get(u, 0.0) + ppr.get(v, 0.0)
    return {
        "score": 0.65 * edge_ppr + 0.35 * rel_score,
        "memory_type": "semantic",
        "retrieval_method": retrieval_method,
        "triple_id": triple_id,
        "subject": data.get("subject") or u,
        "predicate": data.get("predicate", ""),
        "object": data.get("object") or v,
        "category": data.get("category", ""),
        "evidence": data.get("evidence", ""),
        "source_refs": data.get("source_refs", ""),
    }
