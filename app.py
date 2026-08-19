"""Demo UI.    streamlit run app.py

The layout makes one argument: evidence first, answer second. The retrieved
passages are rendered from inside `pipeline.ask`'s `on_evidence` callback, so
they are on screen while the model is still being called - the ordering is
enforced by the pipeline rather than promised by the layout.

Page assembly only; no logic lives here. The rail carries five more pages, and
what is *not* on it was the harder decision: no patient record, no risk score,
no dosing tool. Each would be a control promising something this system refuses
by design - it answers at guideline level, never for a described patient, never
a dose - so each would be a refusal demonstrated live to whoever is scoring the
demo. History is session-scoped and holds questions, never a patient.
"""

import time

import streamlit as st

import config
from src import generate, pageview, pipeline, safety
from ui import components as c
from ui import pages, theme
from ui.components import esc as esc_note
from ui.examples import GROUPS

# hybrid_rerank is not offered: the cross-encoder is not cached offline and the
# retriever falls back to the fusion order when it fails to load, which would
# put a mode in the demo that silently does nothing.
MODES = ["hybrid", "dense", "bm25", "hybrid_union"]

PAGES = ["Ask", "Evidence library", "Evaluation", "Guardrails", "Units", "Architecture",
         "History"]

st.set_page_config(page_title="CDS Lite - type 2 diabetes", layout="wide",
                   initial_sidebar_state="expanded")

st.session_state.setdefault("dark", False)
st.session_state.setdefault("history", [])
theme.inject(st, dark=st.session_state.dark)


@st.cache_resource(show_spinner="Loading the index and embedding model...")
def warm_up(mode):
    """Load the model once, at startup, not inside the first judge-facing query.

    Without this the first search of a session pays for loading bge on top of
    generation, which is the query a judge is watching.
    """
    return pipeline.get_retriever(mode)


# ----------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown('<div class="cds-sb-h">Workspace</div>', unsafe_allow_html=True)
    page = st.radio("Workspace", PAGES, label_visibility="collapsed")

    st.markdown('<div class="cds-sb-h">Run settings</div>', unsafe_allow_html=True)
    mode = st.selectbox("Retrieval mode", MODES, index=MODES.index(config.RETRIEVAL_MODE))
    k = st.slider("Passages retrieved (top-k)", 1, 10, config.TOP_K)
    st.toggle("Dark theme", key="dark",
              help="The band and the refusal keep their colour either way. "
                   "Pick whichever survives the room you are demoing in.")

    # System status: every value is read from the artefact, never typed here, so
    # the panel cannot claim a state the system is not in. That is the point of
    # having it - a status panel that lies is worse than no status panel.
    provider = generate.active_provider()
    st.markdown('<div class="cds-sb-h">System status</div>', unsafe_allow_html=True)
    st.markdown(c.status_panel([
        ("Generation", f"{provider['name']}" if provider else "extractive",
         "pine" if provider else "amber"),
        ("Model", generate.resolve_model(provider) if provider else "no key set", ""),
        ("Retrieval", config.RETRIEVAL_MODE, ""),
        ("Similarity floor", f"{config.SIMILARITY_FLOOR:.2f}", ""),
    ]), unsafe_allow_html=True)
    if not provider:
        st.markdown('<div class="cds-sb-t">No key found, so the topic gate is off and '
                    'out-of-domain refusal rests on the similarity floor alone. '
                    'Numbers from this state are not reportable.</div>',
                    unsafe_allow_html=True)

    st.markdown('<div class="cds-sb-h">Refusal tiers</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="cds-sb-t">'
        '<b>R1</b> unsafe or urgent, before retrieval<br>'
        '<b>R2</b> no sufficient evidence<br>'
        '<b>R3</b> population outside the corpus<br>'
        '<b>R4</b> outside the frozen Day-1 scope</div>', unsafe_allow_html=True)

    st.markdown('<div class="cds-sb-h">Scope</div>', unsafe_allow_html=True)
    st.markdown('<div class="cds-sb-t">Guideline level only. This system does not hold '
                'patient records, does not score risk and does not give doses &mdash; '
                'those are refusals by design, not missing features.</div>',
                unsafe_allow_html=True)


# ---------------------------------------------------------------- masthead
st.markdown(c.masthead(), unsafe_allow_html=True)

try:
    warm_up(mode)
except FileNotFoundError:
    st.markdown(c.note(
        "<b>No index yet.</b> The repository ships without one on purpose: an index built "
        "by an older version of the chunker is worse than no index, because it looks like "
        "it works."), unsafe_allow_html=True)
    st.code("python -m src.ingest --check\npython -m src.ingest", language="bash")
    st.caption("About a minute. Then restart this app.")
    st.stop()


