# CDS Lite — type 2 diabetes, WHO corpus

RAG over the WHO type 2 diabetes guidelines. Answers questions on diagnosis and
glycaemic management with a document, section and page citation, and refuses when
it should. Scope, sources and refusal tiers come from the Day-1 brief.

Two documents, two jobs: this one is what it is, how to run it and where
everything lives; `ARCHITECTURE.md` is the diagram, the five decisions and the
defect log. Read "Running it" below before the first run in a new folder.

## Beyond the brief

The brief asks for four layers, citations and a refusal path. These were built on
top of it, each because a specific failure happened first — the file named is the
evidence, not a summary of it.

| | Where |
|---|---|
| Unit normalisation, at ingestion and at query time; published pairs beat arithmetic | `src/units.py` · report §5, ΔP@5 = 0.040 |
| Citations checked rather than requested — every excerpt re-read, drops displayed | `src/generate.py::verify()` |
| Two out-of-scope gates, and the number that justifies the second: floor alone let **5 of 12** through, with the topic gate **0 of 12** | `src/safety.py` · `src/generate.py` |
| Gold labels are verbatim anchors, not chunk ids, so a stale label prints as a MISS instead of scoring wrong | `src/evaluate.py::resolve_gold()` |
| Per-class metrics against their own ceilings, never pooled | `eval/report.md` §1 |
| Retrieval ablation: dense / bm25 / hybrid / hybrid_union, per class | `python -m src.evaluate --ablate` |
| Two vector-store backends behind one interface, proven equal to 2.4e-07 | `src/vector_store.py` · `--compare-stores` |
| A generation cache the report admits to — replayed vs live counted in §3 | `src/gen_cache.py` |
| The citation opens the source PDF at that page, quote highlighted, licence-gated | `src/pageview.py` |
| Three diagnostics that split one number into its causes | `tools/` |
| Restricted-source handling enforced in code, not by memory | `sources.json` · `redistributable` |
| Cross-guideline disagreement reported separately, never averaged; scored as its own class | `Result.cross_source` · Q25–Q27 |
| Three fallbacks, each announcing itself: no key, no embedding model, stale tags | `generate.py` · `retrieve.py` |
| 50 wiring checks in 30 seconds, with no PDFs, no index and no API key | `tests/smoke_test.py` |
| Seven pages, and three screens deliberately absent — no patient record, no risk score, no dosing | `ui/pages.py` |

Weakest class, stated before anyone has to find it: `cross_source` at 20% of its
P@3 ceiling and `multi_doc` at 30%. Cross-encoder reranking is the first thing to
add, and it was scoped out rather than faked — the model is not cached offline,
and an uncached run reports the fusion order as if it had been reranked.

## Running it — every step here has cost a run at least once

### 1. Keys

`.env` is gitignored, so it does **not** travel with a zip or a clone. A new
folder needs a new one — this is the single most common way a run silently
degrades to extractive.

```bash
cp .env.example .env      # copy .env from the previous folder if you have one
```

Then check, before anything else:

```bash
python -m src.generate
```

It prints which key was found, which model is configured, the models that key
can actually call, and the result of one test call. If the test call fails,
nothing below is worth running.

Note: a model can appear in the list and still refuse the call — Google keeps
retired models listed but closed to new keys, and the error says which model to
use instead.

### 2. Index

`data/index/` is gitignored too, and it is deliberately not shipped: an index
built by an older chunker is worse than no index, because it looks like it
works.

```bash
python -m src.ingest --check     # verify the PDFs first
python -m src.ingest             # ~1 minute
```

Re-ingest after **any** change to `chunking.py`, `ingest.py` or the chunk-size
settings in `config.py`.

### 3. Evaluate

```bash
python -m src.evaluate --ablate
```

Read section 3 first. If it says answers fell back to extractive, stop — the
numbers are a mixture of two systems and the rest of the report is not
reportable.

Then read the two refusal rates **together**. A system that refuses everything
scores perfectly on one of them.

### 3a. Quota

Free tiers are small. Gemini allows 20 generation requests a day and the
evaluation set is 39 questions, so a full report does not fit in one day on that
key. Two ways through:

```bash
# put GROQ_API_KEY in .env and comment out GEMINI_API_KEY - Groq's free tier is
# larger. Then re-run; the report names whichever model produced the numbers.
python -m src.generate            # confirm which provider won
```

Responses are cached in `data/index/generation_cache.json` keyed on question,
model, chunk ids and prompt, so re-running an evaluation costs nothing. Inspect
it with `python -m src.gen_cache`. Force live calls with `CDS_NO_CACHE=1`.

Switching provider changes the cache key, so the first run on a new model is a
full-price run. Decide the model *before* the report, and demo on the same one.

### 4. Demo

```bash
streamlit run app.py
```

The sidebar names the active provider. If it says no key is set, the topic gate
is not running and out-of-domain refusal falls back to the similarity floor
alone — which does not separate on this corpus.

### Moving to a new folder

Copy these two across, or redo steps 1 and 2:

```
.env
data/index/
```

## Layout — the four layers from the brief, one file each

The brief asks for a four-layer architecture. Each layer is one module with one
job, and each can be run and scored without the others: ingestion has
`--check`, retrieval has `--ablate`, generation has the extractive fallback,
and safety has classes in the eval set that only it can pass.

