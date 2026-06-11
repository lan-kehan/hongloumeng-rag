import os
from pathlib import Path

from tqdm import tqdm
from src.extraction.semantic_triple_extractor import extract_semantic_triples
from src.extraction.consolidation import find_similar_semantic_triples, consolidate_with_llm
from src.extraction.entity_normalizer import normalize_entity, build_alias_map
from src.memory.schema import insert_semantic_triple
from src.memory.graph_store import build_semantic_graph, save_graph


def _format_alias_table(entities):
    lines = []
    for e in entities[:50]:
        aliases = ", ".join(e.get("aliases", [])[:5])
        lines.append(f"{e['canonical_name']}: {aliases}")
    return "\n".join(lines)


def build_semantic_memory(conn, chapter_units, entities, models=None):
    """Build semantic memory from chapter-level units."""
    alias_map = build_alias_map(entities)
    alias_table = _format_alias_table(entities)
    graph_path = Path(os.getenv("GRAPH_PATH", "data/memory"))
    all_triples = []
    triple_counter = 0

    print("\n=== Building semantic memory ===")
    for chapter in tqdm(chapter_units, desc="Processing chapters"):
        raw_triples = extract_semantic_triples(
            chapter_id=chapter["chapter_start"],
            chapter_title=chapter.get("source_ref", f"第{chapter['chapter_start']}回"),
            chapter_text=chapter["text"][:4000],
            alias_table=alias_table,
        )

        for tri in raw_triples:
            if not tri.get("subject") or not tri.get("predicate") or not tri.get("object"):
                continue
            tri["subject"] = normalize_entity(tri["subject"], alias_map)
            tri["object"] = normalize_entity(tri["object"], alias_map)
            triple_counter += 1
            tri["triple_id"] = f"sem_{triple_counter:06d}"

            candidates = find_similar_semantic_triples(tri, all_triples, top_k=8)
            decision = consolidate_with_llm(tri, candidates)

            if decision["action"] == "merge" and decision.get("target_id"):
                target = next((t for t in all_triples if t["triple_id"] == decision["target_id"]), None)
                if target:
                    target.setdefault("evidence", [])
                    if isinstance(target["evidence"], str):
                        target["evidence"] = [target["evidence"]]
                    target["evidence"].append(tri.get("evidence", ""))
                    target["confidence"] = max(target.get("confidence", 0), tri.get("confidence", 0))
                    insert_semantic_triple(conn, target)
                    continue

            elif decision["action"] == "mark_temporal_change" and decision.get("target_id"):
                target = next((t for t in all_triples if t["triple_id"] == decision["target_id"]), None)
                if target:
                    vfc = tri.get("valid_from_chapter") or 0
                    target["valid_to_chapter"] = vfc - 1
                    target["status"] = "superseded"
                    insert_semantic_triple(conn, target)

            elif decision["action"] == "mark_conflict":
                tri["status"] = "conflicting"

            tri.setdefault("status", "active")
            tri.setdefault("evidence_units", [])
            tri.setdefault("evidence", tri.get("evidence", ""))
            tri.setdefault("source_refs", [f"第{chapter['chapter_start']}回"])
            insert_semantic_triple(conn, tri)
            all_triples.append(tri)

    G = build_semantic_graph(all_triples)
    save_graph(G, graph_path / "semantic" / "semantic.graphml")
    print(f"  semantic: {len(all_triples)} triples, {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")

    return G, all_triples
