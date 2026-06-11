import sqlite3
import json
import os
from pathlib import Path


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS entities (
    entity_id TEXT PRIMARY KEY,
    canonical_name TEXT NOT NULL,
    aliases TEXT,
    entity_type TEXT NOT NULL,
    description TEXT
);

CREATE TABLE IF NOT EXISTS episode_units (
    unit_id TEXT PRIMARY KEY,
    scale TEXT NOT NULL,
    chapter_start INTEGER NOT NULL,
    chapter_end INTEGER NOT NULL,
    paragraph_start INTEGER,
    paragraph_end INTEGER,
    text TEXT NOT NULL,
    event_caption TEXT,
    involved_entities TEXT,
    source_ref TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS episodic_triples (
    triple_id TEXT PRIMARY KEY,
    subject TEXT NOT NULL,
    predicate TEXT NOT NULL,
    object TEXT NOT NULL,
    subject_type TEXT,
    object_type TEXT,
    unit_id TEXT NOT NULL,
    scale TEXT NOT NULL,
    chapter_start INTEGER,
    chapter_end INTEGER,
    evidence TEXT,
    source_ref TEXT,
    confidence REAL,
    FOREIGN KEY(unit_id) REFERENCES episode_units(unit_id)
);

CREATE TABLE IF NOT EXISTS semantic_triples (
    triple_id TEXT PRIMARY KEY,
    subject TEXT NOT NULL,
    predicate TEXT NOT NULL,
    object TEXT NOT NULL,
    category TEXT NOT NULL,
    valid_from_chapter INTEGER,
    valid_to_chapter INTEGER,
    evidence_units TEXT,
    evidence TEXT,
    source_refs TEXT,
    confidence REAL,
    status TEXT
);

CREATE TABLE IF NOT EXISTS retrieval_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question TEXT NOT NULL,
    route TEXT NOT NULL,
    seed_entities TEXT,
    retrieved_contexts TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


def init_db(path="data/memory/memory.sqlite"):
    path = os.getenv("SQLITE_PATH", path)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    return conn


def insert_entity(conn, entity):
    conn.execute(
        "INSERT OR REPLACE INTO entities VALUES (?,?,?,?,?)",
        (entity.entity_id, entity.canonical_name, json.dumps(entity.aliases, ensure_ascii=False),
         entity.entity_type, entity.description),
    )
    conn.commit()


def insert_episode_unit(conn, unit):
    conn.execute(
        "INSERT OR REPLACE INTO episode_units VALUES (?,?,?,?,?,?,?,?,?,?)",
        (unit["unit_id"], unit["scale"], unit["chapter_start"], unit["chapter_end"],
         unit.get("paragraph_start"), unit.get("paragraph_end"), unit["text"],
         unit.get("event_caption"), json.dumps(unit.get("involved_entities", []), ensure_ascii=False),
         unit["source_ref"]),
    )
    conn.commit()


def insert_episodic_triple(conn, tri):
    conn.execute(
        "INSERT OR REPLACE INTO episodic_triples VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (tri["triple_id"], tri["subject"], tri["predicate"], tri["object"],
         tri.get("subject_type"), tri.get("object_type"), tri["unit_id"], tri["scale"],
         tri.get("chapter_start"), tri.get("chapter_end"), tri.get("evidence"),
         tri.get("source_ref"), tri.get("confidence")),
    )
    conn.commit()


def insert_semantic_triple(conn, tri):
    conn.execute(
        "INSERT OR REPLACE INTO semantic_triples VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (tri["triple_id"], tri["subject"], tri["predicate"], tri["object"],
         tri.get("category"), tri.get("valid_from_chapter"), tri.get("valid_to_chapter"),
         json.dumps(tri.get("evidence_units", []), ensure_ascii=False),
         json.dumps(tri.get("evidence", []), ensure_ascii=False),
         json.dumps(tri.get("source_refs", []), ensure_ascii=False),
         tri.get("confidence"), tri.get("status", "active")),
    )
    conn.commit()


def insert_retrieval_log(conn, question, route, seed_entities, contexts):
    conn.execute(
        "INSERT INTO retrieval_logs (question, route, seed_entities, retrieved_contexts) VALUES (?,?,?,?)",
        (question, json.dumps(route, ensure_ascii=False),
         json.dumps(seed_entities, ensure_ascii=False),
         json.dumps(contexts, ensure_ascii=False)),
    )
    conn.commit()
