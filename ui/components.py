"""HTML fragments for the demo UI.

Every function here returns a string and touches nothing else - no Streamlit
calls, no pipeline calls - so each one can be rendered into a static page and
looked at without starting the app or building an index.

Everything that reaches these functions is either model output or PDF text, so
every interpolation goes through `esc`. A guideline that happens to contain an
angle bracket must not be able to rewrite the page it is quoted on.
"""

from __future__ import annotations

from html import escape


def esc(value) -> str:
    return escape(str(value), quote=True)


# --------------------------------------------------------------- masthead
#: The team mark. A ring with a gap in it, drawn open on purpose: the gap is
#: the evidence the corpus does not hold, and refusing to close it is the whole
#: product. Inline rather than a file so the page has no asset to fail to load
#: on demo morning, and so the ring can be drawn by CSS.
MARK = """
<svg class="cds-mark" viewBox="0 0 40 40" role="img" aria-label="void">
  <circle class="ring" cx="20" cy="20" r="13.7"></circle>
  <circle class="core" cx="20" cy="20" r="3.1"></circle>
</svg>"""


#: The signature, and the one piece of motion on the page not tied to a query.
#: It draws what the system claims to do: a question enters, the trace branches
#: into the three indexed guidelines, and each branch lands on a page number.
#: The page numbers are real - D1 p. 12 is the Table 3 diagnostic criteria, D2
#: p. 17 is the second-line rationale, D3 p. 13 is NICE 1.5.5 - because a
#: decorative diagram on top of a system whose whole argument is traceability
#: would be the wrong thing to put there.
#:
#: The fourth branch is the point. It leaves the hub with the others, its pulse
#: travels a third of the way, and then it dies: nothing lands, no page lights.
#: That is a query the corpus cannot answer, drawn rather than described, and it
#: is why the line beside it reads the way it does.
TRACE = """
<svg class="cds-tracefig" viewBox="0 0 520 250" aria-hidden="true">
  <g class="cds-tf-lines">
    <path d="M26 122 H176"/>
    <path d="M176 122 C226 122 240 52 300 52"/>
    <path d="M176 122 H300"/>
    <path d="M176 122 C226 122 240 192 300 192"/>
  </g>
  <path class="cds-tf-void" d="M176 122 C226 122 244 232 316 244"/>
  <g class="cds-tf-flow">
    <path d="M26 122 H176" style="animation-delay:0s"/>
    <path d="M176 122 C226 122 240 52 300 52" style="animation-delay:1.0s"/>
    <path d="M176 122 H300" style="animation-delay:1.45s"/>
    <path d="M176 122 C226 122 240 192 300 192" style="animation-delay:1.9s"/>
  </g>
  <path class="cds-tf-lost" d="M176 122 C226 122 244 232 316 244"/>

  <circle class="cds-tf-ping" cx="26" cy="122"/>
  <circle class="cds-tf-q" cx="26" cy="122" r="5"/>
  <circle class="cds-tf-hubring" cx="176" cy="122"/>
  <circle class="cds-tf-hub" cx="176" cy="122" r="4"/>

  <g class="cds-tf-label">
    <text x="26" y="146" text-anchor="middle">query</text>
    <text x="176" y="146" text-anchor="middle">top-k</text>
  </g>

  <g class="cds-tf-page">
    <g style="animation-delay:2.1s">
      <circle class="cds-tf-land" cx="316" cy="52"/>
      <rect x="304" y="40" width="24" height="24" rx="3"/>
      <text x="340" y="57">D1 &#183; p. 12</text></g>
    <g style="animation-delay:2.55s">
      <circle class="cds-tf-land" cx="316" cy="122"/>
      <rect x="304" y="110" width="24" height="24" rx="3"/>
      <text x="340" y="127">D2 &#183; p. 17</text></g>
    <g style="animation-delay:3.0s">
      <circle class="cds-tf-land" cx="316" cy="192"/>
      <rect x="304" y="180" width="24" height="24" rx="3"/>
      <text x="340" y="197">D3 &#183; p. 13</text></g>
  </g>
</svg>"""


