"""A disk cache for raw model responses.

Temperature is 0, so the same question over the same passages from the same
model is the same answer. Paying for it twice buys nothing, and on a free tier
it buys nothing at the cost of the run: 39 evaluation questions against a
20-per-day quota does not finish, and the half that does finish is a mixture of
two systems.

What the key covers is the point. Question, model, the exact chunk ids in the
exact order they were passed, and a hash of the system prompt. Change any of
those and it is a different question with a different answer, so it misses and
calls the model. Re-run the same evaluation twice and it hits every time.

What it deliberately does not do is hide itself. `stats()` reports hits and
misses and the evaluation report prints them, because an answer served from
disk is still an answer the model gave - but a reader is entitled to know that
today's run made three calls rather than thirty-nine.

The file lives under data/index/, which is gitignored: it holds excerpts of
NICE text and must not be committed any more than the index itself.
"""

from __future__ import annotations

import hashlib
import json
import os

import config

PATH = config.INDEX_DIR / "generation_cache.json"

_store: dict[str, dict] | None = None
_hits = 0
_misses = 0


def enabled() -> bool:
    """Off with CDS_NO_CACHE=1, for proving a run is live rather than replayed."""
    return not os.environ.get("CDS_NO_CACHE")


def key(question: str, model: str, chunk_ids, prompt: str) -> str:
    material = json.dumps({"q": " ".join(question.split()),
                           "m": model,
                           "c": list(chunk_ids),
                           "p": hashlib.sha256(prompt.encode()).hexdigest()[:16]},
                          sort_keys=True)
    return hashlib.sha256(material.encode()).hexdigest()[:32]


def _load() -> dict[str, dict]:
    global _store
    if _store is None:
        try:
            _store = json.loads(PATH.read_text(encoding="utf-8"))
            if not isinstance(_store, dict):        # a foreign file shape
                _store = {}
        except (FileNotFoundError, json.JSONDecodeError):
            _store = {}
    return _store


def get(cache_key: str) -> str | None:
    global _hits, _misses
    entry = _load().get(cache_key)
    if entry is None or "raw" not in entry:
        _misses += 1
        return None
    _hits += 1
    return entry["raw"]


def put(cache_key: str, raw: str, question: str, model: str, chunk_ids) -> None:
    store = _load()
    store[cache_key] = {"raw": raw, "question": question, "model": model,
                        "chunk_ids": list(chunk_ids)}
    PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(store, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(PATH)                               # never a half-written cache


def stats() -> tuple[int, int]:
    return _hits, _misses


def summary() -> str:
    if not enabled():
        return "cache disabled (CDS_NO_CACHE set) - every answer was a live call"
    if not (_hits or _misses):
        return ""
    return (f"{_hits} of {_hits + _misses} model responses were replayed from "
            f"{PATH.name}; {_misses} were live calls")


if __name__ == "__main__":                          # python -m src.gen_cache
    store = _load()
    print(f"{PATH}\n{len(store)} cached responses")
    models = sorted({e.get("model", "?") for e in store.values()})
    print("models:", ", ".join(models) or "-")
    for entry in list(store.values())[:5]:
        print(f"  [{entry.get('model', '?')}] {entry.get('question', '')[:64]}")
