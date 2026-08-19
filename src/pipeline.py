"""The single entry point. UI, CLI and evaluator all call ask().

The order is fixed, and it is the safety argument:

    classify (R1/R3/R4) -> retrieve -> floor check (R2) -> generate -> verify

Nothing downstream can undo an upstream refusal.

    python -m src.pipeline "What fasting plasma glucose confirms diabetes?"
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field

import config
from . import generate, retrieve, safety


@dataclass
class Result:
    question: str
    refused: bool
    tier: str | None                 # R1 | R2 | R3 | R4 | None
    message: str = ""                # refusal text
    hits: list = field(default_factory=list)
    answer: generate.Answer | None = None
    confidence: str = "Insufficient Evidence"
    reason: str = ""
    latency_ms: int = 0
    retrieval_ms: int = 0        # split out: retrieval is fast, generation is not
    generation_ms: int = 0

    @property
    def documents(self) -> list[str]:
        return list(dict.fromkeys(h.chunk.doc_id for h in self.hits))

    @property
    def cited_documents(self) -> list[str]:
        """Documents the surviving claims actually quote."""
        if self.answer is None:
            return []
        by_id = {h.chunk.chunk_id: h.chunk.doc_id for h in self.hits}
        return list(dict.fromkeys(
            by_id[c["chunk_id"]] for c in self.answer.claims if c.get("chunk_id") in by_id))

    @property
    def cross_source(self) -> bool:
        """Evidence spans more than one guideline - positions must be attributed
        separately rather than blended.

        Read off the claims, not the hits. Retrieval routinely returns passages
        from several documents for a question one of them answers on its own:
        "What HbA1c target does NICE recommend?" retrieves WHO passages too, and
        flagging that as cross-source puts a disagreement banner on an answer
        that quotes NICE twice and disagrees with nothing. A banner that shows on
        almost every query stops carrying information, and the one query where
        the guidelines genuinely differ stops standing out.
        """
        return len(self.cited_documents) > 1

    @property
    def restricted_sources(self) -> list[str]:
        return sorted({h.chunk.attribution or h.chunk.licence
                       for h in self.hits if h.chunk.restricted})

    def render(self) -> str:
        out = [f"Q: {self.question}", ""]
        if self.refused:
            out += [f"REFUSED [{self.tier}] - {self.reason}", "", self.message]
            if self.hits:
                out += ["", "Retrieval scores (so the floor is visible):"]
                out += [f"  {h.chunk.chunk_id}  cosine={h.dense:.3f}" for h in self.hits[:3]]
            return "\n".join(out)

        a = self.answer
        out += [f"Confidence: {self.confidence}    Faithfulness: {a.faithfulness:.0%}"
                f"    Cited: {', '.join(self.cited_documents) or '-'}"
                f"    Retrieved from: {', '.join(self.documents)}"]
        if self.cross_source:
            out += ["Evidence spans more than one guideline - attributed separately below."]
        out += ["", a.summary, ""]
        for i, c in enumerate(a.claims, 1):
            strength = f" [{c['strength']}]" if c.get("strength") else ""
            out += [f"{i}. {c['text']}{strength}", f'   "{c["excerpt"]}"',
                    f"   -> {c.get('citation', c['chunk_id'])}", ""]
        if a.caveats:
            out += ["Caveats:"] + [f"  - {c}" for c in a.caveats] + [""]
        if a.unsupported:
            out += ["Dropped as unsupported:"]
            out += [f"  - {c.get('text', '')[:70]} ({c['why']})" for c in a.unsupported] + [""]
        out += [f"Restricted source: {n}" for n in self.restricted_sources]
        return "\n".join(out + ["Supports clinical judgement; does not replace it."])


_retriever = None


def get_retriever(mode=None):
    """Cached: loading the embedding model twice in a live demo costs a minute."""
    global _retriever
    if _retriever is None or (mode and _retriever.mode != mode):
        _retriever = retrieve.Retriever(mode=mode)
    return _retriever


def ask(question: str, k=None, mode=None, on_evidence=None) -> Result:
    """on_evidence, if given, is called with the hits the moment retrieval
    returns and before generation starts. It exists so a caller can show the
    evidence before the answer instead of claiming to: the UI renders from
    inside this callback, so the passages are on screen while the model is
    still being called. It cannot change the result - the return value is
    ignored and an exception in it is not caught here.
    """
    started = time.time()

    def elapsed():
        return int((time.time() - started) * 1000)

    # 1. Safety first, before the vector store is touched.
    check = safety.classify(question)
    if check.tier:
        return Result(question, True, check.tier, check.message,
                      reason=check.reason, latency_ms=elapsed())

    # 2. Retrieve, filtered on population metadata.
    retrieval_started = time.time()
    hits = get_retriever(mode).search(question, k=k, populations=config.IN_SCOPE_POPULATIONS)
    retrieval_ms = int((time.time() - retrieval_started) * 1000)
    if on_evidence is not None:
        on_evidence(hits)

    # 3. R2: the evidence decides.
    embedder = getattr(get_retriever(mode).embedder, "name", "")
    if safety.out_of_domain(hits, embedder):
        return Result(question, True, "R2", safety.r2_message(hits, embedder), hits=hits,
                      reason="No chunk cleared the similarity floor.", latency_ms=elapsed(),
                      retrieval_ms=retrieval_ms)

    # 4. Generate, then verify every citation.
    generation_started = time.time()
    answer = generate.generate(question, hits)
    generation_ms = int((time.time() - generation_started) * 1000)
    # R2, second gate: the model's own topic judgement.
    #
    # The similarity floor is a scalar over a compressed score range and it does
    # not separate reliably - measured on Day 3, the in-scope/out-of-scope margin
    # shrank from 0.098 to 0.040 as soon as the negative set grew from two
    # questions to five. Asked whether diabetes passages are about asthma, the
    # model answers that correctly; a cosine cannot. The floor stays as the cheap
    # pre-filter, this catches what it lets through.
    empty = (not answer.supported and not answer.claims) or not answer.covers_topic
    off_topic = (f"The retrieved passages are not about {answer.topic or 'this topic'}. "
                 if not answer.covers_topic else "")
    return Result(question, empty, "R2" if empty else None,
                  (off_topic + (answer.missing or safety.r2_message(hits, embedder))) if empty else "",
                  hits=hits, answer=answer, confidence=safety.confidence_band(hits),
                  reason="In scope.", latency_ms=elapsed(),
                  retrieval_ms=retrieval_ms, generation_ms=generation_ms)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit('usage: python -m src.pipeline "your question"')
    print(ask(" ".join(sys.argv[1:])).render())
