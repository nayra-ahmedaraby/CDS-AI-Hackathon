"""Every tunable number in the system. No magic numbers anywhere else."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# A .env file next to this one, if there is one. Keys live in a file the team
# can share the shape of and .gitignore keeps out, rather than in a shell
# variable each person has to set on their own machine and re-set after a
# reboot. Environment variables still win, so CI and a one-off `set KEY=...`
# both override the file.
try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env", override=False)
except ImportError:
    env_file = ROOT / ".env"
    if env_file.exists():                       # tiny parser, no dependency
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))
RAW_DIR = ROOT / "data" / "raw"
INDEX_DIR = ROOT / "data" / "index"
SOURCES_JSON = ROOT / "sources.json"
EVAL_SET = ROOT / "eval" / "eval_set.csv"

# --- chunking
CHUNK_TARGET_TOKENS = 500      # 400-600 band from the brief
CHUNK_MAX_TOKENS = 700
CHUNK_OVERLAP_TOKENS = 80      # keeps a threshold with its table caption

# --- retrieval
# numpy | chroma - see src/vector_store.py. Both must produce the same scores;
# `python -m src.ingest --compare-stores` proves it before you trust either.
VECTOR_STORE = "numpy"

EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
RETRIEVAL_MODE = "hybrid"      # dense | bm25 | hybrid | hybrid_union | hybrid_rerank
TOP_K = 5
# 10, not the paper's 60: swept on Day 3 over the 239-chunk pre-cleanup index;
# re-run `--sweep-rrf` after any ingestion change. At that size the 60 curve is flat
# enough that a passage ranked first by dense and nowhere by BM25 loses to one
# both rank mid-table, which is exactly the cross-guideline comparison case.
# 10 recovered cross_source (0.00 -> 0.17 R@5) and cost direct_lookup 0.03.
RRF_K = 10
CANDIDATE_POOL = 30            # fused/reranked before the top-k cut

# --- safety
# Best dense score. Below this we refuse (R2) instead of guessing.
# Calibrate on Day 4: set just under your worst in-scope score.
# Deliberately below the separating value --calibrate-floor suggests (0.685).
# That value sits 0.02 under the worst in-scope question in the eval set, so it
# fits this set and will over-refuse on the first phrasing not in it. The floor
# is the coarse pre-filter; the topic gate in generate.py does the semantic work.
SIMILARITY_FLOOR = 0.60
CONFIDENCE_BANDS = [("High", 0.80), ("Medium", 0.60)]

# The hash fallback embedder lives on a different scale entirely - its cosines
# sit far below bge's. Applying the calibrated floor to it refuses every
# question, which turns the "a failed download is an inconvenience, not a dead
# demo" fallback into a dead demo. Its numbers are not reportable either way.
# 0.35 is the pre-calibration value, which suits the fallback's score scale.
SIMILARITY_FLOOR_FALLBACK = 0.35

# --- generation
# Generation providers, tried in order. The first one whose API key is set in
# the environment wins; with none set the system runs extractive.
#
# Every provider below speaks the same JSON contract, so swapping one changes
# the answer text and nothing about grounding: verify() still re-reads every
# excerpt against its chunk, and the topic gate still runs. Swap the provider,
# re-run `python -m src.evaluate --ablate`, and report which one produced the
# numbers - a smaller model usually holds the JSON format less reliably, and
# that shows up in the report rather than in a guess.
PROVIDERS = [
    {"name": "anthropic", "env": "ANTHROPIC_API_KEY", "model": "claude-sonnet-4-5",
     "url": "https://api.anthropic.com/v1/messages"},
    # gemini-2.5-flash is still listed by the models endpoint but closed to new
    # keys - it returns 404 with the replacement named in the body. Listed does
    # not mean callable; `python -m src.generate` is what settles it.
    # gemini-3.5-flash-lite is the model that produced eval/report.md and every
    # entry in the generation cache. Keep them the same string: the cache key
    # includes the model name, so renaming this invalidates all 33 cached
    # responses and the report stops describing the system being demonstrated.
    {"name": "gemini", "env": "GEMINI_API_KEY", "model": "gemini-3.5-flash-lite",
     "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
     "models_url": "https://generativelanguage.googleapis.com/v1beta/openai/models"},
    {"name": "groq", "env": "GROQ_API_KEY", "model": "llama-3.3-70b-versatile",
     "url": "https://api.groq.com/openai/v1/chat/completions",
     "models_url": "https://api.groq.com/openai/v1/models"},
]
# A global override, applied to WHICHEVER provider is active. That is the trap:
# a model name from one provider sent to another is a 404, which is not a retry
# code, so generation raises, the pipeline falls back to extractive, and the
# demo answers questions with raw passages while looking like it worked. Leave
# this None and let each provider name its own model above. Set it only to pin
# a specific model on the provider you are actually running, and re-run
# `python -m src.generate` immediately afterwards.
ANSWER_MODEL = None

# Free tiers throttle. 4 attempts at 2s, 4s, 8s covers a normal spike without
# turning a failed run into a long one.
RETRY_ATTEMPTS = 4
RETRY_BASE_SECONDS = 2.0
# 1200 tokens of claims at ~40 words each is far more than any answer needs and
# it is what a live demo waits on. Generation dominates latency; retrieval is
# milliseconds. Raise it only if answers start getting truncated.
MAX_TOKENS = 900
TEMPERATURE = 0.0

# The corpus covers these populations. Anything else is an R3 refusal.
#
# These two are read together by retrieve.search and they are not symmetrical.
# An overlap test alone passes everything: every chunk in the corpus carries
# "adult", so `set(chunk.populations) & IN_SCOPE_POPULATIONS` is non-empty for
# all 230 of them and the filter never removes anything. The R3 guarantee was
# resting entirely on the regex in safety.classify.
#
# So the gate is: the chunk must be about type 2, and must not be tagged with a
# population the corpus is not written for. Chunks tagged type1 *and* type2 stay
# - that is WHO 2018's insulin-type section, which is the answer to a legitimate
# type 2 question and must not be filtered out.
# Measured before it was adopted, and the first version of it was wrong. Also
# excluding every chunk tagged "pregnancy" removed D1-c011 - the Table 3
# diagnostic criteria - because that table names pregnancy as an exclusion in
# its own footnotes. A chunk that mentions a population is not a chunk written
# for it. That one exclusion took out the gold passage for 13 of the 39
# evaluation questions, the fasting-glucose demo query among them.
#
# So the gate is positive and nothing else: the chunk must be about type 2.
# That drops the 12 type-1-only chunks and the 7 pregnancy/paediatric-only ones,
# which is the R3 guarantee, and keeps every chunk that merely refers to them.
IN_SCOPE_POPULATIONS = {"adult", "non-pregnant", "type2"}
REQUIRED_POPULATION = "type2"

# Revision of chunking.tag_populations. The filter above is only applied to an
# index built at this revision - see retrieve.Retriever._population_mask. Run
# `python -m src.ingest` after changing the tagging rules, or the filter turns
# itself off and says so rather than filtering on tags it cannot trust.
POPULATION_TAGGING_REVISION = 2
