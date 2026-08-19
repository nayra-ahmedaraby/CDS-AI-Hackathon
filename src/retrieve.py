"""Retrieval: BM25 + dense, fused by reciprocal rank, optionally reranked.

Why hybrid and not dense alone: the best content in this corpus is numeric.
"7.0", "126", "6.1-6.9" embed weakly against prose, and those are exactly the
values the near-miss questions turn on. BM25 matches them exactly, dense
catches the paraphrase, fusion takes both. It is the single biggest lever on
Precision@K here - the ablation prints the delta.

BM25 is 25 lines here instead of a dependency, so the ablation can say exactly
what it did.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np

import config
from . import units, vector_store
from .chunking import Chunk

_TOKEN = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)?")     # keeps "7.0" and "6.5" whole


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


# --------------------------------------------------------------- embeddings
class HashEmbedder:
    """Character 3-grams hashed into a fixed vector. No model, no download.

    Weak at semantics - never report numbers from it. It exists so that a
    failed download on Day 5 morning is an inconvenience, not a dead demo.
    """
    name = "hash-fallback"

    def __init__(self, dim=512):
        self.dim = dim

    def encode(self, texts, is_query=False):
        rows = []
        for text in texts:
            v = np.zeros(self.dim, dtype=np.float32)
            t = text.lower()
            for f in t.split() + [t[i:i + 3] for i in range(len(t) - 2)]:
                v[int.from_bytes(hashlib.md5(f.encode()).digest()[:4], "little") % self.dim] += 1
            n = np.linalg.norm(v)
            rows.append(v / n if n else v)
        return np.vstack(rows)


class STEmbedder:
    def __init__(self, model_name):
        from sentence_transformers import SentenceTransformer
        self.name = model_name
        self.model = SentenceTransformer(model_name)
        # BGE wants an instruction prefix on the query side only.
        self.prefix = ("Represent this sentence for searching relevant passages: "
                       if "bge" in model_name.lower() else "")

    def encode(self, texts, is_query=False):
        if is_query and self.prefix:
            texts = [self.prefix + t for t in texts]
        return self.model.encode(texts, normalize_embeddings=True, convert_to_numpy=True,
                                 batch_size=32, show_progress_bar=False).astype(np.float32)


def get_embedder(model_name: str):
    """Real model if we can load it, hash fallback if not - loudly."""
    if model_name in ("hash", HashEmbedder.name):     # also matches a saved index
        return HashEmbedder()
    try:
        return STEmbedder(model_name)
    except Exception as exc:                          # no package, network or cache
        print(f"[embeddings] cannot load {model_name}: {exc.__class__.__name__}")
        print("[embeddings] USING HASH FALLBACK - retrieval will be poor and the "
              "numbers are not reportable.")
        return HashEmbedder()


# --------------------------------------------------------------------- BM25
class BM25:
    def __init__(self, docs: list[list[str]], k1=1.5, b=0.75):
        self.k1, self.n = k1, len(docs)
        lens = np.array([len(d) for d in docs], dtype=np.float32)
        avg = float(lens.mean()) if self.n else 1.0
        self.norm = k1 * (1 - b + b * lens / (avg or 1.0))
        postings = defaultdict(list)
        for i, doc in enumerate(docs):
            for term, freq in Counter(doc).items():
                postings[term].append((i, freq))
        self.index = {}
        for term, plist in postings.items():
            idx = np.array([i for i, _ in plist])
            tf = np.array([f for _, f in plist], dtype=np.float32)
            idf = math.log(1 + (self.n - len(plist) + 0.5) / (len(plist) + 0.5))
            self.index[term] = (idx, tf, idf)

    def scores(self, query: str) -> np.ndarray:
        out = np.zeros(self.n, dtype=np.float32)
        for term in set(tokenize(query)):
            hit = self.index.get(term)
            if hit:
                idx, tf, idf = hit
                out[idx] += idf * tf * (self.k1 + 1) / (tf + self.norm[idx])
        return out


def rrf(*score_arrays) -> np.ndarray:
    """Reciprocal rank fusion: combines ranks, not scores, so BM25's unbounded
    values cannot swamp cosine's 0-1 range."""
    out = np.zeros(len(score_arrays[0]), dtype=np.float32)
    for arr in score_arrays:
        ranks = np.empty(len(arr), dtype=np.float32)
        ranks[np.argsort(-arr)] = np.arange(1, len(arr) + 1)
        out += 1.0 / (config.RRF_K + ranks)
    return out


# ---------------------------------------------------------------- retriever
@dataclass
class Hit:
    chunk: Chunk
    dense: float      # cosine, 0-1; the safety floor reads this
    bm25: float
    score: float      # fused ranking score
    rank: int


