"""Recompute all embeddings. Run after changing EMBEDDING_BACKEND:  python -m scripts.reembed"""
from app.database import SessionLocal, init_db
from app.models import AppMeta
from app.services.embeddings import backend_name
from app.services.indexing import reembed_all

if __name__ == "__main__":
    init_db()
    with SessionLocal() as db:
        n = reembed_all(db)
        meta = db.get(AppMeta, "embedding_backend")
        if meta:
            meta.value = backend_name()
        else:
            db.add(AppMeta(key="embedding_backend", value=backend_name()))
        db.commit()
    print(f"Re-embedded {n} jobs with backend '{backend_name()}'.")
