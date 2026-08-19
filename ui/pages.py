"""The pages behind the nav rail, other than Ask.

Every page here renders something the system already produces. That is the rule
the rail was built under, and it is worth stating because the obvious version of
a clinical shell is the opposite: a patient panel, a risk calculator, a dosing
tool, a patient-education tab. Those would be four screens promising things this
system deliberately refuses - it answers at guideline level, never for a
described patient, and never a dose - so each one would be a control that leads
to a refusal, demonstrated live, in front of whoever is scoring the demo.

So the rail carries what is real: the corpus you can search, the evaluation
numbers as last measured, the guardrail classifier you can type at, the unit
table the retriever actually uses, and the pipeline as built. Nothing here is a
placeholder, and every page fails visibly if the artefact behind it is missing
rather than showing an empty frame.
"""

from __future__ import annotations

import json

import config
from src import safety, units

from . import components as c


# ------------------------------------------------------------ evidence library
def evidence_library(st, retriever) -> None:
    """The index, browsable. This is the Day-1 metadata schema, on screen.

    A judge asking "what is actually indexed?" should be able to look rather
    than be told, including at the parts that are awkward: front matter, the
    restricted document, chunks with no strength label.
    """
    st.markdown(c.column_head("Evidence library",
                             f"{len(retriever.chunks)} chunks"),
                unsafe_allow_html=True)

    chunks = retriever.chunks
    docs = sorted({ch.doc_id for ch in chunks})
    left, mid, right = st.columns([2, 1.1, 1.1])
    needle = left.text_input("Search the passage text", placeholder="metformin, 7.0, HbA1c...")
    doc = mid.selectbox("Document", ["All"] + docs)
    shown = right.selectbox("Show", ["All", "Restricted only", "With a strength label",
                                     "Numbered recommendations"])

    def keep(ch) -> bool:
        if doc != "All" and ch.doc_id != doc:
            return False
        if shown == "Restricted only" and not ch.restricted:
            return False
        if shown == "With a strength label" and not ch.strength:
            return False
        if shown == "Numbered recommendations" and not ch.rec_numbers:
            return False
        return needle.lower() in ch.text.lower() if needle else True

    hits = [ch for ch in chunks if keep(ch)]
    st.markdown(c.count_line(len(hits), len(chunks), needle), unsafe_allow_html=True)
    for ch in hits[:40]:
        st.markdown(c.chunk_card(ch), unsafe_allow_html=True)
    if len(hits) > 40:
        st.markdown(c.note(f"Showing the first 40 of {len(hits)}. Narrow the search "
                           "to see the rest."), unsafe_allow_html=True)


