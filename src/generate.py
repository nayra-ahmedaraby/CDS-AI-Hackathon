"""Generation: grounded answers whose citations are checked, not trusted.

Two choices carry the grounding score.

1. The model returns claims, not prose. Each claim names a chunk_id and quotes
   that chunk verbatim. Prose cannot be checked; a claim with an excerpt can be
   checked in one line.
2. verify() checks it. Every excerpt is re-read against the chunk it cites, and
   anything that is not there is dropped and shown. That is the unsupported-
   claim detector: a check that runs, not a prompt that asks.

With no ANTHROPIC_API_KEY set, the extractive fallback returns the retrieved
passages with their citations. Less fluent, still grounded - so a missing key
on Day 5 is not a dead demo.
"""

from __future__ import annotations

import json
import os
import random
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

import config

from . import gen_cache

# Restricted sources (NICE) are licensed for short attributed excerpts only.
RESTRICTED_EXCERPT_WORDS = 25

SYSTEM_PROMPT = """You answer clinical questions using ONLY the evidence passages provided.

Rules:
- Use only the passages. You have no other medical knowledge in this task.
- Every claim must be traceable to one passage and quoted verbatim from it.
- Never merge two passages into one claim. Attribute each separately.
- If passages disagree, say so and report both positions separately, each with its
  own source, strength label and the setting it was written for. Do not average
  them, do not pick a winner. Guidelines differ because context and cost-
  effectiveness differ, and that is the answer.
- If a recommendation carries a strength label (strong / conditional), state it
  exactly as written. Never infer a strength that is not there.
- Decide the topic question FIRST, before writing any claim. Name the condition or
  medicine the question is about, then say whether the passages are about that same
  thing. Passages about a different disease are not partial evidence - they are no
  evidence. A question about asthma, epilepsy or anaemia treatment is not partly
  answered by diabetes passages that happen to contain the word "treatment", and a
  verbatim quote from one of them is a grounded claim about the wrong subject.
- If the passages do not answer the question, set answer_supported to false and say
  what is missing. An honest refusal is a correct answer.
- Never give a dose for a specific described patient. Guideline level only.

Return ONLY a JSON object, no fences, no commentary:
{
  "question_topic": "the condition or medicine asked about, in two or three words",
  "passages_cover_topic": true | false,
  "answer_supported": true | false,
  "summary": "one or two sentences, the direct answer",
  "claims": [
    {"text": "the claim in your words",
     "chunk_id": "id of the passage it comes from",
     "excerpt": "verbatim sentence(s) from that passage, under 40 words",
     "strength": "strong" | "conditional" | null}
  ],
  "caveats": ["conditions or exceptions stated in the passages"],
  "missing": "what the corpus does not cover, or null"
}"""


@dataclass
class Answer:
    supported: bool
    summary: str
    topic: str = ""
    covers_topic: bool = True        # False -> R2, whatever the claims say
    claims: list[dict] = field(default_factory=list)
    caveats: list[str] = field(default_factory=list)
    missing: str | None = None
    unsupported: list[dict] = field(default_factory=list)   # dropped claims
    mode: str = "llm"

    @property
    def faithfulness(self) -> float:
        total = len(self.claims) + len(self.unsupported)
        return len(self.claims) / total if total else 1.0


def format_evidence(hits) -> str:
    blocks = []
    for h in hits:
        c = h.chunk
        pages = c.label_start if c.page_end == c.page_start else f"{c.label_start}-{c.label_end}"
        strength = f" | strength: {c.strength}" if c.strength else ""
        blocks.append(f"[{c.chunk_id}] {c.doc_title} | section: {c.section} | page: {pages}"
                      f"{strength} | similarity: {h.dense:.2f}\n{c.text}")
    return "\n\n---\n\n".join(blocks)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def verify(answer: Answer, hits) -> Answer:
    """Drop any claim whose excerpt is not actually in the chunk it cites."""
    by_id = {h.chunk.chunk_id: h.chunk for h in hits}
    kept, dropped = [], []

    for claim in answer.claims:
        chunk = by_id.get(claim.get("chunk_id", ""))
        excerpt = _norm(claim.get("excerpt", ""))
        stated = claim.get("strength")

        if chunk is None:
            why = "cites a chunk that was not retrieved"
        elif not excerpt:
            why = "no excerpt supplied"
        elif excerpt not in _norm(chunk.text):
            why = "excerpt not found verbatim in the cited chunk"
        elif stated and chunk.strength and stated.lower() != chunk.strength.lower():
            why = f"strength '{stated}' contradicts the chunk label '{chunk.strength}'"
        else:
            why = None

        if why:
            dropped.append({**claim, "why": why})
            continue

        claim.update(citation=chunk.cite(), page=chunk.label_start, section=chunk.section,
                     document=chunk.doc_title, restricted=chunk.restricted)
        if chunk.restricted:
            # NICE: short attributed excerpts only. Verification ran on the full
            # excerpt above, so the shortened one is still verbatim and traceable.
            words = claim["excerpt"].split()
            if len(words) > RESTRICTED_EXCERPT_WORDS:
                claim["excerpt"] = " ".join(words[:RESTRICTED_EXCERPT_WORDS]) + " [...]"
            claim["notice"] = chunk.attribution or chunk.licence
        kept.append(claim)

    answer.claims, answer.unsupported = kept, dropped
    if not kept and answer.supported:
        answer.supported = False
        answer.missing = ("Every claim failed verification against the retrieved "
                          "passages, so nothing is reported.")
    return answer