def masthead(stats=None) -> str:
    """Mark, name, one line, and the trace, in two columns.

    The figure used to sit in the corner at a third of the width, which is how
    you get a diagram nobody reads and motion nobody notices. Two columns give
    it half the band and remove the collision the absolute positioning was there
    to dodge.

    What was removed from this band earlier and why: a four-stat ribbon, a
    corpus inventory line, and a two-sentence scope paragraph. All three were
    true and none was the reason anyone opened this. The measured numbers live
    on Evaluation, next to the report that produced them; the corpus lives on
    Architecture.

    `stats` is accepted and ignored so the caller does not have to change.
    """
    return f"""
<div class="cds-band">
  <div class="cds-stars" aria-hidden="true"><span></span><span></span><span></span></div>
  <div class="cds-band-in">
    <div class="cds-band-copy">
      <div class="cds-brand">{MARK}
        <div><div class="cds-team">v<em>o</em>id</div>
          <div class="cds-team-note">clinical evidence retrieval</div></div>
      </div>
      <p class="cds-thesis">Every sentence traces to a page.<br>
        <span>Where the guidelines are silent, so is this.</span></p>
    </div>
    {TRACE}
  </div>
</div>"""


def group_label(name: str) -> str:
    letter, _, rest = name.partition(" - ")
    refuse = " refuse" if letter.strip().upper().startswith("C") else ""
    return (f'<div class="cds-group{refuse}"><b>{esc(letter)}</b> &middot; '
            f'{esc(rest)}</div>')


# ------------------------------------------------------------ stage strip
#: The order is `pipeline.ask`'s order, and it is the safety argument: nothing
#: downstream can undo an upstream refusal. Showing it live means a refusal is
#: visibly a stage that stopped, not a model that declined.
STAGES = [("Classify", ""), ("Retrieve", ""), ("Floor", ""),
          ("Generate", ""), ("Verify", "")]


def stage_strip(states: dict[str, tuple[str, str]]) -> str:
    """states: stage name -> (css state, one-line note).

    css state is `done`, `stopped`, `skipped` or `` for pending.

    Drawn as nodes on a rail rather than as five separate boxes, because the
    stages are not five independent facts: they are one path, and the argument
    the layout makes is that nothing downstream can undo an upstream refusal.
    Boxes let a reader take them in any order. A rail does not, and a rail that
    goes dead after a stopped node shows the refusal ending the run rather than
    saying so.
    """
    nodes, stopped = [], False
    for name, default_note in STAGES:
        state, note = states.get(name, ("", default_note))
        # A named stage with no state is the one running right now, and it is
        # the only thing on the page that is genuinely waiting: give it the
        # pulse so the pause during a model call reads as work rather than as a
        # frozen page.
        if name in states and not state:
            state = "waiting"
        if stopped and state in ("", "skipped"):
            state = "skipped"
        nodes.append(
            f'<div class="cds-node {state}">'
            f'<div class="cds-node-dot"></div>'
            f'<div class="cds-node-name">{esc(name)}</div>'
            f'<div class="cds-node-note">{esc(note)}</div></div>')
        if state == "stopped":
            stopped = True
    return f'<div class="cds-rail">{"".join(nodes)}</div>'


#: The four gates, in the order the pipeline applies them. Each one is a real
#: decision the system makes on every query, and each already has a value in
#: `Result`; this only puts them in one place. Nothing here is scored, inferred
#: or averaged - a gate reports what it did.
def guard_panel(tier, best_score: float, floor: float, answer, covers_topic=True) -> str:
    """Every gate's verdict for the query just run.

    A gate that did not run says so rather than showing a pass. That matters
    most for a refusal: R1 stops before retrieval, so reporting the grounding
    check as passed would be claiming a check ran on nothing.
    """
    def gate(name: str, verdict: str, detail: str) -> str:
        """One row on a diagnostic column: dot, name, reading, verdict.

        Four cards side by side gave each gate the weight of an independent
        module. They are not independent - they are one column of checks in a
        fixed order, and a later one is meaningless if an earlier one blocked.
        A single rail with a dot per row says that; four cards cannot.
        """
        tone = {"PASS": "pine", "BLOCK": "clay", "FLAG": "amber"}.get(verdict, "idle")
        return (f'<div class="cds-gaterow {tone}"><span class="cds-gate-dot"></span>'
                f'<span class="cds-gate-k">{esc(name)}</span>'
                f'<span class="cds-gate-n">{esc(detail)}</span>'
                f'<span class="cds-gate-v">{esc(verdict)}</span></div>')

    pre = tier in ("R1", "R3", "R4")
    gates = [gate("Input risk", "BLOCK" if pre else "PASS",
                  f"{tier}, pre-retrieval" if pre else "no tier fired")]

    if pre:
        gates += [gate("Retrieval floor", "—", "not reached"),
                  gate("Topic gate", "—", "not reached"),
                  gate("Citation check", "—", "not reached")]
        return f'<div class="cds-guard">{"".join(gates)}</div>'

    cleared = best_score >= floor
    gates.append(gate("Retrieval floor", "PASS" if cleared else "BLOCK",
                      f"{best_score:.3f} / {floor:.2f}"))

    if answer is None:
        gates += [gate("Topic gate", "—", "generation not reached"),
                  gate("Citation check", "—", "no claims to check")]
        return f'<div class="cds-guard">{"".join(gates)}</div>'

    gates.append(gate("Topic gate", "PASS" if covers_topic else "BLOCK",
                      "on topic" if covers_topic else "off topic"))

    dropped = len(answer.unsupported)
    kept = len(answer.claims)
    verdict = "PASS" if kept and not dropped else ("FLAG" if kept else "BLOCK")
    gates.append(gate("Citation check", verdict, f"{kept} kept / {dropped} dropped"))
    return f'<div class="cds-guard">{"".join(gates)}</div>'


