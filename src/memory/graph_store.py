import json
import networkx as nx
from pathlib import Path


def _serialize_edge_data(data):
    """Convert list/dict values to JSON strings for GraphML compatibility."""
    serialized = {}
    for k, v in data.items():
        if isinstance(v, (list, dict)):
            serialized[k] = json.dumps(v, ensure_ascii=False)
        else:
            serialized[k] = v
    return serialized


def save_graph(G, filepath):
    Path(filepath).parent.mkdir(parents=True, exist_ok=True)
    H = nx.MultiDiGraph()
    H.add_nodes_from(G.nodes(data=True))
    for u, v, key, data in G.edges(data=True, keys=True):
        H.add_edge(u, v, key=key, **_serialize_edge_data(data))
    nx.write_graphml(H, filepath)


def load_graph(filepath):
    if not Path(filepath).exists():
        return nx.MultiDiGraph()
    return nx.read_graphml(filepath)


def build_episodic_graph(units, triples, scale):
    """Build a MultiDiGraph for a given scale from units and triples."""
    G = nx.MultiDiGraph()

    for tri in triples:
        if tri.get("scale") != scale:
            continue
        G.add_node(tri["subject"], name=tri["subject"], type=tri.get("subject_type", ""))
        G.add_node(tri["object"], name=tri["object"], type=tri.get("object_type", ""))
        G.add_edge(
            tri["subject"], tri["object"],
            predicate=tri["predicate"],
            triple_id=tri.get("triple_id", ""),
            unit_id=tri.get("unit_id", ""),
            scale=scale,
            evidence=tri.get("evidence", ""),
            source_ref=tri.get("source_ref", ""),
            confidence=tri.get("confidence", 0.0),
            chapter_start=tri.get("chapter_start", 0),
            chapter_end=tri.get("chapter_end", 0),
        )

    return G


def build_semantic_graph(triples):
    """Build a MultiDiGraph from semantic triples."""
    G = nx.MultiDiGraph()

    for tri in triples:
        if tri.get("status") == "superseded":
            continue
        G.add_node(tri["subject"], name=tri["subject"], type="semantic_node")
        G.add_node(tri["object"], name=tri["object"], type="semantic_node")
        G.add_edge(
            tri["subject"], tri["object"],
            predicate=tri["predicate"],
            triple_id=tri.get("triple_id", ""),
            category=tri.get("category", ""),
            evidence=tri.get("evidence", ""),
            source_refs=tri.get("source_refs", ""),
            confidence=tri.get("confidence", 0.0),
            status=tri.get("status", "active"),
        )

    return G