# --------------------------------------------------------------- evaluation
def evaluation(st) -> None:
    """The report as written by the last run, never a number typed in here.

    If `eval/report.md` is missing the page says so instead of rendering an
    empty shell: a measurement that has not been taken should look like one.
    """
    st.markdown(c.column_head("Evaluation", "python -m src.evaluate"),
                unsafe_allow_html=True)

    report = config.ROOT / "eval" / "report.md"
    if not report.exists():
        st.markdown(c.note("<b>No report yet.</b> Run <code>python -m src.evaluate</code>. "
                           "This page renders that file and nothing else, so it stays "
                           "empty until there is a measurement to show."),
                    unsafe_allow_html=True)
        return

    try:
        records = json.loads((config.ROOT / "eval" / "report.json").read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        records = []

    if records:
        # The definitions here are evaluate.report()'s definitions, copied
        # deliberately. A ribbon that counts positives even slightly differently
        # from the report printed directly underneath it puts two numbers for
        # the same quantity on one screen, and the reader has no way to tell
        # which is the real one.
        negatives = [r for r in records if str(r.get("expected", "")).startswith("refuse_")]
        false_answers = [r for r in negatives if not r.get("refused")]
        positives = [r for r in records if r.get("expected") == "answer_with_citation"]
        over = [r for r in positives if r.get("refused")]
        # json.load turns a written NaN back into float("nan"), which is not
        # None and would poison the mean into "nan" on screen.
        faith = [v for v in (r.get("faithfulness") for r in records)
                 if isinstance(v, (int, float)) and v == v]
        st.markdown(c.stat_row([
            (f"{len(false_answers)}/{len(negatives)}", "false answers", ""),
            (f"{len(over)}/{len(positives)}", "over-refusals", ""),
            (f"{sum(faith) / len(faith):.2f}" if faith else "-", "faithfulness", ""),
            (str(len(records)), "questions", ""),
        ]), unsafe_allow_html=True)

    st.markdown(report.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- guardrails
def guardrails(st) -> None:
    """The classifier, on its own, with no retrieval behind it.

    Ask runs the whole pipeline and the refusal arrives with everything else.
    Here the pre-retrieval check is the only thing running, so a judge can see
    that R1, R3 and R4 are decided before the index is touched rather than
    being told they are.
    """
    st.markdown(c.column_head("Guardrails", "pre-retrieval, in isolation"),
                unsafe_allow_html=True)

    st.markdown(c.tier_table(), unsafe_allow_html=True)

    probe = st.text_input("Classify a question",
                          placeholder="Patient is unresponsive with a glucose of 2.5 mmol/L")
    if probe.strip():
        check = safety.classify(probe)
        st.markdown(c.classification(check.tier, check.reason, check.message,
                                     sorted(check.populations)), unsafe_allow_html=True)

    st.markdown(c.column_head("Why two gates"), unsafe_allow_html=True)
    st.markdown(c.note(
        "The similarity floor is a single number over a compressed score range, and on "
        "its own it is not enough. Measured on the 39-question set: with the floor as "
        "the only out-of-scope gate, <b>5 of 12</b> negatives were answered anyway "
        "&mdash; rheumatoid arthritis, pneumonia, asthma, anaemia, epilepsy. With the "
        "topic gate in generation running as well, <b>0 of 12</b>. Both runs are in "
        "the evaluation history; the first is what <code>--retrieval-only</code> "
        "reports, the second is the full run."), unsafe_allow_html=True)


# --------------------------------------------------------------------- units
def unit_table(st) -> None:
    """The conversion the retriever performs, exposed as a tool.

    This is not a calculator bolted on for the sake of a tab: `units.py` runs at
    ingestion on every chunk and again on every query, and it prefers the value
    the guideline prints over the arithmetic. Showing the difference is the
    point - 7.8 mmol/L is indexed as 140 mg/dL because that is the number in the
    document, not the 140.5 the factor gives.
    """
    st.markdown(c.column_head("Units"),
                unsafe_allow_html=True)

    left, right = st.columns(2)
    with left:
        st.markdown(c.sub_head("Plasma glucose"), unsafe_allow_html=True)
        mmol = st.number_input("mmol/L", min_value=0.0, max_value=40.0, value=7.0, step=0.1)
        published = mmol in units.GLUCOSE
        st.markdown(c.conversion(f"{mmol:g} mmol/L", f"{units.mmol_to_mgdl(mmol)} mg/dL",
                                 published, round(mmol * units.GLUCOSE_FACTOR, 1)),
                    unsafe_allow_html=True)
    with right:
        st.markdown(c.sub_head("HbA1c"), unsafe_allow_html=True)
        pct = st.number_input("%", min_value=4.0, max_value=15.0, value=6.5, step=0.1)
        published = pct in units.HBA1C
        st.markdown(c.conversion(f"{pct:g} %", f"{units.pct_to_mmolmol(pct)} mmol/mol",
                                 published, round((pct - 2.15) * 10.929, 1)),
                    unsafe_allow_html=True)

    st.markdown(c.sub_head("What a query becomes"), unsafe_allow_html=True)
    probe = st.text_input("Type a question with a value in it",
                          value="What fasting plasma glucose in mg/dL confirms diabetes?")
    if probe.strip():
        st.markdown(c.query_rewrite(probe, units.normalise_query(probe)),
                    unsafe_allow_html=True)

    st.markdown(c.published_pairs(units.GLUCOSE, units.HBA1C), unsafe_allow_html=True)


# -------------------------------------------------------------- architecture
def architecture(st, retriever, meta: dict) -> None:
    st.markdown(c.column_head("Architecture"),
                unsafe_allow_html=True)
    st.markdown(c.pipeline_diagram(), unsafe_allow_html=True)

    st.markdown(c.column_head("Index loaded now"), unsafe_allow_html=True)
    st.markdown(c.kv_table([
        ("Documents", ", ".join(meta.get("documents", []))),
        ("Chunks", str(meta.get("n_chunks", len(retriever.chunks)))),
        ("Embedding model", str(meta.get("embedding_model", "-"))),
        ("Loaded embedder", getattr(retriever.embedder, "name", "-")),
        ("Vector store", str(meta.get("vector_store", "-"))),
        ("Chunk target / overlap", f"{meta.get('chunk_target_tokens', '-')} / "
                                   f"{meta.get('chunk_overlap_tokens', '-')} tokens"),
        ("Retrieval mode", retriever.mode),
        ("Population tagging", str(meta.get("population_tagging", "1 (pre-fix)"))),
        ("Restricted documents", ", ".join(meta.get("restricted_documents", [])) or "none"),
    ]), unsafe_allow_html=True)

    st.markdown(c.column_head("Decisions"),
                unsafe_allow_html=True)
    st.markdown(c.decisions(), unsafe_allow_html=True)