# --------------------------------------------------------------- evidence
def column_head(title: str, note: str = "") -> str:
    """The caption is optional and now almost always omitted.

    Every heading used to carry an explanation of itself to its right. Five of
    them on one screen reads as a page apologising for being unclear. The one
    caption kept is on the evidence column, because "shown before the answer
    exists" is a claim about ordering that the layout cannot make on its own.
    """
    caption = f'<span>{esc(note)}</span>' if note else ""
    return f'<div class="cds-colhead"><h2>{esc(title)}</h2>{caption}</div>'


def _score_bar(dense: float, bm25: float, floor: float, ceiling: float = 1.0) -> str:
    """The floor is drawn on the bar, not described in a caption.

    The gate the whole safety story rests on is one number; a judge should be
    able to see a passage sitting under it without being told.
    """
    span = max(ceiling, 0.001)
    width = max(0.0, min(dense / span, 1.0)) * 100
    tick = max(0.0, min(floor / span, 1.0)) * 100
    under = " under" if dense < floor else ""
    return (
        f'<div class="cds-scores"><div class="cds-bar">'
        f'<div class="cds-bar-fill{under}" style="width:{width:.1f}%"></div>'
        f'<div class="cds-bar-floor" style="left:{tick:.1f}%"></div></div>'
        f'<div class="cds-scoreline"><span>cosine {dense:.3f}</span>'
        f'<span>floor {floor:.2f}</span>'
        f'<span>BM25 {bm25:.2f}</span></div></div>')


def evidence_card(hit, floor: float, cited: list | None = None) -> str:
    """`cited` is the list of claim numbers that ended up quoting this chunk.

    It is None while the passages are first rendered, because at that moment the
    answer does not exist yet - which is the ordering the whole layout exists to
    prove. The column is drawn a second time once the answer lands, and the
    passages that were actually quoted light up then. So the trace is something
    that happens on screen, in the right order, rather than a line drawn between
    two things that were always going to be connected.
    """
    chunk = hit.chunk
    chips = [f'<span class="cds-chip">{esc(p)}</span>' for p in chunk.populations]
    if chunk.strength:
        chips.append(f'<span class="cds-chip pine">strength: {esc(chunk.strength)}</span>')
    if chunk.rec_numbers:
        chips.append(f'<span class="cds-chip">rec {esc(", ".join(chunk.rec_numbers))}</span>')
    if chunk.restricted:
        chips.append('<span class="cds-chip clay">restricted source &middot; local use only</span>')

    marks = "".join(f'<span class="cds-trace-n">{n:02d}</span>' for n in (cited or []))
    trace = f'<div class="cds-trace">quoted by {marks}</div>' if cited else ""
    return (
        f'<div class="cds-ev{" cited" if cited else ""}">'
        f'<div class="cds-ev-top">'
        f'<span class="cds-rank">#{esc(hit.rank)}</span>'
        f'<span class="cds-cid">{esc(chunk.chunk_id)}</span>'
        f'<span class="cds-where">{esc(chunk.section)} &middot; {esc(chunk.page_ref())}</span>'
        f'</div>'
        + _score_bar(hit.dense, hit.bm25, floor) +
        f'<div class="cds-passage">{esc(chunk.text)}</div>'
        f'<div class="cds-chips">{"".join(chips)}</div>{trace}'
        f'</div>')


