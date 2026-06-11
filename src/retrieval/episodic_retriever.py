import networkx as nx
from src.memory.vector_store import vector_search

EPISODIC_SCALES = ("paragraph",)

# Pre-built edge→unit mapping to avoid O(E) scan per request.
# Keyed by graph, populated lazily on first use.
_edge_unit_cache = {}


def _get_edge_units(G):
    """Return {unit_id: (u_node, v_node)} for paragraph-unit edges."""
    if G not in _edge_unit_cache:
        mapping = {}
        for u, v, data in G.edges(data=True):
            uid = data.get("unit_id", "")
            if uid and "_p" in str(uid):
                mapping[uid] = (u, v)
        _edge_unit_cache[G] = mapping
    return _edge_unit_cache[G]


def _is_paragraph_unit(unit_id):
    return bool(unit_id) and "_p" in str(unit_id)


def retrieve_episodic(client, episodic_graphs, question, seed_entities,
                      top_k_per_scale=25, final_k=10):
    """Retrieve paragraph-level episodic memory using vector search only (no PPR)."""
    all_candidates = {}

    for scale in EPISODIC_SCALES:
        G = episodic_graphs.get(scale)
        if G is None:
            continue

        vec_results = vector_search(
            client, "episode_units", question,
            top_k=top_k_per_scale,
            filter_dict={"scale": scale},
        )

        for vr in vec_results:
            meta = vr.get("metadata", {})
            uid = meta.get("unit_id", vr["id"])
            if not _is_paragraph_unit(uid):
                continue
            vec_score = 1.0 - min(vr.get("score", 1), 1.0)
            all_candidates[uid] = all_candidates.get(uid, 0) + vec_score

    sorted_candidates = sorted(all_candidates.items(), key=lambda x: -x[1])
    return [{"unit_id": uid, "score": score}
            for uid, score in sorted_candidates[:final_k]]