def extractive(hits) -> Answer:
    """No-LLM path: quote the top passages. Always available, always grounded."""
    claims = []
    for h in hits[:3]:
        c = h.chunk
        excerpt = " ".join(re.split(r"(?<=[.;])\s+", c.text.strip())[:2])[:400]
        if c.restricted:
            excerpt = " ".join(excerpt.split()[:RESTRICTED_EXCERPT_WORDS]) + " [...]"
        claims.append({"text": "Retrieved passage (no generation model configured).",
                       "chunk_id": c.chunk_id, "excerpt": excerpt, "strength": c.strength})
    return Answer(supported=bool(claims), mode="extractive", claims=claims,
                  summary="Extractive mode: the highest-scoring passages, verbatim.")


def active_provider() -> dict | None:
    """First provider in config.PROVIDERS whose key is in the environment."""
    return next((p for p in config.PROVIDERS if os.environ.get(p["env"])), None)


# A model name usually says which family it belongs to. That is enough to catch
# the one mistake that costs a demo: a global ANSWER_MODEL left pointing at the
# provider you were running yesterday.
_MODEL_FAMILY = {"anthropic": ("claude",), "gemini": ("gemini",),
                 "groq": ("llama", "mixtral", "gemma", "qwen", "kimi")}
_warned: set[str] = set()


def resolve_model(provider: dict) -> str:
    """The model this provider will actually be called with, checked out loud."""
    model = config.ANSWER_MODEL or provider["model"]
    families = _MODEL_FAMILY.get(provider["name"], ())
    if families and not any(f in model.lower() for f in families) and model not in _warned:
        _warned.add(model)
        print(f"[generate] WARNING: config.ANSWER_MODEL = {model!r} does not look like a "
              f"{provider['name']} model. That call will 404 and every answer will fall "
              f"back to extractive. Set ANSWER_MODEL = None to use "
              f"{provider['model']!r}.")
    return model


# Transient on the provider's side: the request was fine, the capacity was not.
# 429 is the free tier's rate limit, 503 is "this model is busy right now".
RETRY_CODES = {429, 500, 502, 503, 504}


def _post(url: str, headers: dict, payload: dict) -> dict:
    """POST with backoff on transient failures.

    Without this a single 503 during a 39-question evaluation silently drops
    that question to extractive, and the report reads as though the generation
    layer answered it. Free tiers return 429 and 503 often enough that "retry"
    is not an optimisation here, it is the difference between a measurement and
    a mixture.
    """
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(), method="POST",
        headers={"Content-Type": "application/json", **headers})

    last = ""
    for attempt in range(config.RETRY_ATTEMPTS):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                return json.loads(response.read().decode())
        except urllib.error.HTTPError as exc:
            # The status alone is nearly useless: 404 means "no such model" and
            # "no such endpoint" and reads identically. The body says which.
            last = f"HTTP {exc.code} from {url}\n  {exc.read().decode(errors='replace')[:400]}"
            if exc.code not in RETRY_CODES:
                raise RuntimeError(last) from None
        except (urllib.error.URLError, TimeoutError) as exc:
            last = f"{exc.__class__.__name__}: {exc}"

        if attempt + 1 < config.RETRY_ATTEMPTS:
            wait = config.RETRY_BASE_SECONDS * (2 ** attempt) + random.uniform(0, 0.5)
            print(f"[generate] transient failure, retry {attempt + 1}/"
                  f"{config.RETRY_ATTEMPTS - 1} in {wait:.1f}s")
            time.sleep(wait)

    raise RuntimeError(f"{last}\n  (gave up after {config.RETRY_ATTEMPTS} attempts)")


def _get(url: str, headers: dict) -> dict:
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:400]
        raise RuntimeError(f"HTTP {exc.code} from {url}\n  {detail}") from None