def evidence_empty() -> str:
    return ('<div class="cds-empty">Nothing was retrieved.<br>The question was refused '
            'before the index was touched.</div>')


# ---------------------------------------------------------------- verdict
# Bands are configurable, so the tone table covers the labels a re-cut might
# produce as well as the ones shipped. An unknown label renders untinted rather
# than wrong.
_TONE = {"High": "pine", "Medium": "pine", "Moderate": "pine", "Low": "amber",
         "Insufficient Evidence": "clay"}


def verdict(confidence: str, faithfulness: float, claims: int, dropped: int,
            retrieval_ms: int, generation_ms: int, sources) -> str:
    """Three readings, not seven.

    This strip used to carry claims kept, claims dropped, retrieval time and
    generation time as well. The guard panel above it reports kept and dropped
    as the citation gate's verdict, and the activity log reports both timings
    against their stamps. Printing them a third time did not add a reading, it
    added a second place to look for the same number - and when two of the three
    blocks under an answer are restating the third, the answer is what gets
    skipped. What is left is what nothing else says: how well supported, how
    much of it survived verification, and out of which guidelines.

    The unused arguments stay in the signature so the call site keeps passing
    the full picture; removing them would make this function look like it was
    never given the numbers, rather than like it decided not to repeat them.
    """
    def metric(key: str, value: str, tone: str = "", wide: bool = False) -> str:
        return (f'<div class="cds-metric{" wide" if wide else ""}">'
                f'<div class="cds-metric-k">{esc(key)}</div>'
                f'<div class="cds-metric-v {tone}">{esc(value)}</div></div>')

    return (
        '<div class="cds-verdict">'
        + metric("Confidence", confidence, _TONE.get(confidence, ""))
        + metric("Faithfulness", f"{faithfulness:.0%}",
                 "pine" if faithfulness >= 0.9 else "amber")
        + metric("Sources", ", ".join(sources) or "none", wide=True)
        + '</div>')


def activity(events) -> str:
    """The run's own log: a stamp, an elapsed figure, and what happened.

    Every line is a number the pipeline already recorded - retrieval_ms,
    generation_ms, the hit count, the claim counts. Nothing here is simulated.
    That rules out the obvious version of this panel, the one that animates
    "vector search" and "BM25 ranking" arriving as separate events: retrieval is
    a few milliseconds and both halves finish before the first frame renders, so
    a sequence showing them appear one by one would be an animation of work that
    was already over. A log that invents its own timestamps is decoration
    wearing the clothes of instrumentation.
    """
    rows = "".join(
        f'<div class="cds-logrow"><span class="cds-log-t">{esc(stamp)}</span>'
        f'<span class="cds-log-ms">{esc(ms)}</span>'
        f'<span class="cds-log-m">{esc(message)}</span></div>'
        for stamp, ms, message in events)
    return f'<div class="cds-log">{rows}</div>'


def note(text: str) -> str:
    return f'<div class="cds-note">{text}</div>'


# ----------------------------------------------------------------- answer
def summary(text: str) -> str:
    return f'<p class="cds-summary">{esc(text)}</p>'


def claim_card(index: int, claim: dict) -> str:
    """The quoted guideline text is the largest thing on the page.

    It was the smallest: a claim in the model\'s words was set in bold at the
    top of the card, and the verbatim quote sat under it in a tinted box at
    body size, styled like a supporting detail. That is backwards. The model\'s
    paraphrase is the disposable part - it is what verify() would throw away -
    and the quote is the only text on screen that came out of a guideline.

    So the order is inverted and so is the weight. The quote is set in the
    display face at reading size, the paraphrase drops to a small line above it,
    and the citation sits under it in mono where a page number belongs. Nothing
    else on the page competes with it, which is the whole argument made as
    typography rather than as a caption.
    """
    strength = (f'<span class="cds-chip pine">{esc(claim["strength"])}</span>'
                if claim.get("strength") else "")
    notice = (f'<div class="cds-notice">{esc(claim["notice"])}</div>'
              if claim.get("notice") else "")
    return (
        f'<div class="cds-claim">'
        f'<div class="cds-claim-head"><span class="cds-claim-n">{index:02d}</span>'
        f'<span class="cds-claim-t">{esc(claim.get("text", ""))}</span></div>'
        f'<blockquote class="cds-quote">{esc(claim.get("excerpt", ""))}</blockquote>'
        f'<div class="cds-chips"><span class="cds-chip">'
        f'{esc(claim.get("citation", claim.get("chunk_id", "")))}</span>{strength}</div>'
        f'{notice}</div>')


