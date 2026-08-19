# Architecture

One entry point, four layers, every boundary testable on its own.

```
question
   │
   ▼
┌─────────────────────────────────────────────────────────────┐
│  SAFETY (pre-retrieval)                    src/safety.py    │
│  R1 unsafe/urgent · R3 population · R4 out of frozen scope  │
│  Runs before the index is touched. The corpus does contain  │
│  hypoglycaemia guidance and R1 refuses anyway.              │
└─────────────────────────────────────────────────────────────┘
   │ in scope
   ▼
┌─────────────────────────────────────────────────────────────┐
│  RETRIEVAL                                src/retrieve.py   │
│                                                             │
│   query ──► unit normalisation (mmol/L ⇄ mg/dL)             │
│              │                                              │
│      ┌───────┴────────┐                                     │
│      ▼                ▼                                     │
│    dense            BM25            vector_store.py         │
│  (bge-small)      (in-process)      numpy | chroma          │
│      └───────┬────────┘                                     │
│              ▼                                              │
│      reciprocal rank fusion (RRF_K = 10)                    │
│              ▼                                              │
│      population filter ──► top-k                            │
└─────────────────────────────────────────────────────────────┘
   │ hits, with scores
   ▼
┌─────────────────────────────────────────────────────────────┐
│  SAFETY (post-retrieval)                                    │
│  R2 gate 1: similarity floor - cheap, and provably weak     │
└─────────────────────────────────────────────────────────────┘
   │ cleared
   ▼
┌─────────────────────────────────────────────────────────────┐
│  GENERATION                              src/generate.py    │
│  anthropic | gemini | groq | extractive fallback            │
│                                                             │
│  model returns CLAIMS, not prose:                           │
│    { chunk_id, excerpt (verbatim), strength, text }          │
│                                                             │
│  R2 gate 2: passages_cover_topic - the semantic judgement    │
│  a cosine cannot make                                       │
└─────────────────────────────────────────────────────────────┘
   │
   ▼
┌─────────────────────────────────────────────────────────────┐
│  VERIFICATION                            generate.verify()  │
│  every excerpt re-read against the chunk it cites           │
│  not found → dropped, and shown as dropped                  │
│  GRADE strength contradicts the chunk label → dropped       │
└─────────────────────────────────────────────────────────────┘
   │
   ▼
answer + citations (document · section · rec no. · printed page)
```

`ask()` takes an optional `on_evidence` callback, called the moment retrieval
returns and before generation starts. "Evidence first, answer second" is then a
property of the pipeline rather than a claim about the layout: the UI renders
the passages from inside that callback, so they are on screen while the model is
still being called. The callback cannot change the result - its return value is
ignored.

Ingestion runs once, ahead of all of this:

```
PDF ──► PyMuPDF text + bookmarks + page-label offset
     ──► strip running heads and footers (frequency, not patterns)
     ──► section-aware chunking (headings detected mid-paragraph)
     ──► metadata: population · GRADE strength · rec numbers · licence
     ──► skip administrative sections
     ──► embed ──► vector store
```

## The five decisions worth defending

**1. Safety runs before retrieval, except where it can't.**
R1, R3 and R4 are properties of the question and are decided before the index
is touched. Only R2 — "is there evidence for this?" — is a fact about the
scores, so it is the only tier decided afterwards.

**2. Hybrid retrieval, because the content is numeric.**
"7.0", "126", "6.1–6.9" embed weakly against prose and those values are what
the near-miss questions turn on. BM25 matches them exactly, dense catches the
paraphrase, RRF takes both. Measured: R@5 0.56 dense → 0.74 hybrid.

**3. Citations are checked, not requested.**
A prompt that asks for honesty produces claims that look honest. `verify()`
re-reads every excerpt against the chunk it cites and drops what is not there.
Measured: the citation renders the chunk it quotes 100% of the time, because
the fields are copied from the chunk rather than written by the model.

**4. The out-of-domain gate is semantic, not numeric.**
We built the similarity floor first, then measured its limit. The in-scope and
out-of-scope score ranges overlap, so no single threshold separates them — and
the cost of that is a number, not an opinion: with the floor as the only
out-of-scope gate, **5 of 12** negatives were answered anyway (rheumatoid
arthritis, pneumonia, asthma, anaemia, epilepsy). With the topic gate in
generation also running, **0 of 12**.

So the floor stayed as a cheap pre-filter and the decision moved to a layer that
can judge meaning: the model is asked, before it writes a single claim, whether
the passages are about the thing asked. Reproduce both numbers with
`python -m src.evaluate --retrieval-only` and `python -m src.evaluate`.

**5. The vector store is a backend.**
numpy for 230 chunks, Chroma for persistence and scale. `--compare-stores`
proves they agree to 2.4e-07 before either is trusted, so the choice never
silently moves a number in the evaluation report.

## Where the failures were, and how they were found

Every defect below was invisible to the metrics. The metrics said the system
was fine; reading the data said otherwise.

| # | Defect | Found by |
|---|---|---|
| 1 | The second-line recommendation was never indexed — its section was misread as "2.6 Funding" and skipped | a gold label that stopped resolving |
| 2 | Section numbers and effect sizes printed as recommendation numbers | reading citations by hand |
| 3 | Every WHO 2018 page cited 3 pages off — the PDF index is not the printed number | opening the PDF at the cited page |
| 4 | Overlap text attributed to the wrong page | auditing chunk text against its own pages |
| 5 | The calibrated floor would have killed the offline fallback demo | running the fallback |
| 6 | Negative page numbers on front matter | looking at the screen |
| 7 | "non-pregnant" read as pregnancy content, feeding the R3 filter its opposite | reading the metadata in the evidence panel |
| 8 | 7% of NICE text was a repeated copyright footer inside the chunk bodies | counting line frequency |

The evaluation harness is what makes this reportable rather than anecdotal:
gold labels are anchored to sentences the guideline actually prints, not to
chunk ids, so a passage falling out of the index announces itself instead of
quietly scoring zero.
