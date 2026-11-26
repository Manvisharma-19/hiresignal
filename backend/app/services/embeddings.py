"""
Text -> vector (a list of 384 numbers) so we can measure "meaning similarity".

"ML Engineer" and "Machine Learning Developer" share no words but end up close together.

Two backends:
- fastembed: the real model (BAAI/bge-small-en-v1.5, runs on CPU via ONNX, ~130MB download once)
- hash:      a no-download fallback based on word hashing. Used in tests / tiny servers.
If fastembed can't load (no internet, low memory), we automatically fall back to hash.
"""
import logging
from functools import lru_cache

import numpy as np

from ..config import settings
from ..database import EMBED_DIM

log = logging.getLogger(__name__)


class _HashEmbedder:
    name = "hash"

    def __init__(self):
        from sklearn.feature_extraction.text import HashingVectorizer

        self.vec = HashingVectorizer(
            n_features=EMBED_DIM, ngram_range=(1, 2), alternate_sign=True, norm="l2", stop_words="english"
        )

    def embed(self, texts: list[str]) -> np.ndarray:
        return self.vec.transform(texts).toarray().astype(np.float32)


class _FastEmbedder:
    name = "fastembed"

    def __init__(self):
        from fastembed import TextEmbedding

        self.model = TextEmbedding("BAAI/bge-small-en-v1.5", threads=1)  # 1 thread = less memory on small servers

    def embed(self, texts: list[str]) -> np.ndarray:
        return np.asarray(list(self.model.embed(texts, batch_size=32)), dtype=np.float32)


@lru_cache(maxsize=1)
def get_embedder():
    if settings.embedding_backend == "fastembed":
        try:
            emb = _FastEmbedder()
            emb.embed(["warm up"])
            log.info("Using fastembed embeddings")
            return emb
        except Exception as e:  # no internet / not installed / out of memory
            log.warning("fastembed unavailable (%s). Falling back to hash embeddings.", e)
    return _HashEmbedder()


def _normalize(m: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(m, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return m / norms


def embed_texts(texts: list[str]) -> np.ndarray:
    """Returns an (n, 384) array of unit-length vectors."""
    if not texts:
        return np.zeros((0, EMBED_DIM), dtype=np.float32)
    return _normalize(get_embedder().embed([t[:4000] for t in texts]))


def embed_text(text: str) -> np.ndarray:
    return embed_texts([text])[0]


def backend_name() -> str:
    return get_embedder().name


def job_text(title: str, skills: list[str], description: str) -> str:
    """What we embed for a job: title twice (it matters most), skills, then description."""
    return f"{title}. {title}. Skills: {', '.join(skills)}. {description[:1500]}"


def profile_text(preferred_role: str, skills: list[str], resume_text: str) -> str:
    return f"{preferred_role}. Skills: {', '.join(skills)}. {resume_text[:1500]}"


def cosine(a, b) -> float:
    if a is None or b is None:
        return 0.0
    a = np.asarray(a, dtype=np.float32)
    b = np.asarray(b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    return float(a @ b / denom) if denom else 0.0