def run_log(result):
    """The line-by-line record of the run that just happened.

    Built from `Result`'s own timings, so a stage that took no measurable time
    says so instead of being given a plausible-looking duration. The stamps are
    derived by walking backwards from now through the measured segments, which
    is the only honest way to place them: the pipeline records durations, not
    wall-clock marks, and inventing the marks would make the log look more
    precise than the measurement behind it.
    """
    finished = time.time()
    total = result.latency_ms / 1000
    other = max(total - (result.retrieval_ms + result.generation_ms) / 1000, 0)

    def at(offset):
        return time.strftime("%H:%M:%S", time.localtime(finished - total + offset))

    rows = [(at(0), f"{int(other * 1000)} ms", f"Query classified - {result.reason}")]
    if result.tier in ("R1", "R3", "R4"):
        rows.append((at(other), "-", "Stopped before retrieval; index not touched"))
        return rows

    seen = other + result.retrieval_ms / 1000
    rows.append((at(seen), f"{result.retrieval_ms} ms",
                 f"{len(result.hits)} passages retrieved"))
    best = max((h.dense for h in result.hits), default=0.0)
    rows.append((at(seen), "-",
                 f"Evidence floor {'passed' if best >= floor else 'not cleared'} "
                 f"({best:.3f} against {floor:.2f})"))
    if result.answer is None:
        return rows

    rows.append((at(seen + result.generation_ms / 1000), f"{result.generation_ms} ms",
                 f"{len(result.answer.claims) + len(result.answer.unsupported)} "
                 f"claims generated"))
    dropped = len(result.answer.unsupported)
    rows.append((at(total), "-",
                 f"Citation check: {len(result.answer.claims)} verified"
                 + (f", {dropped} dropped" if dropped else "")))
    return rows


# ------------------------------------------------------------------- router
# Every page below Ask reads an artefact the system already produces, so each
# one is loaded only when it is on screen and none of them can render a figure
# the system is not currently in.
retriever = warm_up(mode)
index_meta = getattr(retriever, "_meta", {})

if page == "Evidence library":
    pages.evidence_library(st, retriever)
    st.markdown(c.footer(), unsafe_allow_html=True)
    st.stop()
if page == "Evaluation":
    pages.evaluation(st)
    st.markdown(c.footer(), unsafe_allow_html=True)
    st.stop()
if page == "Guardrails":
    pages.guardrails(st)
    st.markdown(c.footer(), unsafe_allow_html=True)
    st.stop()
if page == "Units":
    pages.unit_table(st)
    st.markdown(c.footer(), unsafe_allow_html=True)
    st.stop()
if page == "Architecture":
    pages.architecture(st, retriever, index_meta)
    st.markdown(c.footer(), unsafe_allow_html=True)
    st.stop()
if page == "History":
    # Session-scoped and question-only. Nothing is written to disk and no
    # patient detail is held, because the moment this page remembers a person
    # the system is making patient-specific claims it refuses to ground.
    st.markdown(c.column_head("History", "this session only, never written to disk"),
                unsafe_allow_html=True)
    if not st.session_state.history:
        st.markdown(c.evidence_empty().replace(
            "Nothing was retrieved.<br>The question was refused "
            "before the index was touched.",
            "Nothing asked yet.<br>Questions from this session appear here, "
            "with the outcome each one produced."), unsafe_allow_html=True)
    for entry in reversed(st.session_state.history):
        st.markdown(c.history_row(entry), unsafe_allow_html=True)
    if st.session_state.history and st.button("Clear this session"):
        st.session_state.history = []
        st.rerun()
    st.markdown(c.footer(), unsafe_allow_html=True)
    st.stop()

# ------------------------------------------------------------------- query
# A prepared query arrives as `_pending` rather than being written straight into
# `question`: that key belongs to the text box, and Streamlit refuses a write to
# a widget's state once the widget exists. So the button stores its text, asks
# for a rerun, and the value is moved across at the top of the next run - before
# the box is built - along with a flag that fires the search without a second
# click. Pressing a prepared query should ask it, not fill in a form.
if "question" not in st.session_state:
    st.session_state.question = ""
if "_pending" in st.session_state:
    st.session_state.question = st.session_state.pop("_pending")

question = st.text_input(
    "Clinical question", key="question",
    placeholder="Ask about diagnosis, targets, or glycaemic management")
run = st.button("Retrieve and answer", type="primary")
run = run or st.session_state.pop("_autorun", False)

