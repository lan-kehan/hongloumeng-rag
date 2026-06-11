import sqlite3, json
conn = sqlite3.connect("data/memory/memory.sqlite")

print("=== Episodic Triples (事件三元组) ===")
rows = conn.execute("SELECT * FROM episodic_triples ORDER BY RANDOM() LIMIT 5").fetchall()
cols = [d[0] for d in conn.execute("SELECT * FROM episodic_triples LIMIT 1").description]
for r in rows:
    d = dict(zip(cols, r))
    print(f"  [{d['scale']}] {d['subject']} --{d['predicate']}--> {d['object']}")
    print(f"    证据: {(d.get('evidence') or '')[:120]}")
    print(f"    出处: {d.get('source_ref','')}  置信度: {d.get('confidence',0)}")
    print()

print("=== Semantic Triples (语义三元组) ===")
rows = conn.execute("SELECT * FROM semantic_triples ORDER BY RANDOM() LIMIT 5").fetchall()
cols = [d[0] for d in conn.execute("SELECT * FROM semantic_triples LIMIT 1").description]
for r in rows:
    d = dict(zip(cols, r))
    print(f"  [{d['category']}] {d['subject']} --{d['predicate']}--> {d['object']}")
    ev = d.get("evidence") or ""
    try:
        ev_parsed = json.loads(ev)
        if isinstance(ev_parsed, list) and ev_parsed:
            ev = ev_parsed[0]
    except:
        pass
    print(f"    证据: {str(ev)[:120]}")
    refs = d.get("source_refs") or ""
    print(f"    出处: {str(refs)[:120]}  状态: {d.get('status','')}  章节: {d.get('valid_from_chapter')}-{d.get('valid_to_chapter')}")
    print()

print(f"Total episodic: {conn.execute('SELECT COUNT(*) FROM episodic_triples').fetchone()[0]}")
print(f"Total semantic: {conn.execute('SELECT COUNT(*) FROM semantic_triples').fetchone()[0]}")
conn.close()
