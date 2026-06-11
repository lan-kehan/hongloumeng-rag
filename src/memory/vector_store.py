import json
import os
import chromadb
from tqdm import tqdm
from src.utils.embedding_client import embed_texts


COLLECTIONS = ["raw_chunks", "episode_units", "episodic_triples", "semantic_triples"]


def get_client(path="data/memory/chroma"):
    path = os.getenv("CHROMA_PATH", path)
    return chromadb.PersistentClient(path=path)


def init_collections(client):
    for name in COLLECTIONS:
        try:
            client.create_collection(name, metadata={"hnsw:space": "cosine"})
        except Exception:
            pass  # Already exists


def _chunk_text(text, chunk_size=500):
    return [text[i:i+chunk_size] for i in range(0, len(text), chunk_size)]


def index_chapters(client, chapters, batch_size=16):
    """Index raw chapter text chunks."""
    col = client.get_or_create_collection("raw_chunks")
    ids, docs, metas = [], [], []
    for ch in chapters:
        chunks = _chunk_text(ch["text"])
        for j, chunk in enumerate(chunks):
            cid = f"ch{ch['chapter_id']:03d}_c{j:03d}"
            ids.append(cid)
            docs.append(chunk)
            metas.append({
                "chapter_id": ch["chapter_id"],
                "chapter_title": ch.get("chapter_title", ""),
                "source_ref": f"第{ch['chapter_id']}回",
                "memory_type": "raw",
            })

    for i in tqdm(range(0, len(ids), batch_size), desc="Indexing raw_chunks"):
        batch_ids = ids[i:i+batch_size]
        batch_docs = docs[i:i+batch_size]
        batch_metas = metas[i:i+batch_size]
        batch_embs = embed_texts(batch_docs).tolist()
        col.add(ids=batch_ids, embeddings=batch_embs, documents=batch_docs, metadatas=batch_metas)

    print(f"  raw_chunks: {len(ids)} indexed")


def index_episode_units(client, units, batch_size=16):
    """Index episode unit captions."""
    col = client.get_or_create_collection("episode_units")
    ids, docs, metas = [], [], []
    for u in units:
        ids.append(u["unit_id"])
        docs.append(u.get("event_caption", u["text"][:500]))
        metas.append({
            "unit_id": u["unit_id"],
            "scale": u.get("scale", "paragraph"),
            "chapter_start": u.get("chapter_start", 0),
            "chapter_end": u.get("chapter_end", 0),
            "source_ref": u.get("source_ref", ""),
            "memory_type": "episodic",
        })

    for i in tqdm(range(0, len(ids), batch_size), desc="Indexing episode_units"):
        b_ids = ids[i:i+batch_size]
        b_docs = docs[i:i+batch_size]
        b_metas = metas[i:i+batch_size]
        b_embs = embed_texts(b_docs).tolist()
        col.add(ids=b_ids, embeddings=b_embs, documents=b_docs, metadatas=b_metas)

    print(f"  episode_units: {len(ids)} indexed")


def index_paragraph_units(client, paragraphs, batch_size=16):
    """Index paragraph units into the shared episode_units collection."""
    col = client.get_or_create_collection("episode_units")
    ids, docs, metas = [], [], []
    for p in paragraphs:
        unit_id = p.get("unit_id") or p.get("paragraph_id")
        if not unit_id:
            continue
        text = p.get("event_caption") or p.get("text", "")
        ids.append(unit_id)
        docs.append(text[:1200])
        metas.append({
            "unit_id": unit_id,
            "scale": "paragraph",
            "chapter_start": p.get("chapter_id", 0),
            "chapter_end": p.get("chapter_id", 0),
            "source_ref": p.get("source_ref", ""),
            "memory_type": "episodic",
        })

    for i in tqdm(range(0, len(ids), batch_size), desc="Indexing paragraph_units"):
        b_ids = ids[i:i+batch_size]
        b_docs = docs[i:i+batch_size]
        b_metas = metas[i:i+batch_size]
        b_embs = embed_texts(b_docs).tolist()
        col.add(ids=b_ids, embeddings=b_embs, documents=b_docs, metadatas=b_metas)

    print(f"  paragraph_units: {len(ids)} indexed")


def index_episodic_triples(client, triples, batch_size=16):
    """Index episodic triple evidence."""
    col = client.get_or_create_collection("episodic_triples")
    ids, docs, metas = [], [], []
    for i, t in enumerate(triples):
        tid = t.get("triple_id", f"et_{i}")
        text = f"{t['subject']} {t['predicate']} {t['object']}"
        ids.append(tid)
        docs.append(text)
        metas.append({
            "triple_id": tid,
            "subject": t["subject"],
            "predicate": t["predicate"],
            "object": t["object"],
            "scale": t.get("scale", ""),
            "source_ref": t.get("source_ref", ""),
            "memory_type": "episodic",
        })

    for i in tqdm(range(0, len(ids), batch_size), desc="Indexing episodic_triples"):
        b_ids = ids[i:i+batch_size]
        b_docs = docs[i:i+batch_size]
        b_metas = metas[i:i+batch_size]
        b_embs = embed_texts(b_docs).tolist()
        col.add(ids=b_ids, embeddings=b_embs, documents=b_docs, metadatas=b_metas)

    print(f"  episodic_triples: {len(ids)} indexed")


def index_semantic_triples(client, triples, batch_size=16):
    """Index semantic triple evidence."""
    col = client.get_or_create_collection("semantic_triples")
    ids, docs, metas = [], [], []
    for i, t in enumerate(triples):
        tid = t.get("triple_id", f"st_{i}")
        text = f"{t['subject']} {t['predicate']} {t['object']}"
        ids.append(tid)
        docs.append(text)
        metas.append({
            "triple_id": tid,
            "subject": t["subject"],
            "predicate": t["predicate"],
            "object": t["object"],
            "category": t.get("category", ""),
            "source_refs": json.dumps(t.get("source_refs", [])),
            "memory_type": "semantic",
        })

    for i in tqdm(range(0, len(ids), batch_size), desc="Indexing semantic_triples"):
        b_ids = ids[i:i+batch_size]
        b_docs = docs[i:i+batch_size]
        b_metas = metas[i:i+batch_size]
        b_embs = embed_texts(b_docs).tolist()
        col.add(ids=b_ids, embeddings=b_embs, documents=b_docs, metadatas=b_metas)

    print(f"  semantic_triples: {len(ids)} indexed")


def vector_search(client, collection_name, query, top_k=20, filter_dict=None):
    """Search a Chroma collection. Returns list of dicts."""
    from src.utils.embedding_client import embed_query
    col = client.get_collection(collection_name)
    q_emb = embed_query(query).tolist()
    kwargs = dict(query_embeddings=[q_emb], n_results=top_k)
    if filter_dict:
        kwargs["where"] = filter_dict
    results = col.query(**kwargs)
    out = []
    if results["ids"] and results["ids"][0]:
        for i, doc_id in enumerate(results["ids"][0]):
            out.append({
                "id": doc_id,
                "document": results["documents"][0][i] if results["documents"] else "",
                "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                "score": results["distances"][0][i] if results["distances"] else 0,
            })
    return out
