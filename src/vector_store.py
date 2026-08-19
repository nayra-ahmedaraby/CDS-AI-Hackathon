"""The vector index, behind one interface, with two backends.

Both answer the same question: given a query vector, what is the cosine score
of every chunk, in chunk order. Everything above this file - fusion, the
population filter, the similarity floor, the confidence bands - reads that
array and does not care where it came from.

`numpy` is a memory-mapped array next to the chunks. No service, no schema, no
version drift; the whole index is two files you can delete and rebuild in a
minute. It is the right default for 230 chunks.

`chroma` is a persistent vector database with its own storage, ids and
metadata. It is what the corpus needs the day it stops fitting in memory, and
it survives a process restart without re-embedding.

They must agree. `python -m src.ingest --compare-stores` builds both and prints
the largest per-chunk score difference; anything above 1e-4 is a defect, not a
backend preference. That check is the reason the swap is safe to make on Day 3.
"""

from __future__ import annotations

import numpy as np

import config

COLLECTION = "cds_lite_chunks"


class NumpyStore:
    """Cosine over a normalised matrix. The default."""

    name = "numpy"

    def __init__(self, path=None):
        self.path = (path or config.INDEX_DIR) / "embeddings.npy"
        self.vectors = np.load(self.path) if self.path.exists() else None

    def build(self, chunk_ids, vectors, metadatas=None):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        np.save(self.path, vectors)
        self.vectors = vectors

    def scores(self, query_vector: np.ndarray, chunk_ids=None) -> np.ndarray:
        return self.vectors @ query_vector

    def count(self) -> int:
        return 0 if self.vectors is None else int(self.vectors.shape[0])


class ChromaStore:
    """Persistent Chroma collection.

    Queried for every chunk rather than the top-k, so the score array handed
    back is complete and fusion behaves exactly as it does on numpy. That is
    fine at this corpus size and would become a pool query - CANDIDATE_POOL
    results instead of all - at a scale where "all" stops being cheap.
    """

    name = "chroma"

    def __init__(self, path=None):
        import chromadb

        self.dir = str((path or config.INDEX_DIR) / "chroma")
        self.client = chromadb.PersistentClient(path=self.dir)
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION,
            # Vectors are already L2-normalised, so cosine distance is
            # 1 - dot, and the score conversion below is exact.
            metadata={"hnsw:space": "cosine"},
        )

    def build(self, chunk_ids, vectors, metadatas=None):
        existing = self.collection.get(include=[])["ids"]
        if existing:
            self.collection.delete(ids=existing)     # rebuild, never merge
        self.collection.upsert(
            ids=list(chunk_ids),
            embeddings=[v.tolist() for v in vectors],
            metadatas=list(metadatas) if metadatas else None,
        )

    def scores(self, query_vector: np.ndarray, chunk_ids=None) -> np.ndarray:
        found = self.collection.query(
            query_embeddings=[query_vector.tolist()],
            n_results=self.count(),
            include=["distances"],
        )
        by_id = dict(zip(found["ids"][0], found["distances"][0]))
        # Back to cosine, in the caller's chunk order. A chunk missing from the
        # collection scores 0 rather than silently shifting its neighbours.
        return np.array([1.0 - by_id.get(cid, 1.0) for cid in chunk_ids],
                        dtype=np.float32)

    def count(self) -> int:
        return self.collection.count()


def get_store(backend: str | None = None, path=None):
    backend = (backend or config.VECTOR_STORE).lower()
    if backend == "chroma":
        try:
            return ChromaStore(path)
        except ImportError:
            print("[store] chromadb not installed - falling back to numpy. "
                  "pip install chromadb")
    return NumpyStore(path)


def compare(chunk_ids, vectors, queries) -> float:
    """Largest score difference between the two backends. Should be ~0."""
    numpy_store, chroma_store = NumpyStore(), ChromaStore()
    numpy_store.build(chunk_ids, vectors)
    chroma_store.build(chunk_ids, vectors)
    worst = 0.0
    for query in queries:
        a = numpy_store.scores(query, chunk_ids)
        b = chroma_store.scores(query, chunk_ids)
        worst = max(worst, float(np.abs(a - b).max()))
    return worst
