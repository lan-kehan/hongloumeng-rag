import os
from pathlib import Path
from fastapi import APIRouter, Query
from src.memory.graph_store import load_graph

router = APIRouter()
GRAPH_PATH = Path(os.getenv("GRAPH_PATH", "data/memory"))


@router.get("/api/graph/subgraph")
def subgraph(entity: str = Query(...), memory: str = Query("semantic"), depth: int = Query(2)):
    if memory == "semantic":
        path = GRAPH_PATH / "semantic" / "semantic.graphml"
    else:
        path = GRAPH_PATH / "episodic" / f"{memory}.graphml"

    G = load_graph(path)

    if entity not in G:
        return {"nodes": [], "edges": []}

    nodes = set([entity])
    frontier = set([entity])
    for _ in range(depth):
        new_frontier = set()
        for n in frontier:
            for u, v in G.edges():
                if u == n and v not in nodes:
                    new_frontier.add(v)
                elif v == n and u not in nodes:
                    new_frontier.add(u)
        frontier = new_frontier - nodes
        nodes |= frontier

    result_nodes = []
    result_edges = []
    for n in nodes:
        if n in G:
            result_nodes.append({
                "id": n,
                "label": G.nodes[n].get("name", n),
                "type": G.nodes[n].get("type", ""),
            })

    for u, v, data in G.edges(data=True):
        if u in nodes and v in nodes:
            result_edges.append({
                "source": u,
                "target": v,
                "predicate": data.get("predicate", ""),
                "category": data.get("category", ""),
                "triple_id": data.get("triple_id", ""),
            })

    return {"nodes": result_nodes, "edges": result_edges}
