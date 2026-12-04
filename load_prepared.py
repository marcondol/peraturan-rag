"""Load pre-embedded RAG chunks (JSONL) into pgvector.

Reads the .jsonl parts produced by prepare_embeddings.py in this folder
(one line per chunk: {"id", "source", "text", "embedding"}) and inserts
them into the rag_documents table, using the same schema and the same
INSERT statement as app/ingest.py (ON CONFLICT (id) DO UPDATE), so
re-running is safe (idempotent).

Needs: a running Postgres with pgvector (on the mini PC:
`docker compose up -d` in the repo first) and RAG_DATABASE_URL.

Usage:
    export RAG_DATABASE_URL="postgresql://rag:rag@localhost:5432/rag"
    python3 load_prepared.py [--dir .] [--db-url ...] [--app-dir ...]

    --dir      folder with the <stem>.jsonl parts (default: this folder)
    --db-url   overrides RAG_DATABASE_URL
    --app-dir  folder with app/rag.py for ensure_schema
               (default: the repo's app/ directory)

Note: this loader was NOT tested end-to-end on the prep machine (no
Postgres there) — only py_compile. The first real insert is tomorrow
morning's step on the mini PC; watch the printed counts.
"""

import argparse
import json
import os
import sys
from pathlib import Path

DEFAULT_APP_DIR = (
    "/home/hatch/workspace/goals/cv-and-linkedin-refresh-for-senior-devsecops-roles"
    "/files/rag-llm-observability/app"
)
COMMIT_EVERY = 100

INSERT_SQL = (
    "INSERT INTO rag_documents (id, source, text, embedding) "
    "VALUES (%s, %s, %s, %s::vector) "
    "ON CONFLICT (id) DO UPDATE SET "
    "source = EXCLUDED.source, text = EXCLUDED.text, "
    "embedding = EXCLUDED.embedding"
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Load prepared JSONL chunks into pgvector"
    )
    parser.add_argument(
        "--dir",
        default=str(Path(__file__).resolve().parent),
        help="folder with <stem>.jsonl parts (default: this script's folder)",
    )
    parser.add_argument(
        "--db-url",
        default="",
        help="overrides RAG_DATABASE_URL",
    )
    parser.add_argument(
        "--app-dir",
        default=os.environ.get("RAG_APP_DIR", DEFAULT_APP_DIR),
        help="folder with app/rag.py (ensure_schema). On the mini PC this "
        "is the repo's app/ folder — pass it explicitly, e.g. "
        "--app-dir ~/peraturan-rag/app",
    )
    args = parser.parse_args()

    if not Path(args.app_dir, "rag.py").exists():
        print(
            f"app/rag.py tidak ketemu di {args.app_dir} — jalankan dengan "
            "--app-dir <folder app/ repo di mini PC> "
            "(atau set RAG_APP_DIR)",
            file=sys.stderr,
        )
        return 1

    db_url = args.db_url or os.environ.get("RAG_DATABASE_URL", "")
    if not db_url:
        print(
            "RAG_DATABASE_URL belum diisi (atau pakai --db-url)",
            file=sys.stderr,
        )
        return 1

    sys.path.insert(0, args.app_dir)
    from rag import EMBEDDING_DIM, ensure_schema  # noqa: E402

    import psycopg  # noqa: E402

    parts = sorted(Path(args.dir).glob("*.jsonl"))
    if not parts:
        print(f"Tidak ada *.jsonl di {args.dir}", file=sys.stderr)
        return 1

    rows: list[dict] = []
    for part in parts:
        with part.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rows.append(json.loads(line))
    print(f"{len(parts)} file JSONL -> {len(rows)} chunk dibaca")

    bad = [
        r["id"]
        for r in rows
        if len(r.get("embedding", [])) != EMBEDDING_DIM or not r.get("text", "").strip()
    ]
    if bad:
        print(
            f"PERINGATAN: {len(bad)} chunk bermasalah "
            f"(dimensi != {EMBEDDING_DIM} atau teks kosong), contoh: {bad[:5]}",
            file=sys.stderr,
        )
        return 1
    ids = [r["id"] for r in rows]
    if len(set(ids)) != len(ids):
        print("PERINGATAN: ada chunk id duplikat di file JSONL", file=sys.stderr)
        return 1

    with psycopg.connect(db_url) as conn:
        ensure_schema(conn)
        print(f"Skema siap: rag_documents (vector({EMBEDDING_DIM}))")
        inserted = 0
        with conn.cursor() as cur:
            for row in rows:
                cur.execute(
                    INSERT_SQL,
                    (
                        row["id"],
                        row["source"],
                        row["text"],
                        str(row["embedding"]),
                    ),
                )
                inserted += 1
                if inserted % COMMIT_EVERY == 0:
                    conn.commit()
                    print(f"  {inserted}/{len(rows)} chunk tersimpan", flush=True)
        conn.commit()
        print(f"  {inserted}/{len(rows)} chunk tersimpan", flush=True)
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM rag_documents")
            total_in_db = cur.fetchone()[0]
    print(
        f"Selesai: {inserted} chunk dimuat; "
        f"rag_documents sekarang berisi {total_in_db} baris"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
