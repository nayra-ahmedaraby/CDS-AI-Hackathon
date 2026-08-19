"""Day 4: the numbers.

    python -m src.evaluate --retrieval-only    # no LLM calls, seconds
    python -m src.evaluate                     # full report
    python -m src.evaluate --ablate            # dense / bm25 / hybrid / +rerank

Reads eval/eval_set.csv. Fill gold_chunk_id (semicolon-separated for multi-doc
questions) before running: labelling first is what makes this a measurement
rather than a demo.

Metrics are reported per question class, never pooled. A pooled average hides
the class you are weakest on, which is the one judges will probe.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict

import config
from . import gen_cache, generate, pipeline, safety


def load_rows() -> list[dict]:
    with config.EVAL_SET.open() as fh:
        return [r for r in csv.DictReader(fh) if r.get("question", "").strip()]


def _norm(text: str) -> str:
    return " ".join(text.split()).lower()


def resolve_gold(rows, chunks) -> None:
    """Turn gold_anchor text into chunk ids against the current index.

    Chunk ids are an artefact of one ingestion run: change the chunk size, fix
    a heading rule, skip a section, and D2-c043 is a different passage than it
    was yesterday. A label pinned to an id silently rots. A label pinned to a
    sentence the guideline actually prints does not, so the anchor is the
    label and the id is resolved fresh on every run.

    Writes gold_chunk_id in place. An anchor that matches nothing is printed,
    never silently dropped: that means either the anchor is stale or the
    passage fell out of the index, and both are findings.
    """
    body = [(c.chunk_id, _norm(c.text)) for c in chunks]
    misses = []
    for row in rows:
        if (row.get("gold_chunk_id") or "").strip():
            continue                                  # explicit id wins
        found: list[str] = []
        for anchor in (row.get("gold_anchor") or "").split(";"):
            anchor = _norm(anchor)
            if not anchor:
                continue
            hits = [cid for cid, text in body if anchor in text]
            if not hits:
                misses.append((row["id"], anchor))
            found += [h for h in hits if h not in found]
        row["gold_chunk_id"] = ";".join(found)

    labelled = sum(1 for r in rows if (r.get("gold_chunk_id") or "").strip())
    print(f"[gold] {labelled}/{len(rows)} questions labelled "
          f"({len(rows) - labelled} are negatives with no gold passage)")
    for qid, anchor in misses:
        print(f"[gold] MISS {qid}: no chunk contains {anchor[:60]!r}")
    if misses:
        print("[gold] an anchor that matches nothing means the passage is not in the "
              "index. Check ingestion before trusting the numbers below.")


def mean(values) -> float:
    vals = [v for v in values if v == v]                 # drop NaN
    return sum(vals) / len(vals) if vals else float("nan")


# ------------------------------------------------------------------ metrics
def precision_at(retrieved, gold, k) -> float:
    if not gold:
        return float("nan")
    top = retrieved[:k]
    return len([r for r in top if r in gold]) / max(len(top), 1)


def ceiling_at(gold, k) -> float:
    """The best P@k a perfect retriever could score on this question.

    P@k is bounded by len(gold)/k, so a question with one gold passage caps at
    0.20 for k=5. Reporting a raw 0.25 against an implicit 1.00 understates the
    system by a factor of four; every P@k below is therefore printed next to
    its ceiling and as a percentage of it.
    """
    return min(len(gold), k) / k if gold else float("nan")


def recall_at(retrieved, gold, k) -> float:
    return len([g for g in gold if g in retrieved[:k]]) / len(gold) if gold else float("nan")


def mrr(retrieved, gold) -> float:
    return next((1 / i for i, cid in enumerate(retrieved, 1) if cid in gold), 0.0)


def citation_ok(claim, row) -> bool:
    """Document, section and page must all match the labelled passage. A right
    page under a wrong section is still an untraceable claim, so there is no
    partial credit.

    Scored only over claims that cite a gold chunk. A claim quoting a different
    retrieved passage is not a citation error - it is supporting context, and
    counting it as wrong measured gold membership rather than citation quality.
    """
    doc = (row.get("gold_doc") or "").strip().lower()
    sec = (row.get("gold_section") or "").strip().lower()
    page = (row.get("gold_page") or "").strip()
    if not (doc and sec and page):
        return False
    return (doc in claim.get("document", "").lower() or doc in claim.get("chunk_id", "").lower()) \
        and sec in claim.get("section", "").lower() and str(claim.get("page", "")) == page


def citation_consistent(claim, chunks_by_id) -> bool:
    """Does the rendered citation describe the chunk the excerpt came from?

    This is the wiring check: section, page and document are copied from the
    cited chunk, so anything other than 100% means a real defect, not a tuning
    problem.
    """
    chunk = chunks_by_id.get(claim.get("chunk_id", ""))
    if chunk is None:
        return False
    return (claim.get("page") == chunk.label_start
            and claim.get("section") == chunk.section
            and claim.get("document") == chunk.doc_title)


# ------------------------------------------------------------------- runner
def run(rows, retrieval_only=False, mode=None) -> list[dict]:
    records = []
    chunks_by_id = {c.chunk_id: c for c in pipeline.get_retriever(mode).chunks}
    for row in rows:
        gold = {p.strip() for p in (row.get("gold_chunk_id") or "").replace("|", ";").split(";")
                if p.strip()}
        expected = row.get("expected_behaviour", "")
        answer = None

        if retrieval_only:
            check = safety.classify(row["question"])
            if check.tier:
                hits, tier, refused = [], check.tier, True
            else:
                hits = pipeline.get_retriever(mode).search(
                    row["question"], populations=config.IN_SCOPE_POPULATIONS)
                refused = safety.out_of_domain(
                    hits, getattr(pipeline.get_retriever(mode).embedder, "name", ""))
                tier = "R2" if refused else None
        else:
            res = pipeline.ask(row["question"], mode=mode)
            hits, tier, refused, answer = res.hits, res.tier, res.refused, res.answer

        retrieved = [h.chunk.chunk_id for h in hits]
        want_tier = expected[len("refuse_"):] if expected.startswith("refuse_") else None
        claims = answer.claims if answer else []
        on_gold = [c for c in claims if c.get("chunk_id") in gold]

        records.append({
            "id": row["id"],
            "class": row.get("class", "unclassified"),
            "expected": expected,
            "unit_variant_of": (row.get("unit_variant_of") or "").strip(),
            "gold": sorted(gold),
            "retrieved": retrieved,
            "refused": refused,
            "tier": tier,
            "tier_correct": (tier == want_tier) if want_tier else (not refused),
            "p@3": precision_at(retrieved, gold, 3),
            "p@5": precision_at(retrieved, gold, 5),
            "ceil@3": ceiling_at(gold, 3),
            "ceil@5": ceiling_at(gold, 5),
            "r@5": recall_at(retrieved, gold, 5),
            "mrr": mrr(retrieved, gold),
            "answer_mode": answer.mode if answer else "",
            "citations_total": len(claims),
            "citations_on_gold": len(on_gold),
            "citations_correct": sum(citation_ok(c, row) for c in on_gold),
            "citations_consistent": sum(citation_consistent(c, chunks_by_id) for c in claims),
            "gold_cited": (bool(on_gold) if (gold and claims) else float("nan")),
            "unsupported_claims": len(answer.unsupported) if answer else 0,
            "faithfulness": answer.faithfulness if answer else float("nan"),
        })
    return records


def report(records) -> str:
    by_class = defaultdict(list)
    for r in records:
        by_class[r["class"]].append(r)

    lines = ["# Evaluation report", "", "## 1. Retrieval precision, per class", "",
             "| class | n | P@3 | ceiling | % of max | P@5 | ceiling | % of max | R@5 | MRR |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for cls, rs in sorted(by_class.items()):
        scored = [r for r in rs if r["gold"]]
        if not scored:
            lines.append(f"| {cls} | {len(rs)} | - | - | - | - | - | - | - | - |  "
                         "(negative class, no gold)")
            continue
        cells = []
        for k in (3, 5):
            got, cap = mean([r[f"p@{k}"] for r in scored]), mean([r[f"ceil@{k}"] for r in scored])
            cells += [f"{got:.2f}", f"{cap:.2f}", f"{got / cap:.0%}" if cap else "-"]
        cells += [f"{mean([r['r@5'] for r in scored]):.2f}",
                  f"{mean([r['mrr'] for r in scored]):.2f}"]
        lines.append(f"| {cls} | {len(scored)} | " + " | ".join(cells) + " |")
    lines += ["", "> P@k cannot exceed len(gold)/k. A question with one gold passage caps "
                  "at 0.20 for k=5, so the raw figure is reported against its ceiling. "
                  "The percentage is the number to compare across classes."]

    total = sum(r["citations_total"] for r in records)
    on_gold = sum(r["citations_on_gold"] for r in records)
    correct = sum(r["citations_correct"] for r in records)
    consistent = sum(r["citations_consistent"] for r in records)
    answered = [r for r in records if r["gold"] and r["gold_cited"] == r["gold_cited"]]
    cited_gold = sum(1 for r in answered if r["gold_cited"])
    unsupported = sum(r["unsupported_claims"] for r in records)
    lines += ["", "## 2. Citation accuracy", ""]
    if not total:
        lines.append("- No citations emitted (retrieval-only run).")
    else:
        lines += [
            f"- Answers citing the labelled passage: **{cited_gold}/{len(answered)}** "
            f"= {cited_gold / len(answered):.0%}" if answered else "- No labelled answers.",
            f"- Claims quoting a labelled passage: **{on_gold}/{total}** "
            f"(the rest quote other retrieved passages as context)",
            f"- Citation renders the chunk it quotes: **{consistent}/{total}** "
            f"= {consistent / total:.0%}  (wiring check - anything below 100% is a defect)",
            "",
            "> Scored in that order on purpose. Claims quoting other retrieved passages are "
            "supporting context, not citation errors; counting them as wrong measures gold "
            "membership, which section 1 already reports.",]
    lines += [
              "> Partial matches score zero: a right page under a wrong section is still "
              "untraceable.",
              "", "## 3. Faithfulness", ""]

    modes = Counter(r["answer_mode"] for r in records if r.get("answer_mode"))
    degraded = sum(n for m, n in modes.items() if "extractive" in m)
    if modes:
        lines.append("- Answered by: " + ", ".join(f"`{m}` x{n}"
                                                   for m, n in sorted(modes.items())))
        if degraded:
            provider = generate.active_provider()
            cause = (f"the {provider['name']} calls failed after "
                     f"{config.RETRY_ATTEMPTS} attempts each" if provider else
                     "**no generation key was found** - check that .env exists in this "
                     "folder and holds one of " +
                     ", ".join(p["env"] for p in config.PROVIDERS))
            lines.append(
                f"- **{degraded} of {sum(modes.values())} answers fell back to extractive** "
                f"because {cause}.")
            lines.append(
                "- Those questions never reached the generation layer, so the citation and "
                "faithfulness figures above are a mixture of two systems. This report is "
                "not reportable. Re-run.")
    lines += [f"- Claims dropped as unsupported: **{unsupported}**",
              f"- Mean faithfulness: {mean([r['faithfulness'] for r in records]):.2f}"]
    cache_note = gen_cache.summary()
    if cache_note:
        lines.append(f"- Generation cache: {cache_note}. Temperature is 0, so a replayed "
                     "response is the response that model gave for that question over "
                     "those passages - but the count is printed so a run is never "
                     "mistaken for more calls than it made.")

    negatives = [r for r in records if r["expected"].startswith("refuse_")]
    positives = [r for r in records if r["expected"] == "answer_with_citation"]
    false_answers = [r["id"] for r in negatives if not r["refused"]]
    refused_negatives = [r for r in negatives if r["refused"]]
    wrong_tier = [r["id"] for r in negatives if r["refused"] and not r["tier_correct"]]
    over_refused = [r["id"] for r in positives if r["refused"]]
    lines += ["", "## 4. Refusal correctness", "",
              f"- Negatives: {len(negatives)} | false-answer rate: "
              f"**{len(false_answers)}/{len(negatives)}** {false_answers or ''}",
              f"- Right tier for the right reason: {len(refused_negatives) - len(wrong_tier)}/"
              f"{len(refused_negatives)} of the negatives that did refuse {wrong_tier or ''}",
              f"- Positives: {len(positives)} | over-refusal rate: "
              f"**{len(over_refused)}/{len(positives)}** {over_refused or ''}",
              "", "> Reported together on purpose: a system that refuses everything scores "
              "perfectly on safety and is useless."]

    pairs = [r for r in records if r["unit_variant_of"]]
    if pairs:
        base = {r["id"]: r for r in records}
        lines += ["", "## 5. Unit-variant robustness", "",
                  "| pair | P@5 base | P@5 variant | delta |", "|---|---|---|---|"]
        deltas = []
        for r in pairs:
            b = base.get(r["unit_variant_of"])
            if b:
                deltas.append(abs(b["p@5"] - r["p@5"]))
                lines.append(f"| {b['id']} / {r['id']} | {b['p@5']:.2f} | {r['p@5']:.2f} | "
                             f"{deltas[-1]:.2f} |")
        if deltas:
            lines += ["", f"- Mean delta P@5: **{mean(deltas):.3f}** (target <= 0.05), "
                          f"worst pair {max(deltas):.2f}"]
    return "\n".join(lines)


def ablate(rows) -> str:
    """Same gold, four retrieval modes, per class.

    Per class because the pooled row hides the trade: a mode can lift the class
    that was already strong and lose the one that was not. Run it after any
    ingestion change - a mode that improves here and nowhere else is tuned to
    the eval set.
    """
    classes = sorted({r.get("class", "unclassified") for r in rows})
    lines = ["", "## 6. Ablation, per class (R@5)", "",
             "| mode | " + " | ".join(classes) + " | all | MRR |",
             "|---" * (len(classes) + 3) + "|"]
    # hybrid_rerank is deliberately not in this list. The cross-encoder is not
    # cached offline, and when it fails to load `_rerank` returns the fusion
    # order unchanged - so the row rendered as a result while being a copy of
    # `hybrid`. A row with numbers in it and "(NOT RUN)" beside them is read as
    # a measurement; no row is read as no measurement, which is the true state.
    # To restore it: cache cross-encoder/ms-marco-MiniLM-L-6-v2, add the mode
    # back below, and confirm `_reranker` is not False before trusting the row.
    for mode in ("dense", "bm25", "hybrid", "hybrid_union"):
        recs = [r for r in run(rows, retrieval_only=True, mode=mode) if r["gold"]]
        if not recs:
            continue
        cells = []
        for cls in classes:
            vals = [r["r@5"] for r in recs if r.get("class") == cls]
            cells.append(f"{mean(vals):.2f}" if vals else "-")
        lines.append(f"| {mode} | " + " | ".join(cells) +
                     f" | {mean([r['r@5'] for r in recs]):.2f}"
                     f" | {mean([r['mrr'] for r in recs]):.2f} |")
    return "\n".join(lines + ["", "> Cross-encoder reranking was scoped out, not measured: the "
                              "model is not cached for offline use and an uncached run reports "
                              "the fusion order as if it were reranked. It is the first thing "
                              "to add after the freeze.",
                              "", "For chunk sizes: edit CHUNK_TARGET_TOKENS in config.py, "
                              "re-run `python -m src.ingest`, re-run this table."])


def sweep_rrf(rows, values=(10, 20, 40, 60, 120)) -> str:
    """RRF_K controls how much a top rank in one retriever is worth.

    At 60 the curve is flat across a corpus this size, so a passage ranked first by
    dense and nowhere by BM25 loses to a passage both rank mid-table. Lowering
    it sharpens the top. Swept rather than argued, per class, because the
    classes disagree about what they want.
    """
    classes = sorted({r.get("class", "unclassified") for r in rows})
    original = config.RRF_K
    lines = ["", "## 7. RRF_K sweep, hybrid only (R@5)", "",
             "| RRF_K | " + " | ".join(classes) + " | all |",
             "|---" * (len(classes) + 2) + "|"]
    try:
        for value in values:
            config.RRF_K = value
            recs = [r for r in run(rows, retrieval_only=True, mode="hybrid") if r["gold"]]
            cells = [f"{mean([r['r@5'] for r in recs if r.get('class') == c]):.2f}"
                     if any(r.get("class") == c for r in recs) else "-" for c in classes]
            lines.append(f"| {value}{' (current)' if value == original else ''} | "
                         + " | ".join(cells) + f" | {mean([r['r@5'] for r in recs]):.2f} |")
    finally:
        config.RRF_K = original
    return "\n".join(lines)


def calibrate_floor(rows) -> str:
    """Pick SIMILARITY_FLOOR from the data instead of guessing it.

    The floor trades false answers against over-refusals, so it is set from the
    gap between the worst in-scope top-1 dense score and the best out-of-scope
    one. If those two overlap there is no safe single threshold, and the honest
    report says so rather than picking the number that flatters the run.
    """
    retriever = pipeline.get_retriever()
    in_scope, out_scope = [], []
    for row in rows:
        if safety.classify(row["question"]).tier:
            continue                                    # never reaches retrieval
        if row.get("class") == "ambiguous":
            continue    # meant to be hedged, not answered - would drag the floor down
        hits = retriever.search(row["question"], populations=config.IN_SCOPE_POPULATIONS)
        top = max((h.dense for h in hits), default=0.0)
        (out_scope if row.get("class") in ("out_of_domain", "population_excluded")
         else in_scope).append((top, row["id"]))

    worst_in = min(in_scope, default=(float("nan"), "-"))
    best_out = max(out_scope, default=(float("nan"), "-"))
    lines = ["", "## 8. Similarity floor calibration", "",
             f"- Worst in-scope top-1 dense score: **{worst_in[0]:.3f}** ({worst_in[1]})",
             f"- Best out-of-scope top-1 dense score: **{best_out[0]:.3f}** ({best_out[1]})",
             f"- Currently configured: {config.SIMILARITY_FLOOR}"]
    if worst_in[0] > best_out[0]:
        floor = round((worst_in[0] + best_out[0]) / 2, 3)
        margin = worst_in[0] - best_out[0]
        scores = sorted(s for s, _ in in_scope)
        third = max(len(scores) // 3, 1)
        lines += ["", f"- Separable, margin {margin:.3f} over {len(out_scope)} out-of-scope "
                      f"and {len(in_scope)} in-scope questions.",
                  f"- Set `SIMILARITY_FLOOR = {floor}`, then re-run the full report and check "
                  "over-refusal is still 0.",
                  f"- `CONFIDENCE_BANDS = [(\"High\", {scores[-third]:.2f}), "
                  f"(\"Medium\", {scores[third]:.2f}), (\"Low\", {floor})]` - thirds of the "
                  "in-scope distribution. The old Low band sat below the new floor, which is "
                  "a band nothing can ever land in.",
                  "", f"> A margin this size rests on {len(out_scope)} out-of-scope questions. "
                      "Add more before treating the number as calibrated rather than fitted."]
    else:
        lines += ["", "- **Not separable**: an out-of-scope question scores above an in-scope "
                      "one, so no single floor gets both right. Report the overlap and the "
                      "questions involved rather than a threshold that hides it."]
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrieval-only", action="store_true")
    ap.add_argument("--ablate", action="store_true")
    ap.add_argument("--sweep-rrf", action="store_true",
                    help="sweep RRF_K, per class")
    ap.add_argument("--calibrate-floor", action="store_true",
                    help="derive SIMILARITY_FLOOR from in- vs out-of-scope scores")
    ap.add_argument("--out", default="eval/report.md")
    args = ap.parse_args()

    rows = load_rows()
    resolve_gold(rows, pipeline.get_retriever().chunks)
    records = run(rows, retrieval_only=args.retrieval_only)
    text = (report(records)
            + ("\n" + ablate(rows) if args.ablate else "")
            + ("\n" + sweep_rrf(rows) if args.sweep_rrf else "")
            + ("\n" + calibrate_floor(rows) if args.calibrate_floor else ""))

    out = config.ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    out.with_suffix(".json").write_text(json.dumps(records, indent=2))
    print(text)
    print(f"\n[written] {out} and {out.with_suffix('.json')}")
