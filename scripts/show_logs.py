import sqlite3, json

conn = sqlite3.connect("data/memory/memory.sqlite")
total = conn.execute("SELECT COUNT(*) FROM retrieval_logs").fetchone()[0]
print("Total logs:", total)

rows = conn.execute("SELECT * FROM retrieval_logs ORDER BY id DESC LIMIT 5").fetchall()
cols = [d[0] for d in conn.execute("SELECT * FROM retrieval_logs LIMIT 1").description]

for r in rows:
    d = dict(zip(cols, r))
    qid = d.get("id", "?")
    q = d.get("question", "")[:120]
    print()
    print("--- Query #{} ---".format(qid))
    print("Q:", q)
    rt = json.loads(d.get("route", "{}"))
    print("Route: {} epi={} sem={}".format(
        rt.get("query_type", "?"),
        rt.get("use_episodic"),
        rt.get("use_semantic")))
    seeds = json.loads(d.get("seed_entities", "[]"))
    print("Seeds:", seeds[:8])
    ctxs = json.loads(d.get("retrieved_contexts", "[]"))
    print("Retrieved {} contexts:".format(len(ctxs)))
    for i, ctx in enumerate(ctxs[:6]):
        mt = ctx.get("memory_type", "?")
        sc = ctx.get("score", 0)
        if mt == "episodic":
            uid = ctx.get("unit_id", "")
            print("  [{}] epi uid={} score={:.3f}".format(i, uid, sc))
        else:
            subj = ctx.get("subject", "")
            pred = ctx.get("predicate", "")
            obj = ctx.get("object", "")
            refs = ctx.get("source_refs", "")
            print("  [{}] sem {} --{}--> {} score={:.3f} refs={}".format(i, subj, pred, obj, sc, str(refs)[:80]))

conn.close()
