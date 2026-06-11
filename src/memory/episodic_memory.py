import json
import os
from pathlib import Path
from tqdm import tqdm
from src.extraction.event_captioner import generate_event_caption
from src.extraction.episodic_triple_extractor import extract_episodic_triples
from src.extraction.entity_normalizer import normalize_entity, build_alias_map
from src.memory.schema import insert_episode_unit, insert_episodic_triple
from src.memory.graph_store import build_episodic_graph, save_graph


def _format_alias_table(entities):
    lines = []
    for e in entities[:50]:
        aliases = ", ".join(e.get("aliases", [])[:5])
        lines.append(f"{e['canonical_name']}: {aliases}")
    return "\n".join(lines)


def build_episodic_memory(conn, units_by_scale, entities, models=None):
    """Build episodic memory graphs for each scale.

    units_by_scale: dict like {"paragraph": [...], "chapter": [...]}
    entities: list of entity dicts with canonical_name and aliases
    """
    alias_map = build_alias_map(entities)
    alias_table = _format_alias_table(entities)
    graph_path = Path(os.getenv("GRAPH_PATH", "data/memory"))
    graphs = {}

    for scale, units in units_by_scale.items():
        print(f"\n=== Building episodic memory for scale: {scale} ===")
        all_triples = []
        triple_counter = 0

        for unit in tqdm(units, desc=f"Processing {scale}"):
            # Generate event caption
            caption = generate_event_caption(unit["text"])
            unit["event_caption"] = caption
            insert_episode_unit(conn, unit)

            # Extract triples
            raw_triples = extract_episodic_triples(
                unit_text=unit["text"],
                event_caption=caption,
                alias_table=alias_table,
            )

            for tri in raw_triples:
                if not tri.get("subject") or not tri.get("predicate") or not tri.get("object"):
                    continue
                tri["subject"] = normalize_entity(tri["subject"], alias_map)
                tri["object"] = normalize_entity(tri["object"], alias_map)
                tri["unit_id"] = unit["unit_id"]
                tri["scale"] = scale
                tri["chapter_start"] = unit.get("chapter_start", 0)
                tri["chapter_end"] = unit.get("chapter_end", 0)
                tri["source_ref"] = unit.get("source_ref", "")
                triple_counter += 1
                tri["triple_id"] = f"epi_{scale}_{triple_counter:06d}"
                insert_episodic_triple(conn, tri)
                all_triples.append(tri)

        # Build graph
        G = build_episodic_graph(units, all_triples, scale)
        graphs[scale] = G
        save_graph(G, graph_path / "episodic" / f"{scale}.graphml")
        print(f"  {scale}: {len(all_triples)} triples, {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")

    return graphs
