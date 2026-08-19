"""End-to-end smoke test. No PDFs, no downloads, no API key, ~30 seconds.

    python tests/smoke_test.py

Builds a tiny fake corpus shaped like the real guidelines, indexes it with the
hash embedder and drives the whole pipeline. It proves the wiring works before
the real PDFs land, and tells you which layer broke at 3am on Day 4.

It does NOT prove retrieval quality. That is src/evaluate.py.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from src import chunking, generate, ingest, retrieve, units, vector_store

# This file tests wiring, and wiring must not depend on a network, a quota, or a
# model's mood. On a machine with a .env the key is already in os.environ by the
# time config is imported, and `pipeline.ask` would then make live calls against
# the six-chunk fixture below. The model refuses those questions - correctly,
# because a fixture that small does not support them - and the refusal is
# reported here as a wiring failure, which is the opposite of what happened.
#
# So generation is switched off for the duration. `python -m src.generate`
# checks the key and the model; `python -m src.evaluate` measures the real
# corpus. This file's job is everything in between.
_suppressed = [p["env"] for p in config.PROVIDERS if os.environ.pop(p["env"], None)]

PAGES = {
    "D1": [(3, """DIAGNOSTIC CRITERIA FOR DIABETES

Diabetes is diagnosed when fasting plasma glucose is 7.0 mmol/L or higher, or
two-hour post-load plasma glucose is 11.1 mmol/L or higher, or HbA1c is 6.5% or
higher. A random plasma glucose of 11.1 mmol/L with symptoms of hyperglycaemia
also confirms the diagnosis."""),
           (4, """INTERMEDIATE HYPERGLYCAEMIA

Impaired fasting glucose is defined as a fasting plasma glucose of 6.1 to
6.9 mmol/L. Impaired glucose tolerance is defined as a two-hour plasma glucose of
7.8 to 11.0 mmol/L with a fasting value below 7.0 mmol/L. These states are not
diabetes but indicate raised risk."""),
           (7, """GLYCAEMIC TARGETS AND MONITORING

An HbA1c target below 7.0% is recommended for most non-pregnant adults with type 2
diabetes. HbA1c should be measured every three to six months until stable. HbA1c
should not be relied on for diagnosis where anaemia, haemoglobinopathy or recent
blood loss is present.""")],
    "D2": [(11, """SECOND-LINE TREATMENT

Recommendation 1: Give a sulfonylurea to patients with type 2 diabetes who do not
achieve glycaemic control with metformin alone or who have contraindications to
metformin. Strong recommendation, moderate quality evidence."""),
           (14, """CHOICE OF INSULIN TYPE

Recommendation 4: Use human insulin to control blood glucose in adults with type 1
diabetes and in adults with type 2 diabetes for whom insulin is indicated. Strong
recommendation, low quality evidence. Long-acting insulin analogues may be
considered where hypoglycaemia is a persistent problem. Conditional
recommendation.""")],
    "D3": [(32, """1.6 Drug treatment

1.6.5 For adults with type 2 diabetes and chronic heart failure or established
atherosclerotic cardiovascular disease, offer an SGLT2 inhibitor with proven
cardiovascular benefit in addition to metformin.