class Retriever:
    def __init__(self, mode=None, model_name=None):
        self.mode = mode or config.RETRIEVAL_MODE
        chunk_file = config.INDEX_DIR / "chunks.jsonl"
        if not chunk_file.exists():
            raise FileNotFoundError("No index. Run:  python -m src.ingest")
        self.chunks = [Chunk(**json.loads(l)) for l in chunk_file.read_text().splitlines() if l.strip()]
        meta = json.loads((config.INDEX_DIR / "index_meta.json").read_text())
        self._meta = meta
        self._pop_mask = None
        self.store = vector_store.get_store(meta.get("vector_store"))
        self.chunk_ids = [c.chunk_id for c in self.chunks]
        self.embedder = get_embedder(model_name or meta["embedding_model"])
        self._reconcile_index(meta)
        self.bm25 = BM25([tokenize(c.search_text) for c in self.chunks])
        self._reranker = None

    def _population_mask(self):
        """Which chunks may answer an in-scope question, or None for all of them.

        The rule is positive - the chunk must be tagged with the population the
        corpus is written for - and not an overlap test against
        IN_SCOPE_POPULATIONS. Every chunk in this corpus carries "adult", so an
        overlap test is non-empty for all 230 and removes nothing: the filter
        read like a guarantee and was a no-op.

        It runs only on an index whose tags were written by the current
        revision of chunking.tag_populations. Revision 1 mislabelled the
        diagnostic-criteria table as type-1-only, so filtering on those tags
        would have deleted the corpus's most-cited passage - a filter on stale
        metadata is more dangerous than no filter, because the removal is
        invisible downstream.
        """
        if self._pop_mask is not None:
            return self._pop_mask if self._pop_mask is not False else None

        revision = self._meta.get("population_tagging", 1)
        if revision != config.POPULATION_TAGGING_REVISION:
            print(f"[retrieval] population filter OFF: index tagged at revision "
                  f"{revision}, code expects {config.POPULATION_TAGGING_REVISION}. "
                  "Re-run `python -m src.ingest`. R3 is still enforced pre-retrieval "
                  "by safety.classify.")
            self._pop_mask = False
            return None

        mask = np.array([config.REQUIRED_POPULATION in c.populations for c in self.chunks])
        print(f"[retrieval] population filter ON: {int(mask.sum())}/{len(mask)} chunks "
              f"tagged {config.REQUIRED_POPULATION}")
        self._pop_mask = mask
        return mask

    def _reconcile_index(self, meta):
        """The stored vectors belong to the embedder that wrote them.

        If that model fails to load - no package, no network, an empty HF cache
        with HF_HUB_OFFLINE set - `get_embedder` hands back the hash fallback,
        whose vectors are a different width entirely. Multiplying the two raises
        a matmul shape error at the first query, which turns the "a failed
        download is an inconvenience, not a dead demo" fallback into exactly a
        dead demo.

        So re-embed in memory instead. 230 chunks on the hash embedder is under
        a second, nothing is written to disk, and the floor has already been
        switched to SIMILARITY_FLOOR_FALLBACK by `safety.floor_for`, which reads
        the embedder name. Retrieval quality is poor and the numbers are not
        reportable - the same thing get_embedder already said - but the demo
        answers questions.
        """
        indexed = meta.get("embedding_model", "")
        if self.embedder.name == indexed:
            return
        print(f"[embeddings] index was built with {indexed!r}, loaded {self.embedder.name!r}")
        print(f"[embeddings] re-embedding {len(self.chunks)} chunks in memory - "
              "retrieval quality is degraded and these numbers are not reportable")
        vectors = self.embedder.encode([c.search_text for c in self.chunks])
        self.store = vector_store.NumpyStore()
        self.store.vectors, self.store.path = vectors, None   # memory only, never saved

    def search(self, question, k=None, populations=None) -> list[Hit]:
        k = k or config.TOP_K
        query = units.normalise_query(question)       # ask in mmol/L, match mg/dL too

        dense = self.store.scores(self.embedder.encode([query], is_query=True)[0],
                                  self.chunk_ids)
        lexical = self.bm25.scores(query)
        fused = {"dense": dense, "bm25": lexical}.get(self.mode)
        if fused is None:
            fused = rrf(dense, lexical)

        # R3 support: filter on population before scoring, not after, so type 2
        # text cannot answer a type 1 or pregnancy question.
        allowed = self._population_mask() if populations else None
        if allowed is not None:
            fused = np.where(allowed, fused, -np.inf)
            dense = np.where(allowed, dense, -np.inf)
            lexical = np.where(allowed, lexical, -np.inf)

        pool = np.argsort(-fused)[:min(config.CANDIDATE_POOL, len(self.chunks))]
        idx = [i for i in pool if np.isfinite(fused[i])]
        if self.mode == "hybrid_union":
            idx = self._union(dense, lexical, idx)
        if self.mode == "hybrid_rerank":
            idx = self._rerank(query, idx)

        return [Hit(self.chunks[i], float(dense[i]), float(lexical[i]), float(fused[i]), r + 1)
                for r, i in enumerate(idx[:k])]

    def _union(self, dense, lexical, fused_order, reserve=2):
        """Give each retriever guaranteed slots at the top, then fill by fusion.

        Reciprocal rank fusion rewards passages both retrievers rank decently
        and buries one that only a single retriever loves. That is usually
        right, and it is exactly wrong when a question is answered by a passage
        the other side cannot see: a cross-guideline comparison where dense
        catches the paraphrase and BM25 has no term overlap at all. Reserving
        the top slots costs a little precision on the easy classes and is the
        difference between finding that passage and never seeing it.
        """
        out: list[int] = []
        top_dense = [i for i in np.argsort(-dense) if np.isfinite(dense[i])][:reserve]
        top_lex = [i for i in np.argsort(-lexical) if np.isfinite(lexical[i])][:reserve]
        for i in [x for pair in zip(top_dense, top_lex) for x in pair] + list(fused_order):
            if i not in out:
                out.append(i)
        return out

    def _rerank(self, query, idx):
        if self._reranker is None:
            try:
                from sentence_transformers import CrossEncoder
                self._reranker = CrossEncoder(config.RERANK_MODEL)
            except Exception as exc:
                print(f"[rerank] unavailable ({exc.__class__.__name__}) - keeping fusion order")
                self._reranker = False
        if not self._reranker:
            return idx
        scores = self._reranker.predict([(query, self.chunks[i].text) for i in idx])
        return [i for _, i in sorted(zip(scores, idx), key=lambda p: -p[0])]