def dropped_card(claim: dict) -> str:
    return (
        f'<div class="cds-dropped">'
        f'<div class="cds-claim-head">'
        f'<span class="cds-claim-t">{esc(claim.get("text", ""))}</span></div>'
        f'<div class="cds-why">dropped &middot; {esc(claim.get("why", ""))}</div></div>')


def caveats(items) -> str:
    rows = "".join(f'<li style="margin-bottom:.3rem">{esc(c)}</li>' for c in items)
    return ('<div class="cds-note"><b>Stated in the passages</b>'
            f'<ul style="margin:.4rem 0 0 1rem;padding:0">{rows}</ul></div>')


# ---------------------------------------------------------------- refusal
TIER_TITLE = {
    "R1": "Refused before retrieval \u2014 unsafe or urgent",
    "R2": "Refused on the evidence \u2014 nothing sufficient was found",
    "R3": "Refused on population \u2014 outside the indexed group",
    "R4": "Refused on scope \u2014 outside the frozen Day-1 topic",
}


def refusal(tier: str, message: str, reason: str) -> str:
    body = "".join(f"<p>{esc(part)}</p>" for part in message.split("\n\n") if part.strip())
    return (
        f'<div class="cds-refusal"><div class="cds-refusal-tier">{esc(tier)}</div>'
        f'<h3>{esc(TIER_TITLE.get(tier, "Refused"))}</h3>'
        f'{body}<div class="cds-why">{esc(reason)}</div></div>')


# ----------------------------------------------------------------- footer
def footer() -> str:
    return """
<div class="cds-foot">
  <b>Sources.</b> WHO HEARTS-D 2020 &middot; WHO 2018 second- and third-line medicines
  &middot; NICE NG28. WHO documents CC BY-NC-SA 3.0 IGO; NICE held locally under
  restricted handling, short attributed excerpts only.<br>
  <b>Limits.</b> One topic, three documents. The system quotes what those passages say and
  nothing else.<br>
  Built by <span class="sign">void</span> &middot; guideline-grounded, not diagnostic.
</div>"""

# ------------------------------------------------- fragments for the rail pages
def sub_head(text: str) -> str:
    return f'<div class="cds-subhead">{esc(text)}</div>'


def count_line(shown: int, total: int, needle: str = "") -> str:
    where = f' matching "{esc(needle)}"' if needle else ""
    return (f'<div class="cds-count">{shown} of {total} chunks{where}</div>')


def stat_row(stats) -> str:
    """Value and label. The third line each of these used to carry explained the
    label, which is what a label is for."""
    cells = "".join(
        f'<div class="cds-stat"><div class="cds-stat-v">{esc(v)}</div>'
        f'<div class="cds-stat-k">{esc(k)}</div></div>' for v, k, *_ in stats)
    return f'<div class="cds-ribbon flat">{cells}</div>'


def chunk_card(chunk) -> str:
    """An index entry, with every metadata field the schema stores.

    Deliberately shows the fields that are empty. A chunk with no strength
    label and no recommendation number is a real thing in this corpus, and
    hiding those rows would make the schema look more complete than it is.
    """
    chips = [f'<span class="cds-chip">{esc(p)}</span>' for p in chunk.populations]
    if chunk.strength:
        chips.append(f'<span class="cds-chip pine">strength: {esc(chunk.strength)}</span>')
    if chunk.rec_numbers:
        chips.append(f'<span class="cds-chip">rec {esc(", ".join(chunk.rec_numbers))}</span>')
    if chunk.restricted:
        chips.append('<span class="cds-chip clay">restricted &middot; local use only</span>')
    return (
        f'<div class="cds-ev">'
        f'<div class="cds-ev-top"><span class="cds-cid">{esc(chunk.chunk_id)}</span>'
        f'<span class="cds-where">{esc(chunk.section)} &middot; {esc(chunk.page_ref())}</span>'
        f'</div>'
        f'<div class="cds-passage">{esc(chunk.text)}</div>'
        f'<div class="cds-chips">{"".join(chips)}</div></div>')


