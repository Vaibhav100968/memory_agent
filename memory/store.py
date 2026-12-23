"""SQLite fact store with local embeddings (semantic search by cosine similarity).

Same idea as pgvector, at small scale: each fact is stored with an embedding vector,
and search = embed the query, compare against stored vectors, return the closest.
"""
import sqlite3
import time
import numpy as np

_MODEL = None


def embed(texts: list[str]) -> np.ndarray:
    """Local embedding model (BAAI/bge-small-en-v1.5, 384 dims). Vectors are unit length."""
    global _MODEL
    if _MODEL is None:
        from fastembed import TextEmbedding
        _MODEL = TextEmbedding("BAAI/bge-small-en-v1.5")
    vecs = np.array(list(_MODEL.embed(texts)), dtype=np.float32)
    return vecs / np.linalg.norm(vecs, axis=1, keepdims=True)


class FactStore:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("""CREATE TABLE IF NOT EXISTS facts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            text TEXT NOT NULL,
            embedding BLOB NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',   -- active | superseded
            superseded_by INTEGER,
            session INTEGER,
            created_at REAL NOT NULL)""")
        self.db.commit()

    def save(self, text: str, session: int = 0) -> int:
        vec = embed([text])[0]
        cur = self.db.execute(
            "INSERT INTO facts(text, embedding, session, created_at) VALUES (?,?,?,?)",
            (text, vec.tobytes(), session, time.time()))
        self.db.commit()
        return cur.lastrowid

    def search(self, query: str, k: int = 5, min_score: float = 0.0,
               include_superseded: bool = False) -> list[dict]:
        where = "" if include_superseded else "WHERE status='active'"
        rows = self.db.execute(
            f"SELECT id, text, embedding, status, session FROM facts {where}").fetchall()
        if not rows:
            return []
        mat = np.stack([np.frombuffer(r[2], dtype=np.float32) for r in rows])
        scores = mat @ embed([query])[0]          # cosine similarity (unit vectors)
        order = np.argsort(-scores)[:k]
        return [{"id": rows[i][0], "text": rows[i][1], "score": round(float(scores[i]), 3),
                 "status": rows[i][3], "session": rows[i][4]}
                for i in order if scores[i] >= min_score]

    def supersede(self, old_id: int, new_text: str, session: int = 0) -> int:
        new_id = self.save(new_text, session)
        self.db.execute("UPDATE facts SET status='superseded', superseded_by=? WHERE id=?",
                        (new_id, old_id))
        self.db.commit()
        return new_id

    def all(self, include_superseded: bool = True) -> list[dict]:
        where = "" if include_superseded else "WHERE status='active'"
        rows = self.db.execute(
            f"SELECT id, text, status, session FROM facts {where} ORDER BY id").fetchall()
        return [{"id": r[0], "text": r[1], "status": r[2], "session": r[3]} for r in rows]