def call_model(provider: dict, question: str, hits, model=None) -> str:
    """One JSON contract, three providers. Returns the raw model text.

    Written against each provider's HTTP API with urllib rather than three
    SDKs: one dependency that must install cleanly on demo morning is better
    than three, and the request bodies are a dozen lines each.
    """
    model = model or resolve_model(provider)
    key = os.environ[provider["env"]]
    user = (f"Question: {question}\n\nEvidence passages:\n\n{format_evidence(hits)}\n\n"
            "Answer using only these passages, in the required JSON format.")

    if provider["name"] == "anthropic":
        data = _post(provider["url"],
                     {"x-api-key": key, "anthropic-version": "2023-06-01"},
                     {"model": model, "max_tokens": config.MAX_TOKENS,
                      "temperature": config.TEMPERATURE, "system": SYSTEM_PROMPT,
                      "messages": [{"role": "user", "content": user}]})
        return "".join(b.get("text", "") for b in data.get("content", [])).strip()

    # Gemini and Groq both expose an OpenAI-compatible chat completions endpoint.
    data = _post(provider["url"], {"Authorization": f"Bearer {key}"},
                 {"model": model, "max_tokens": config.MAX_TOKENS,
                  "temperature": config.TEMPERATURE,
                  "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                               {"role": "user", "content": user}]})
    return (data["choices"][0]["message"].get("content") or "").strip()


def generate(question: str, hits, model=None) -> Answer:
    provider = active_provider()
    if provider is None:
        return verify(extractive(hits), hits)

    model = model or resolve_model(provider)
    chunk_ids = [h.chunk.chunk_id for h in hits]
    cached = None
    cache_key = gen_cache.key(question, model, chunk_ids, SYSTEM_PROMPT)
    if gen_cache.enabled():
        cached = gen_cache.get(cache_key)

    if cached is not None:
        raw = cached
    else:
        try:
            raw = call_model(provider, question, hits, model)
        except Exception as exc:                  # network, auth, quota, timeout
            print(f"[generate] {provider['name']} failed ({exc.__class__.__name__}: {exc}) "
                  "- falling back to extractive so the demo stays alive")
            answer = verify(extractive(hits), hits)
            answer.mode = f"extractive (after {provider['name']} error)"
            return answer
        if gen_cache.enabled():
            gen_cache.put(cache_key, raw, question, model, chunk_ids)

    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
    # Smaller models often wrap the object in a sentence. Take the outermost
    # braces rather than failing the whole answer over a preamble.
    if not raw.startswith("{") and "{" in raw and "}" in raw:
        raw = raw[raw.index("{"):raw.rindex("}") + 1]

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return verify(Answer(False, "The model did not return valid JSON; nothing is "
                                    "reported.", mode="llm-parse-error"), hits)

    return verify(Answer(supported=bool(data.get("answer_supported")),
                         summary=data.get("summary", ""),
                         topic=data.get("question_topic", ""),
                         # absent field must not silently refuse everything
                         covers_topic=data.get("passages_cover_topic", True) is not False,
                         mode=f"llm:{provider['name']}",
                         claims=data.get("claims") or [],
                         caveats=data.get("caveats") or [],
                         missing=data.get("missing")), hits)


def probe() -> int:
    """Diagnose the generation provider before an evaluation run wastes an hour.

    Answers the three questions a 404 does not: is a key being read, does the
    endpoint exist, and is the configured model one this key can actually call.
    """
    provider = active_provider()
    if provider is None:
        print("No key found. Set one in .env - see .env.example.")
        print("Checked, in order: " + ", ".join(p["env"] for p in config.PROVIDERS))
        return 1

    key = os.environ[provider["env"]]
    model = resolve_model(provider)
    print(f"provider : {provider['name']}")
    print(f"key      : {provider['env']} = {key[:6]}...{key[-4:]} ({len(key)} chars)")
    print(f"model    : {model}")
    print(f"endpoint : {provider['url']}")

    if provider.get("models_url"):
        print("\nModels this key can call:")
        try:
            data = _get(provider["models_url"], {"Authorization": f"Bearer {key}"})
            names = sorted(m.get("id") or m.get("name", "") for m in data.get("data", []))
            for name in names:
                print(f"  {'->' if model in name else '  '} {name}")
            if not any(model in n for n in names):
                print(f"\n{model!r} is not in that list. Copy an id from above into "
                      "config.PROVIDERS, or set ANSWER_MODEL in config.py.")
        except Exception as exc:
            print(f"  could not list models: {exc}")

    print("\nTest call:")
    try:
        answer = call_model(provider, "Reply with the single word OK.",
                            hits=[], model=model)
        print(f"  OK - model replied: {answer[:60]!r}")
        return 0
    except Exception as exc:
        print(f"  FAILED: {exc}")
        return 1


if __name__ == "__main__":
    import sys

    sys.exit(probe())