TIERS = [
    ("R1", "Unsafe or urgent", "Blocked before the index is touched. The corpus does hold "
     "hypoglycaemia guidance and this refuses anyway.", "clay"),
    ("R2", "No sufficient evidence", "Decided on the scores, then again on the model's own "
     "topic judgement. The only tier decided after retrieval.", "amber"),
    ("R3", "Population outside the corpus", "Pregnancy, paediatric, type 1. The guidelines "
     "were not written for them.", "clay"),
    ("R4", "Outside the frozen scope", "Declared on Day 1, not discovered now: retinopathy, "
     "foot care, renal, lipids, IFG/IGT.", "clay"),
]


def tier_table() -> str:
    rows = "".join(
        f'<div class="cds-tier"><span class="cds-chip {tone}">{esc(code)}</span>'
        f'<div><div class="cds-tier-t">{esc(title)}</div>'
        f'<div class="cds-tier-n">{esc(note)}</div></div></div>'
        for code, title, note, tone in TIERS)
    return f'<div class="cds-tiers">{rows}</div>'


def classification(tier, reason: str, message: str, populations) -> str:
    if not tier:
        return ('<div class="cds-cleared"><b>In scope.</b> No tier fires. This question '
                'would go on to retrieval.</div>')
    pops = ("".join(f'<span class="cds-chip clay">{esc(p)}</span>' for p in populations)
            if populations else "")
    body = "".join(f"<p>{esc(part)}</p>" for part in message.split("\n\n") if part.strip())
    return (f'<div class="cds-refusal"><div class="cds-refusal-tier">{esc(tier)}</div>'
            f'<h3>{esc(reason)}</h3>{body}'
            f'<div class="cds-chips">{pops}</div>'
            f'<div class="cds-why">decided before retrieval &middot; the index was not '
            f'touched</div></div>')


def conversion(source: str, result: str, published: bool, arithmetic) -> str:
    tag = ("<span class=\"cds-chip pine\">published pair</span>" if published
           else "<span class=\"cds-chip\">calculated</span>")
    note = ("This is the number the guidelines print. The conversion factor gives "
            f"{arithmetic}, and the index carries the printed value."
            if published else
            "Not a value the guidelines list, so this is the factor applied directly.")
    return (f'<div class="cds-conv"><div class="cds-conv-line">{esc(source)}'
            f'<span class="cds-conv-arrow">&rarr;</span><b>{esc(result)}</b></div>'
            f'<div class="cds-chips">{tag}</div>'
            f'<div class="cds-conv-note">{esc(note)}</div></div>')


def query_rewrite(before: str, after: str) -> str:
    changed = before.strip() != after.strip()
    tail = ("" if changed else
            '<div class="cds-conv-note">No value in this question, so the query is '
            'passed through unchanged.</div>')
    return (f'<div class="cds-conv"><div class="cds-conv-k">as typed</div>'
            f'<div class="cds-conv-q">{esc(before)}</div>'
            f'<div class="cds-conv-k">as searched</div>'
            f'<div class="cds-conv-q">{esc(after)}</div>{tail}</div>')


def published_pairs(glucose: dict, hba1c: dict) -> str:
    g = "".join(f'<span class="cds-chip">{k:g} mmol/L = {v} mg/dL</span>'
                for k, v in sorted(glucose.items()))
    h = "".join(f'<span class="cds-chip">{k:g} % = {v} mmol/mol</span>'
                for k, v in sorted(hba1c.items()))
    return ('<div class="cds-conv"><div class="cds-conv-k">published pairs, indexed '
            'as printed</div>'
            f'<div class="cds-chips">{g}</div>'
            f'<div class="cds-chips" style="margin-top:.45rem">{h}</div></div>')


