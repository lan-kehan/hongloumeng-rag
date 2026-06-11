from src.utils.llm_client import chat, extract_json
from src.utils.cache import get as cache_get, set as cache_set
from src.extraction.prompts import CONSOLIDATION_PROMPT
from src.utils.embedding_client import embed_texts
from sklearn.metrics.pairwise import cosine_similarity


def find_similar_semantic_triples(new_triple, existing_triples, top_k=8):
    """Find similar existing triples via embedding similarity."""
    if not existing_triples:
        return []

    new_text = f"{new_triple.get('subject','')} {new_triple.get('predicate','')} {new_triple.get('object','')}"
    existing_texts = [
        f"{t.get('subject','')} {t.get('predicate','')} {t.get('object','')}"
        for t in existing_triples
    ]

    new_emb = embed_texts([new_text])
    exist_emb = embed_texts(existing_texts)
    sims = cosine_similarity(new_emb, exist_emb)[0]

    candidates = []
    for i, sim in enumerate(sims):
        if sim > 0.7:
            candidates.append((i, sim, existing_triples[i]))

    candidates.sort(key=lambda x: -x[1])
    return [c[2] for c in candidates[:top_k]]


def consolidate_with_llm(new_triple, candidate_triples, model=None):
    if not candidate_triples:
        return {"action": "add", "target_id": None,
                "normalized_subject": new_triple["subject"],
                "normalized_predicate": new_triple["predicate"],
                "normalized_object": new_triple["object"],
                "reason": "No similar triples found"}

    prompt = CONSOLIDATION_PROMPT.format(
        new_triple=str(new_triple),
        candidate_triples=str(candidate_triples[:5]),
    )
    resp = chat([{"role": "user", "content": prompt}], model=model)
    result = extract_json(resp)
    if result is None:
        result = {"action": "add", "target_id": None,
                  "normalized_subject": new_triple["subject"],
                  "normalized_predicate": new_triple["predicate"],
                  "normalized_object": new_triple["object"],
                  "reason": "LLM parse failed, defaulting to add"}
    return result