```
cds-lite/
├── config.py            every tunable number, and nothing else
├── sources.json         corpus registry: licence, handling, section style
│
├── src/                 the system under evaluation. Imports nothing from ui/,
│   │                    so the evaluator never needs Streamlit installed.
│   ├── units.py         ingestion   mmol/L <-> mg/dL, % <-> mmol/mol
│   ├── chunking.py      ingestion   section-aware chunks + metadata
│   ├── ingest.py        ingestion   PDF check, then PDF -> chunks -> index
│   │
│   ├── vector_store.py  retrieval   the index: numpy or Chroma
│   ├── retrieve.py      retrieval   BM25 + dense + RRF + population filter
│   │
│   ├── generate.py      generation  grounding prompt, providers, verify()
│   ├── pageview.py      generation  opens the cited PDF page, licence-gated
│   │
│   ├── safety.py        safety      R1-R4 tiers, floor, confidence bands
│   │
│   ├── pipeline.py      ask() - the one entry point, and the layer order
│   └── evaluate.py      per-class metrics, ablation, floor calibration
│
├── app.py               UX: page assembly only, no logic
├── ui/
│   ├── theme.py         design tokens and the one stylesheet
│   ├── components.py    HTML fragments; pure functions, no Streamlit
│   ├── pages.py         the six pages behind the nav rail
│   └── examples.py      the Day-5 demo queries, grouped by case
│
├── tools/
│   ├── why_refused.py   splits an over-refusal into its four causes
│   ├── why_dropped.py   splits a dropped claim into its four causes
│   └── recut_bands.py   cuts CONFIDENCE_BANDS from the real distribution
│
├── tests/smoke_test.py  30s, no PDFs, no API key - proves the wiring
└── eval/eval_set.csv    39 labelled questions across 9 classes
```

`pipeline.ask()` is worth reading first: it is nine lines and it *is* the
architecture — classify, retrieve, floor, generate, verify, in that order, with
the reason each step sits where it does written next to it.

## The decisions, and where they are argued

Five choices carry this system: hybrid retrieval over dense, unit normalisation
at ingestion, safety before retrieval, citations checked rather than requested,
and the vector store as a swappable backend. Each one is argued in
`ARCHITECTURE.md` with the measurement that justifies it and the thing it cost.

They are written once, there, rather than summarised here as well. A decision
described in two files drifts, and the reader has no way to tell which version
is current.

## How the evaluation labels work

Gold labels live in `gold_anchor` — a short verbatim phrase from the passage
that should be retrieved, semicolon-separated for multi-document questions.
`resolve_gold()` matches each anchor against the index at the start of every
run and fills `gold_chunk_id` itself.

Anchors rather than ids because chunk ids are an artefact of one ingestion run.
Change the chunk size or fix a heading rule and `D2-c043` is a different
passage than it was yesterday, so a label pinned to an id rots silently and
every number computed from it is wrong in a way that looks fine. An anchor that
stops matching is printed as a MISS, which is the signal that a passage has
fallen out of the index — that is how the second-line recommendation was found
missing on Day 2.

Metrics are per question class, never pooled: a pooled average hides the class
you are weakest on, which is the one judges will probe. Writes `eval/report.md`
and `eval/report.json`.

## Tuning order (Day 2)

1. `CHUNK_TARGET_TOKENS` — 400–600 vs 700–900, re-ingest between runs.
2. `RETRIEVAL_MODE` — confirm hybrid beats dense on the near-miss class specifically.
3. `SIMILARITY_FLOOR` — set it just under your worst in-scope top-1 score, then
   check the out-of-domain questions still refuse. This one number trades false
   answers against over-refusals; report both.
4. `TOP_K` — more context is not better. Every extra chunk is one more thing to
   misattribute.

## Switching the vector store

`VECTOR_STORE` in `config.py` selects `numpy` (an array beside the chunks) or
`chroma` (a persistent collection). Everything above the store reads the same
thing — a cosine score per chunk, in chunk order — so fusion, the population
filter, the floor and the bands are untouched by the choice. The argument for
having two, and the measurement that makes the swap safe, are decision 5 in
`ARCHITECTURE.md`.

```bash
python -m src.ingest --compare-stores   # builds both, prints the worst delta
python -m src.ingest --store chroma     # then flip VECTOR_STORE in config.py
```

## Licensing — three documents, two regimes

D1 and D2 (WHO, CC BY-NC-SA 3.0 IGO) can be redistributed. Attribution travels in
every chunk's metadata and shows in the evidence panel.

D3 (NICE NG28) is approved for indexing but **not** redistributable, and the code
enforces that rather than trusting anyone to remember. `redistributable: false` in
`sources.json` sets `restricted: true` on every D3 chunk; restricted excerpts are
capped at 25 words and always carry the NICE notice, in the UI, the CLI and the
extractive fallback alike; `.gitignore` keeps `data/raw/` and `data/index/` out of
the repo, because committing either would republish NICE content; and ingestion
prints a restricted-source banner so nobody indexes D3 without seeing the terms.

## Cross-source disagreement

With NICE indexed the corpus disagrees with itself on the record: WHO 2018 puts
sulfonylurea second-line and prefers human insulin, written for low-resource
settings; NICE offers SGLT2 inhibitors alongside metformin where cardiovascular
risk is high. Both current, both official.

`Result.cross_source` fires when the evidence spans more than one guideline, and
the UI banners it. Each position is reported separately with its own strength
label and setting — never averaged, never one correcting the other.
`eval/eval_set.csv` has a `cross_source` class (Q25–Q27), so it is scored and not
just demoed.

Prototype for hackathon evaluation. Guideline-grounded, not diagnostic.
Supports — never replaces — clinical judgement.