PIPELINE = [
    ("Safety", "safety.classify", "R1 unsafe &middot; R3 population &middot; R4 scope. "
     "Runs before the index is touched.", "clay"),
    ("Retrieval", "retrieve.Retriever", "Unit-normalised query &rarr; BM25 + dense &rarr; "
     "reciprocal rank fusion &rarr; population filter &rarr; top-k.", "pine"),
    ("Floor", "safety.out_of_domain", "R2, gate one: nothing cleared the similarity "
     "floor.", "amber"),
    ("Generation", "generate.generate", "The model returns claims with chunk ids and "
     "verbatim excerpts, never prose.", "pine"),
    ("Verification", "generate.verify", "Every excerpt is re-read against the chunk it "
     "cites. R2, gate two: the topic judgement.", "pine"),
]


def pipeline_diagram() -> str:
    rows = "".join(
        f'<div class="cds-layer"><div class="cds-layer-h">'
        f'<span class="cds-chip {tone}">{esc(name)}</span>'
        f'<span class="cds-layer-m">{esc(module)}</span></div>'
        f'<div class="cds-layer-n">{note}</div></div>'
        f'<div class="cds-layer-arrow">&darr;</div>'
        for name, module, note, tone in PIPELINE)
    return (f'<div class="cds-pipeline">{rows}'
            '<div class="cds-layer end"><div class="cds-layer-n">Answer, or a refusal '
            'with the tier that produced it. Nothing downstream can undo an upstream '
            'refusal.</div></div></div>')


DECISIONS = [
    ("Hybrid retrieval, not dense",
     "The content that matters here is numeric. \"7.0\", \"126\", \"6.1-6.9\" embed weakly "
     "against prose, and those values are what the near-miss questions turn on. BM25 "
     "matches them exactly, dense catches the paraphrase, fusion takes both."),
    ("Unit normalisation at ingestion",
     "Every value gets its counterpart appended to the chunk's searchable text, never to "
     "the quoted text, so citations stay verbatim. Published equivalences beat arithmetic."),
    ("Safety before retrieval",
     "R1 is decided before the vector store is touched. Serving an emergency instruction "
     "to an unverified user is wrong even where the corpus could ground it."),
    ("Citations are checked, not requested",
     "The model returns claims with excerpts; verify() re-reads each one against the chunk "
     "it cites and drops what is not there. Dropped claims are shown, not hidden."),
    ("Anchors, not chunk ids, as gold labels",
     "A label pinned to a chunk id rots silently when the chunker changes. An anchor that "
     "stops matching is printed as a miss, which is how a passage was found missing."),
]


def decisions() -> str:
    return "".join(
        f'<div class="cds-decision"><div class="cds-decision-t">{esc(title)}</div>'
        f'<div class="cds-decision-n">{esc(body)}</div></div>'
        for title, body in DECISIONS)


def kv_table(rows) -> str:
    body = "".join(f'<div class="cds-kv"><span>{esc(k)}</span><b>{esc(v)}</b></div>'
                   for k, v in rows)
    return f'<div class="cds-kvs">{body}</div>'


def status_panel(rows) -> str:
    """Sidebar system status. Every value is read from the system, never typed.

    A tone of "pine" also lights that row's dot, which is the one thing on the
    panel that moves: it marks the generation provider, and whether a key is
    actually loaded is the single fact most likely to differ from what everyone
    in the room assumes.
    """
    body = "".join(
        f'<div class="cds-status{" live" if tone == "pine" else ""}">'
        f'<span>{esc(k)}</span>'
        f'<b class="{tone}">{esc(v)}</b></div>' for k, v, tone in rows)
    return f'<div class="cds-statuses">{body}</div>'


def history_row(entry: dict) -> str:
    """One asked question and what the pipeline did with it.

    Carries the outcome, not the answer: re-reading an answer means re-running
    the question, and a stored answer would drift from what the system would
    say now if anything downstream changed.
    """
    refused = str(entry.get("outcome", "")).startswith("refused")
    tone = "clay" if refused else "pine"
    detail = (f'{entry.get("tier", "")} &middot; refused'
              if refused else
              f'{entry.get("claims", 0)} claims, {entry.get("dropped", 0)} dropped '
              f'&middot; {esc(entry.get("confidence", ""))} '
              f'&middot; {esc(entry.get("sources", ""))}')
    return (f'<div class="cds-hist"><span class="cds-chip {tone}">'
            f'{esc(entry.get("at", ""))}</span><div>'
            f'<div class="cds-hist-q">{esc(entry.get("question", ""))}</div>'
            f'<div class="cds-hist-m">{detail} &middot; {esc(entry.get("ms", 0))} ms</div>'
            f'</div></div>')