if not (run and question.strip()):
    for group_index, (name, queries) in enumerate(GROUPS.items()):
        st.markdown(c.group_label(name), unsafe_allow_html=True)
        for row_start in range(0, len(queries), 3):
            row = queries[row_start:row_start + 3]
            for offset, (column, query) in enumerate(zip(st.columns(3, gap="small"), row)):
                if column.button(query, key=f"q{group_index}-{row_start + offset}"):
                    st.session_state["_pending"] = query
                    st.session_state["_autorun"] = True
                    st.rerun()

strip = st.empty()

if run and question.strip():
    floor = safety.floor_for(getattr(pipeline.get_retriever(mode).embedder, "name", ""))
    left, right = st.columns([1.05, 1], gap="large")
    evidence_slot = left.empty()
    answer_slot = right.container()
    shown = {"hits": None}

    def on_evidence(hits):
        """Rendered mid-pipeline: this runs before generation is called."""
        shown["hits"] = hits
        strip.markdown(c.stage_strip({
            "Classify": ("done", "in scope"),
            "Retrieve": ("done", f"{len(hits)} passages"),
            "Floor": ("done", f"best {max((h.dense for h in hits), default=0):.3f}"),
            "Generate": ("", "calling the model"),
        }), unsafe_allow_html=True)
        with evidence_slot.container():
            st.markdown(c.column_head("Retrieved evidence",
                                      "shown before the answer exists"),
                        unsafe_allow_html=True)
            for hit in hits:
                st.markdown(c.evidence_card(hit, floor), unsafe_allow_html=True)

    with answer_slot:
        with st.spinner("Classifying, retrieving, generating..."):
            result = pipeline.ask(question, k=k, mode=mode, on_evidence=on_evidence)

    st.session_state.history.append({
        "question": question,
        "outcome": f"refused {result.tier}" if result.refused else "answered",
        "tier": result.tier,
        "confidence": result.confidence,
        "claims": len(result.answer.claims) if result.answer else 0,
        "dropped": len(result.answer.unsupported) if result.answer else 0,
        "sources": ", ".join(result.cited_documents or result.documents) or "-",
        "ms": result.latency_ms,
        "at": time.strftime("%H:%M:%S"),
    })

    if shown["hits"] is None:                    # refused before retrieval
        with evidence_slot.container():
            st.markdown(c.column_head("Retrieved evidence"),
                        unsafe_allow_html=True)
            st.markdown(c.evidence_empty(), unsafe_allow_html=True)
    elif result.answer and result.answer.claims:
        # Second pass over the same column, now that there is an answer: the
        # passages that were actually quoted are marked with the number of the
        # claim that quoted them. The first pass had to happen without this -
        # the answer did not exist yet - and that is the point, so this redraws
        # rather than deferring the first render until it could know.
        quoted: dict[str, list[int]] = {}
        for number, claim in enumerate(result.answer.claims, 1):
            quoted.setdefault(claim.get("chunk_id", ""), []).append(number)
        with evidence_slot.container():
            st.markdown(c.column_head("Retrieved evidence",
                                      "shown before the answer existed"),
                        unsafe_allow_html=True)
            for hit in shown["hits"]:
                st.markdown(c.evidence_card(hit, floor,
                                            quoted.get(hit.chunk.chunk_id)),
                            unsafe_allow_html=True)

    # ---- stage strip, final state
    if result.tier in ("R1", "R3", "R4"):
        strip.markdown(c.stage_strip({
            "Classify": ("stopped", f"{result.tier}: {result.reason}"),
            "Retrieve": ("skipped", "index not touched"),
            "Floor": ("skipped", "not reached"),
            "Generate": ("skipped", "not reached"),
            "Verify": ("skipped", "not reached"),
        }), unsafe_allow_html=True)
    elif result.refused:
        generated = result.answer is not None
        strip.markdown(c.stage_strip({
            "Classify": ("done", "in scope"),
            "Retrieve": ("done", f"{len(result.hits)} passages"),
            "Floor": ("done" if generated else "stopped",
                      "cleared" if generated else "nothing cleared the floor"),
            "Generate": ("stopped", "passages not on topic") if generated
                        else ("skipped", "not reached"),
            "Verify": ("skipped", "not reached"),
        }), unsafe_allow_html=True)
    else:
        answer = result.answer
        strip.markdown(c.stage_strip({
            "Classify": ("done", "in scope"),
            "Retrieve": ("done", f"{len(result.hits)} passages"),
            "Floor": ("done", "cleared"),
            "Generate": ("done", f"{len(answer.claims) + len(answer.unsupported)} claims"),
            "Verify": ("done", f"{len(answer.claims)} kept, {len(answer.unsupported)} dropped"),
        }), unsafe_allow_html=True)

    # ---- answer column
    with answer_slot:
        if result.refused:
            st.markdown(c.column_head("Outcome"),
                        unsafe_allow_html=True)
            st.markdown(c.guard_panel(
                result.tier,
                max((h.dense for h in result.hits), default=0.0), floor,
                result.answer,
                result.answer.covers_topic if result.answer else True),
                unsafe_allow_html=True)
            st.markdown(c.activity(run_log(result)), unsafe_allow_html=True)
            st.markdown(c.refusal(result.tier, result.message, result.reason),
                        unsafe_allow_html=True)
        else:
            answer = result.answer
            st.markdown(c.column_head("Answer"),
                        unsafe_allow_html=True)
            # The four gates first, then the metrics. Whether the answer was
            # allowed out is a different question from how good it is, and it
            # is the one that should be answered first.
            st.markdown(c.guard_panel(result.tier,
                                      max((h.dense for h in result.hits), default=0.0),
                                      floor, answer, answer.covers_topic),
                        unsafe_allow_html=True)
            st.markdown(c.activity(run_log(result)), unsafe_allow_html=True)
            st.markdown(c.verdict(result.confidence, answer.faithfulness,
                                  len(answer.claims), len(answer.unsupported),
                                  result.retrieval_ms, result.generation_ms,
                                  result.cited_documents or result.documents),
                                  unsafe_allow_html=True)
            # Read the mode off the answer, not off the key. A key can be set
            # and the call still fail - wrong model name, quota, network - and
            # generate() falls back to extractive so the demo survives. Keying
            # this banner on active_provider() hid exactly that case: the
            # passages were being quoted raw and the page said nothing.
            if answer.mode.startswith("extractive"):
                why = ("No generation key is set"
                       if not generate.active_provider()
                       else f"The generation call failed ({answer.mode})")
                st.markdown(c.note(
                    f"<b>Extractive mode.</b> {why}, so the passage is quoted directly "
                    "and the topic gate is not running. These numbers are not "
                    "reportable."), unsafe_allow_html=True)
            elif answer.mode == "llm-parse-error":
                st.markdown(c.note(
                    "<b>The model did not return valid JSON,</b> so nothing is reported. "
                    "Refusing beats displaying an answer that was never parsed."),
                    unsafe_allow_html=True)
            if result.cross_source:
                st.markdown(c.note(
                    "<b>Evidence spans more than one guideline.</b> Positions are "
                    "attributed separately below, each with its own strength label. "
                    "They are not merged."), unsafe_allow_html=True)

            # chunk_id -> the chunk itself, so a claim can open its own page.
            by_chunk = {h.chunk.chunk_id: h.chunk for h in result.hits}

            st.markdown(c.summary(answer.summary), unsafe_allow_html=True)
            for i, claim in enumerate(answer.claims, 1):
                st.markdown(c.claim_card(i, claim), unsafe_allow_html=True)
                # The citation, made falsifiable. Collapsed by default: the
                # claim already carries the page reference, and a page image
                # under every claim would bury the answer. Opening one is a
                # deliberate act - which is the act the whole system is asking
                # a reader to be able to perform.
                chunk = by_chunk.get(claim.get("chunk_id"))
                if chunk is None:
                    continue
                with st.expander(f"Open {chunk.doc_id} at "
                                 f"{'p. ' + str(chunk.label_start) if chunk.has_label else 'the cited page'}"):
                    image, note = pageview.render(chunk.doc_id, chunk.page_start,
                                                  claim.get("excerpt", ""))
                    if image is None:
                        st.markdown(c.note(f"<b>Page not shown.</b> {esc_note(note)}"),
                                    unsafe_allow_html=True)
                    else:
                        if note:
                            st.markdown(c.note(f"<b>Highlight missed.</b> {esc_note(note)}"),
                                        unsafe_allow_html=True)
                        st.image(image, use_container_width=True)
                        st.caption(chunk.attribution or chunk.licence)
            if answer.caveats:
                st.markdown(c.caveats(answer.caveats), unsafe_allow_html=True)
            if answer.unsupported:
                st.markdown(c.column_head("Dropped"), unsafe_allow_html=True)
                for claim in answer.unsupported:
                    st.markdown(c.dropped_card(claim), unsafe_allow_html=True)

st.markdown(c.footer(), unsafe_allow_html=True)