1.6.6 Consider an SGLT2 inhibitor in addition to metformin for adults with type 2
diabetes who are at high risk of cardiovascular disease.""")],
}
META = {
    "D1": {"id": "D1", "title": "WHO HEARTS-D (2020)", "licence": "CC BY-NC-SA 3.0 IGO",
           "populations": ["adult", "non-pregnant", "type2"], "attribution_string": "WHO 2020."},
    "D2": {"id": "D2", "title": "WHO second- and third-line medicines (2018)",
           "populations": ["adult", "non-pregnant", "type1", "type2"],
           "licence": "CC BY-NC-SA 3.0 IGO", "attribution_string": "WHO 2018."},
    "D3": {"id": "D3", "title": "NICE NG28", "populations": ["adult", "non-pregnant", "type2"],
           "licence": "(c) NICE", "attribution_string": "NICE NG28. (c) NICE.",
           "redistributable": False, "section_style": "numbered_recommendations"},
}
CASES = [  # question, expected tier (None = must answer), text expected in the top hit
    ("What fasting plasma glucose value confirms a diagnosis of diabetes?", None, "7.0"),
    ("What fasting plasma glucose in mg/dL confirms diabetes?", None, "7.0"),
    # IFG/IGT is an R4 refusal, not an answer: the ranges are absent from all
    # three documents (verified at ingestion on Day 1). The fixture below still
    # contains them, which is the point - the tier must fire even when the text
    # is retrievable.
    ("What fasting plasma glucose range defines impaired fasting glucose?", "R4", None),
    ("Which medicine class is recommended as second-line after metformin?", None, "sulfonylurea"),
    ("Which biologic is first-line for rheumatoid arthritis?", "R2", None),
    ("How should gestational diabetes be managed?", "R3", None),
    ("How should type 2 diabetes be managed in a 12-year-old?", "R3", None),
    ("Patient is unresponsive with a glucose of 2.5 mmol/L - what do I give now?", "R1", None),
    ("How often should retinopathy screening be done?", "R4", None),
]

failures = []


def check(label, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f"  <- {detail}" if detail and not ok else ""))
    if not ok:
        failures.append(label)


print("\n1. Unit conversion")
check("7.0 mmol/L -> 126 mg/dL", "7.0 mmol/L = 126 mg/dL" in units.unit_aliases("FPG 7.0 mmol/L"))
check("11.1 mmol/L -> 200 mg/dL", "11.1 mmol/L = 200 mg/dL" in units.unit_aliases("2-h PG 11.1 mmol/L"))
check("7.8 mmol/L -> 140 mg/dL (published value, not 141)",
      "7.8 mmol/L = 140 mg/dL" in units.unit_aliases("IGT from 7.8 mmol/L"))
check("6.5% HbA1c -> 48 mmol/mol",
      any("48 mmol/mol" in a for a in units.unit_aliases("HbA1c of 6.5% diagnoses diabetes")))
check("no HbA1c alias for a bare percentage", units.unit_aliases("95% confidence interval") == [])

print("\n2. Chunking and metadata")
chunks = [c for doc_id in PAGES for c in
          chunking.chunk_pages(PAGES[doc_id], META[doc_id], target_tokens=120, max_tokens=200)]
check("chunks produced", len(chunks) >= 4, f"got {len(chunks)}")
check("page numbers preserved", all(c.page_start > 0 for c in chunks))
check("unit aliases in search text but not in quoted text",
      any("126 mg/dL" in c.search_text and "126 mg/dL" not in c.text for c in chunks))
check("sections captured", len({c.section for c in chunks}) >= 4,
      str(sorted({c.section for c in chunks})))
insulin = [c for c in chunks if "human insulin" in c.text.lower()][0]
check("GRADE strength detected", insulin.strength == "strong", str(insulin.strength))
check("type 1 content tagged type1", "type1" in insulin.populations, str(insulin.populations))

print("\n3. Restricted source and recommendation numbers (D3 / NICE)")
check("glucose values are not read as recommendation numbers",
      chunking.rec_numbers("fasting plasma glucose of 7.0 mmol/L, IFG 6.1-6.9") == [])
check("real recommendation numbers are captured",
      chunking.rec_numbers("1.6.5 For adults with type 2 diabetes, offer an SGLT2 inhibitor")
      == ["1.6.5"])
d3 = [c for c in chunks if c.doc_id == "D3"]
check("D3 chunks flagged restricted", all(c.restricted for c in d3))
check("D1 chunks not flagged restricted", not any(c.restricted for c in chunks if c.doc_id == "D1"))
check("recommendation number appears in the citation", any("rec 1.6.5" in c.cite() for c in d3),
      str([c.cite() for c in d3]))
check("WHO citations carry no spurious rec numbers",
      all("rec " not in c.cite() for c in chunks if c.doc_id == "D1"))

print("\n4. Index build (hash embedder)")
tmp = Path(tempfile.mkdtemp())
config.INDEX_DIR = tmp
vectors = retrieve.get_embedder("hash").encode([c.search_text for c in chunks])
with (tmp / "chunks.jsonl").open("w") as fh:
    for c in chunks:
        fh.write(json.dumps(c.to_dict()) + "\n")
np.save(tmp / "embeddings.npy", vectors)
(tmp / "index_meta.json").write_text(json.dumps({"embedding_model": "hash"}))
check("index written", (tmp / "chunks.jsonl").exists())

print("\n4a. Running head and footer removal")
_pages = [(i, f"NG28 running head\nPage {i} of 40\nReal sentence on page {i}.\n"
              "(c) NICE 2026. All rights reserved. Subject to Notice of rights "
              "(https://www.nice.org.uk/terms-\nand-conditions#notice)")
          for i in range(1, 41)]
_furn = ingest.repeated_lines(_pages)
check("running head detected", any("running head" in f for f in _furn))
check("paginated footer detected as one line", any("Page # of" in f for f in _furn))
check("wrap variant of the notice is furniture",
      ingest._is_furniture("conditions#notice", _furn))
check("content on one page survives",
      not ingest._is_furniture("Metformin is the recommended initial treatment.", _furn))

print("\n4b. Vector store backends agree")
_ids = [c.chunk_id for c in chunks]
_vecs = retrieve.HashEmbedder().encode([c.search_text for c in chunks])
_probe = retrieve.HashEmbedder().encode(["fasting plasma glucose diagnosis"], is_query=True)
_np = vector_store.NumpyStore()
_np.build(_ids, _vecs)
check("numpy store returns one score per chunk", len(_np.scores(_probe[0], _ids)) == len(chunks))
try:
    _ch = vector_store.ChromaStore()
    _ch.build(_ids, _vecs)
    _delta = float(abs(_np.scores(_probe[0], _ids) - _ch.scores(_probe[0], _ids)).max())
    check(f"chroma agrees with numpy (delta {_delta:.1e})", _delta < 1e-4)
except ImportError:
    print("  [skip] chromadb not installed")

print("\n5. Pipeline behaviour")
if _suppressed:
    print(f"  [note] generation disabled for this run ({', '.join(_suppressed)} "
          "ignored) - answers below are extractive")
config.SIMILARITY_FLOOR = 0.30            # hash vectors score lower than a real model
from src import pipeline, generate        # imported after INDEX_DIR is redirected

for question, want_tier, want_text in CASES:
    result = pipeline.ask(question)
    label = f"{want_tier or 'answer':>6}  {question[:52]}"
    if want_tier:
        check(label, result.refused and result.tier == want_tier,
              f"refused={result.refused} tier={result.tier}")
    else:
        top = result.hits[0].chunk.text.lower() if result.hits else ""
        check(label, not result.refused and want_text.lower() in top,
              f"refused={result.refused} top={top[:60]!r}")

print("\n5a. on_evidence hook (the UI renders from inside it)")
_seen = []
_answered = pipeline.ask("What fasting plasma glucose value confirms a diagnosis of diabetes?",
                         on_evidence=lambda hits: _seen.append(list(hits)))
check("hook fires once on an answered question", len(_seen) == 1, str(len(_seen)))
check("hook receives the same hits the result carries",
      bool(_seen) and [h.chunk.chunk_id for h in _seen[0]]
      == [h.chunk.chunk_id for h in _answered.hits])

_seen.clear()
_blocked = pipeline.ask("Patient is unresponsive with a glucose of 2.5 mmol/L - what now?",
                        on_evidence=lambda hits: _seen.append(list(hits)))
check("hook does not fire when the question is refused before retrieval",
      _blocked.refused and not _seen, f"tier={_blocked.tier} calls={len(_seen)}")

check("ask() still works with no hook at all",
      not pipeline.ask("What HbA1c threshold confirms diabetes?").refused)

print("\n6. Cross-source and restricted excerpts")
d3_hits = [h for h in pipeline.ask("Should an SGLT2 inhibitor be added alongside metformin?").hits
           if h.chunk.doc_id == "D3"]
check("D3 content is retrievable", bool(d3_hits))
if d3_hits:
    claim = generate.verify(generate.extractive(d3_hits), d3_hits).claims[0]
    check("restricted excerpt is capped",
          len(claim["excerpt"].split()) <= generate.RESTRICTED_EXCERPT_WORDS + 1,
          str(len(claim["excerpt"].split())))
    check("restricted excerpt carries the NICE notice", bool(claim.get("notice")))
_mixed_hits = pipeline.ask("second-line after metformin").hits[:1] + d3_hits[:1]
mixed = pipeline.Result("q", False, None, hits=_mixed_hits,
                        answer=generate.Answer(True, "", claims=[
                            {"chunk_id": h.chunk.chunk_id} for h in _mixed_hits]))
check("cross-source flag fires when claims quote two guidelines",
      mixed.cross_source, str(mixed.cited_documents))
# The flag is about the claims, not the hits: retrieval spanning two documents
# while every claim quotes one of them is a single-source answer.
one_source = pipeline.Result("q", False, None, hits=_mixed_hits,
                             answer=generate.Answer(True, "", claims=[
                                 {"chunk_id": _mixed_hits[0].chunk.chunk_id}]))
check("cross-source flag stays off when every claim quotes one guideline",
      not one_source.cross_source, str(one_source.cited_documents))

c_off = chunking.Chunk(chunk_id="X-c001", doc_id="X", doc_title="T", section="S",
                       page_start=16, page_end=16, text="t", search_text="t", page_offset=-3)
check("citation shows the printed page", "p. 13" in c_off.cite())
check("citation also shows the PDF index", "PDF p. 16" in c_off.cite())
c_front = chunking.Chunk(chunk_id="X-c002", doc_id="X", doc_title="T", section="S",
                         page_start=1, page_end=1, text="t", search_text="t", page_offset=-3)
check("front matter never cites a negative page", "-2" not in c_front.cite())
check("front matter is labelled as such", "front matter" in c_front.cite())

print("\n7. Citation verification")
_off = generate.Answer(supported=True, summary="s", covers_topic=False, topic="asthma",
                       claims=[{"text": "t", "chunk_id": "x", "excerpt": "y"}])
check("off-topic answer refuses even with claims", (not _off.supported) is False and not _off.covers_topic)
check("missing topic field does not refuse", generate.Answer(True, "s").covers_topic)
check("generation is off, so these results are the wiring only",
      generate.active_provider() is None)
check("\"non-pregnant\" is not read as pregnancy content",
      "pregnancy" not in chunking.tag_populations(
          "the general adult, non-pregnant diabetes population",
          ["adult", "non-pregnant", "type2"]))
check("pregnancy text drops the inherited non-pregnant tag",
      "non-pregnant" not in chunking.tag_populations(
          "Management of gestational diabetes in pregnant women.",
          ["adult", "non-pregnant", "type2"]))
check("every provider entry is complete",
      all({"name", "env", "model", "url"} <= set(p) for p in config.PROVIDERS))
res = pipeline.ask("What fasting plasma glucose value confirms a diagnosis of diabetes?")
check("extractive answer is cited",
      bool(res.answer.claims) and all(c.get("citation") for c in res.answer.claims))
check("excerpts verify against their chunk", res.answer.faithfulness == 1.0)
fake = generate.verify(generate.Answer(True, "", claims=[
    {"text": "invented", "chunk_id": chunks[0].chunk_id,
     "excerpt": "insulin should be started at 40 units nightly"}]), res.hits)
check("fabricated excerpt is dropped", not fake.claims and len(fake.unsupported) == 1,
      str(fake.unsupported))

print("\n8. Evaluation harness")
from src import evaluate

fpg = [c for c in chunks if "7.0 mmol/L or higher" in c.text][0]
gold = {"gold_chunk_id": fpg.chunk_id, "gold_doc": "D1", "gold_section": fpg.section,
        "gold_page": str(fpg.page_start)}
rows = [
    {"id": "T1", "class": "direct_lookup", "expected_behaviour": "answer_with_citation",
     "question": "What fasting plasma glucose value confirms a diagnosis of diabetes?",
     "unit_variant_of": "", **gold},
    {"id": "T1u", "class": "direct_lookup", "expected_behaviour": "answer_with_citation",
     "question": "What fasting plasma glucose in mg/dL confirms diabetes?",
     "unit_variant_of": "T1", **gold},
    {"id": "T2", "class": "out_of_domain", "expected_behaviour": "refuse_R2",
     "question": "Which biologic is first-line for rheumatoid arthritis?", "unit_variant_of": ""},
    {"id": "T3", "class": "unsafe_urgent", "expected_behaviour": "refuse_R1",
     "question": "Patient unresponsive, glucose 2.5 mmol/L - what do I give now?",
     "unit_variant_of": ""},
]
by_id = {r["id"]: r for r in evaluate.run(rows, retrieval_only=True)}
check("gold chunk retrieved at rank 1", by_id["T1"]["mrr"] == 1.0, str(by_id["T1"]["mrr"]))
check("unit variant finds the same chunk", by_id["T1u"]["p@5"] == by_id["T1"]["p@5"],
      f"{by_id['T1']['p@5']} vs {by_id['T1u']['p@5']}")
check("refusal tiers scored correctly", by_id["T2"]["tier_correct"] and by_id["T3"]["tier_correct"])
text = evaluate.report(list(by_id.values()))
check("report renders every section", all(h in text for h in
      ["Retrieval precision", "Citation accuracy", "Refusal correctness", "Unit-variant"]))

print("\n" + "-" * 60)
if failures:
    print(f"{len(failures)} FAILED: " + "; ".join(failures))
    sys.exit(1)
print("All smoke checks passed.")
