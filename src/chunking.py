"""Section-aware chunking.

A chunk is citable when it knows its section and its page. Sections come from
the PDF bookmarks when the document has them (WHO PDFs do), and from heading
detection when it does not.

The rest is metadata the later layers need: population tags (R3 filter),
GRADE strength (faithfulness scoring), recommendation numbers (exact citation
ground truth).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict

from . import units


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    doc_title: str
    section: str
    page_start: int
    page_end: int
    text: str                    # verbatim - this is what gets quoted
    search_text: str             # text + unit aliases + section, for indexing
    populations: list[str] = field(default_factory=list)
    strength: str | None = None  # strong | conditional | None
    rec_numbers: list[str] = field(default_factory=list)
    licence: str = ""
    attribution: str = ""
    restricted: bool = False     # non-redistributable source (NICE)
    page_offset: int = 0         # printed page number - PDF page index

    @property
    def label_start(self) -> int:
        return self.page_start + self.page_offset

    @property
    def label_end(self) -> int:
        return self.page_end + self.page_offset

    @property
    def has_label(self) -> bool:
        """Front matter has no printed number at all.

        Applying an offset of -3 to PDF page 1 produces "p. -2", which is worse
        than no number: it looks like a bug because it is one. Cover pages,
        title pages and the inside front matter are cited by PDF index only.
        """
        return self.label_start >= 1

    def page_ref(self) -> str:
        """The page as a reader should be told it, printed number first."""
        if not self.has_label:
            pdf = (f"PDF p. {self.page_start}" if self.page_start == self.page_end
                   else f"PDF pp. {self.page_start}-{self.page_end}")
            return f"front matter, {pdf}"
        pages = (f"p. {self.label_start}" if self.page_start == self.page_end
                 else f"pp. {self.label_start}-{self.label_end}")
        if not self.page_offset:
            return pages
        pdf = (f"PDF p. {self.page_start}" if self.page_start == self.page_end
               else f"PDF pp. {self.page_start}-{self.page_end}")
        return f"{pages} ({pdf})"

    def to_dict(self):
        return asdict(self)

    def cite(self) -> str:
        # Cite the number printed on the page, not the PDF index. WHO 2018 runs
        # three unnumbered cover pages, so its index is three ahead of what a
        # reader sees - a citation to "p. 16" sends them to a page the document
        # calls 13. Both are shown where they differ, so either way of opening
        # the file lands on the evidence.
        # Where a document numbers its recommendations, that number is tighter
        # ground truth than a section title.
        rec = f", rec {', '.join(self.rec_numbers)}" if self.rec_numbers else ""
        return f"{self.doc_title} - {self.section}{rec}, {self.page_ref()}"

# --- pattern tables
# "3.1 Hypoglycaemic agents ..." or "3. Recommendations". A single-level
# number must carry its dot, or every table row starting "2 diabetes ..."
# becomes a section. The title must start with a letter, which keeps the
# GRADE evidence tables ("0.04 OOO", "289 (1 RCT)") out.
_NUMBERED = re.compile(r"^(?:\d{1,2}(?:\.\d{1,2}){1,3}\.?|\d{1,2}[.)]|\d{1,2}\t)\s*([A-Za-z].{0,80})$")
_ALLCAPS = re.compile(r"^[A-Z][A-Z0-9 ,'&/()-]{6,70}$")
# A recommendation number is a line-start number introducing a sentence:
# "1. Give a sulfonylurea ..." (WHO) or "1.6.5 Offer standard-release ..."
# (NICE). Requiring the capital letter after it is what keeps section numbers
# and effect estimates out - "0.12%, 95% CI" and "3.1.2 Rationale" no longer
# qualify, and those were being printed in citations as recommendation numbers.
_REC_NUM = re.compile(
    r"^[ \t]*(?:(\d{1,2}(?:\.\d{1,2}){1,2})\.?|(\d{1,2})[.)])"
    r"(?:[ \t]+|[ \t]*\r?\n[ \t]*)(?=[A-Z])", re.M)   # NICE prints the number on its own line

# Structural headings that carry neither a number nor capitals. These are
# exactly the sections ingest.SKIP_SECTIONS drops, so failing to detect them is
# expensive: undetected, a 30-page bibliography inherits the last real section
# title and is indexed as guideline text.
_BOILERPLATE = re.compile(
    r"^(references|bibliography|annexe?s?|appendix|appendices|acknowledge?ments?|"
    r"contents|table of contents|abbreviations|glossary|contributors|funding|"
    r"declarations? of interest|conflicts? of interest)\b.{0,70}$", re.I)

# Plain-text titles with neither number nor capitals. Whole-line match only:
# "Executive summary" is a heading, "Executive summary of the evidence" is not.
_FRONT_MATTER = re.compile(
    r"\s*(executive summary|foreword|preface|summary|introduction|background|"
    r"methods|scope|recommendations|key recommendations)\s*", re.I)

_STRENGTH = [(re.compile(r"strong\s+recommendation|recommendation:\s*strong|\(strong", re.I), "strong"),
             (re.compile(r"conditional\s+recommendation|weak\s+recommendation|\(conditional|\(weak", re.I), "conditional")]

# "non-pregnant" contains "pregnant". Without the lookbehind, WHO 2018's own
# title - "in non-pregnant adults with diabetes mellitus" - tags its chunks as
# pregnancy content, which is the exact opposite of what the document says and
# feeds the R3 filter a lie.
_POPULATIONS = [(re.compile(r"(?<!non-)(?<!non )pregnan\w*|gestational|antenatal|obstetric",
                            re.I), "pregnancy"),
                (re.compile(r"child\w*|paediatric|pediatric|adolescen\w*|infant|under 18", re.I), "paediatric"),
                (re.compile(r"type\s*1\s*diabet\w*|\bT1DM\b", re.I), "type1"),
                (re.compile(r"type\s*2\s*diabet\w*|\bT2DM\b", re.I), "type2")]


def rec_numbers(text: str) -> list[str]:
    """Recommendation numbers only, in document order.

    Sorted by position, not alphabetically: "10" must not come before "2" in a
    citation. A chunk carrying more than five is a table of contents, not a
    recommendation, so it gets none.
    """
    out: list[str] = []
    for m in _REC_NUM.finditer(text):
        num = m.group(1) or m.group(2)
        if num not in out:
            out.append(num)
    return out if len(out) <= 5 else []


def detect_strength(text: str) -> str | None:
    return next((label for rx, label in _STRENGTH if rx.search(text)), None)


def tag_populations(text: str, doc_defaults: list[str]) -> list[str]:
    """Tag each chunk on its own text. Never inherit blindly: D2 carries type 1
    insulin recommendations inside a mostly type 2 document."""
    found = {label for rx, label in _POPULATIONS if rx.search(text)}
    if not found:
        return list(doc_defaults)

    # The type-1 downgrade belongs to documents that carry both types. D2 does,
    # and inside it a passage about type 1 insulin genuinely is not type 2 text.
    # D1 and D3 do not: they are type 2 documents end to end, and a passage that
    # merely distinguishes type 1 from type 2 is still type 2 guidance.
    #
    # Applied to D1 the rule mislabelled D1-c011 - Table 3, the diagnostic
    # cut-offs, the single most-cited passage in the corpus and the Day-5 demo
    # query - as type-1-only, because the paragraph above the table names type 1
    # while the words "type 2" fall in the previous chunk. Anything filtering on
    # these tags would then have dropped the corpus's headline evidence.
    dual_type_document = {"type1", "type2"} <= set(doc_defaults)
    if dual_type_document and "type1" in found and "type2" not in found:
        return sorted(found | {"adult"})     # type-1-only text must not inherit type2

    inherited = set(doc_defaults) - ({"type1", "type2"} if dual_type_document else set())
    if "pregnancy" in found:
        # A chunk about pregnancy cannot also be non-pregnant text. Keeping the
        # inherited tag would let it through the in-scope filter, which is the
        # one thing R3 exists to prevent.
        inherited.discard("non-pregnant")
    return sorted(found | inherited)


def is_heading(line: str, mid_block: bool = False) -> bool:
    """Conservative on purpose. A false positive mislabels every citation under
    it; a false negative just means one chunk keeps the section above.

    mid_block=True is the stricter form used when scanning inside a paragraph:
    only numbered headings count there. ALL-CAPS is trusted at the start of a
    block but not inside one, because D1's treatment algorithm is drawn as
    boxes ("BEGIN METFORMIN", "REVIEW IN 3 MONTHS") that extract as caps lines
    mid-paragraph and are not sections.
    """
    line = line.strip()
    if not (3 <= len(line) <= 90) or line.endswith((".", ";", ",", ":", ")")) or line[-1:].isdigit():
        return False
    if _FRONT_MATTER.fullmatch(line):
        return True                  # plain-text front-matter title
    if _BOILERPLATE.match(line):
        return True                  # trusted anywhere: this is what we skip on
    if _ALLCAPS.match(line):
        return not mid_block
    # A numbered heading is short and label-like. "4. Final Evaluation (Day 5):
    # Live presentation and" is a wrapped sentence, not a heading.
    # The limit is 12 words, not 8: "3.1 Hypoglycaemic agents for second-line
    # treatment in type 2 diabetes" is 10 and is a real heading. At 8 it was
    # missed, and everything under it inherited the section above - which is
    # how the second-line recommendation ended up filed under "2.6 Funding".
    return bool(_NUMBERED.match(line)) and len(line.split()) <= 12 and ": " not in line


def split_at_headings(para: str) -> list[tuple[str | None, str]]:
    """Cut a paragraph block at any heading line inside it.

    PDF extraction glues a heading to the text around it whenever the source
    has no blank line between them, so checking only the first line of a block
    misses headings that sit mid-block. Returns (heading, body) segments;
    exactly one of the two is set in each.
    """
    out: list[tuple[str | None, str]] = []
    buf: list[str] = []
    for i, line in enumerate(para.split("\n")):
        if is_heading(line, mid_block=i > 0):
            if buf:
                out.append((None, "\n".join(buf)))
                buf = []
            out.append((line.strip(), ""))
        else:
            buf.append(line)
    if buf:
        out.append((None, "\n".join(buf)))
    return out


# --- splitting
def tokens(text: str) -> int:
    """Rough estimate. Chunk sizing does not need a real tokeniser."""
    return int(len(text.split()) * 1.3)


def paragraphs(page_text: str) -> list[str]:
    """Blank-line paragraphs. Consecutive non-blank lines stay glued, so a
    threshold is never separated from its table row label."""
    blocks, buf = [], []
    for line in page_text.split("\n"):
        if line.strip():
            buf.append(line.rstrip())
        elif buf:
            blocks.append("\n".join(buf))
            buf = []
    if buf:
        blocks.append("\n".join(buf))
    return blocks


def split_long(para: str, limit: int) -> list[str]:
    """Break an oversized block at sentences, then hard on word count. Needed
    because many PDFs extract a whole page as one block with no blank lines -
    without this the size cap never fires and one chunk swallows three
    sections."""
    if tokens(para) <= limit:
        return [para]
    words_per_chunk = int(limit / 1.3)
    out, buf = [], []
    for piece in re.split(r"(?<=[.!?])\s+|\n", para):
        words = piece.split()
        while len(words) > words_per_chunk:          # one monstrous line
            out.append(" ".join(words[:words_per_chunk]))
            words = words[words_per_chunk:]
        if not words:
            continue
        if buf and tokens(" ".join(buf + words)) > limit:
            out.append(" ".join(buf))
            buf = []
        buf += words
    if buf:
        out.append(" ".join(buf))
    return out


def sections_by_page(toc) -> dict[int, str]:
    """PyMuPDF TOC entries are (level, title, page). Deepest entry on a page
    wins, so a subsection beats its chapter title."""
    out = {}
    for level, title, page in toc or []:
        title = " ".join(title.split())
        # NICE lists every recommendation number in its bookmarks. "1.2.7" is a
        # true reference but a poor section label, and it would override the
        # titled entry for the same page. Recommendation numbers live in
        # rec_numbers; the section keeps the human-readable title.
        if title.replace(".", "").isdigit() and page in out:
            continue
        if page not in out or level >= 2:
            out[page] = title
    return out


def chunk_pages(pages, doc_meta, toc=None, target_tokens=500,
                max_tokens=700, overlap_tokens=80, min_tokens=60):
    """pages: [(page_number, text)], 1-based. Returns a list of Chunk."""
    doc_id = doc_meta["id"]
    defaults = doc_meta.get("populations", [])
    toc_map = sections_by_page(toc)
    numbered = doc_meta.get("section_style") == "numbered_recommendations"

    chunks: list[Chunk] = []
    buf: list[str] = []          # text blocks waiting to be flushed
    span: list[int] = []         # pages those blocks came from
    section = doc_meta.get("title", "Document")
    carry_only = False           # buffer holds nothing but overlap text

    def flush():
        nonlocal buf, span, carry_only
        body, pages_used, was_carry = "\n\n".join(buf).strip(), list(span), carry_only
        buf, span, carry_only = [], [], False
        if not pages_used or len(body) < 40 or was_carry:
            return                                   # page furniture, or overlap only

        # A fragment this small cannot answer anything on its own - a stranded
        # heading, a caption. Fold it into the previous chunk, but never across
        # a section boundary: that produces the right page under the wrong
        # section, which the citation metric scores as zero.
        if (tokens(body) < min_tokens and chunks
                and chunks[-1].doc_id == doc_id and chunks[-1].section == section):
            prev = chunks[-1]
            prev.text += "\n\n" + body
            prev.page_end = max(prev.page_end, max(pages_used))
            prev.search_text = " \n".join([prev.section, prev.text] + units.unit_aliases(prev.text))
            prev.populations = tag_populations(prev.text, defaults)
            prev.strength = prev.strength or detect_strength(prev.text)
            return

        chunks.append(Chunk(
            chunk_id=f"{doc_id}-c{len(chunks) + 1:03d}",
            doc_id=doc_id,
            doc_title=doc_meta.get("title", doc_id),
            section=section,
            page_start=min(pages_used),
            page_end=max(pages_used),
            text=body,
            search_text=" \n".join([section, body] + units.unit_aliases(body)),
            populations=tag_populations(body, defaults),
            strength=detect_strength(body),
            rec_numbers=rec_numbers(body) if numbered else [],
            page_offset=int(doc_meta.get("page_offset", 0)),
            licence=doc_meta.get("licence", ""),
            attribution=doc_meta.get("attribution_string", ""),
            restricted=not doc_meta.get("redistributable", True),
        ))

    for page_no, page_text in pages:
        if page_no in toc_map:                       # bookmark boundary
            flush()
            section = toc_map[page_no]

        for para in paragraphs(page_text):
            for heading, body in split_at_headings(para):
                if heading is not None:
                    flush()                          # close the old section cleanly
                    section = heading
                    continue
                if not body.strip():
                    continue

                for block in split_long(body, target_tokens):
                    if buf and tokens("\n\n".join(buf + [block])) > target_tokens:
                        # Walk back through the buffered blocks collecting the
                        # overlap, and keep the pages those words actually came
                        # from. Taking the last block's page instead attributes
                        # carried text to the wrong page whenever the tail
                        # reaches back over a page break - one chunk in the WHO
                        # corpus cited page 20 for a sentence printed on 19.
                        need, tail, tail_pages = int(overlap_tokens / 1.3), [], []
                        for prev_block, prev_page in zip(reversed(buf), reversed(span)):
                            words = prev_block.split()
                            tail = words[max(len(words) - (need - len(tail)), 0):] + tail
                            tail_pages.insert(0, prev_page)
                            if len(tail) >= need:
                                break
                        flush()
                        if tail:
                            buf, carry_only = [" ".join(tail)], True
                            span = sorted(set(tail_pages))
                    buf.append(block)
                    span.append(page_no)
                    carry_only = False               # real content, not just overlap
                    if tokens("\n\n".join(buf)) > max_tokens:
                        flush()

    flush()
    return chunks
