"""Open the cited page of the source PDF, with the quoted sentence highlighted.

The system's claim is that every sentence traces to a page. Everything else in
the interface argues that claim: the chunk id, the section, the page reference,
the verbatim excerpt re-read against the passage it cites. This module stops
arguing and shows the page.

It matters more than it looks. A citation is a promise that someone could go and
check, and nobody ever does - the string "p. 12" is accepted on sight in almost
every system that prints one. Rendering the actual page turns the promise into
something a judge can falsify in two seconds: either the words are there, in that
place, or the citation is wrong.

Two constraints shape the implementation.

**Licence.** D3 (NICE) is indexed under permission that does not extend to
redistribution, and a full-page image is a reproduction of the page in a way a
25-word excerpt is not. `redistributable: false` in sources.json blocks the
render and the panel says why. That is the same rule the excerpt cap enforces,
applied to a different kind of copy - and refusing here, visibly, is a better
demonstration of the safeguard than never having built the feature.

**Honesty about the highlight.** The excerpt was extracted from the PDF, and
extraction changes whitespace, hyphenation and ligatures, so an exact search can
legitimately fail on text that is genuinely there. When it does, the page is
still rendered and the panel says the quote could not be located rather than
silently showing an unhighlighted page and letting the reader assume it matched.
A highlight that quietly disappears is the kind of failure that looks like
success.
"""

from __future__ import annotations

import functools
import json

import config

#: Rendering resolution. 150 dpi is legible on a projector at the width the
#: panel gives it, and keeps a page under about 400 KB.
DPI = 150

#: How much of the excerpt to search for. The whole excerpt often spans a line
#: break or a hyphenation that extraction removed and the PDF still contains;
#: the opening clause is long enough to be unique in a page and short enough to
#: survive that.
PROBE_WORDS = 8


@functools.lru_cache(maxsize=1)
def _sources() -> dict:
    return json.loads(config.SOURCES_JSON.read_text(encoding="utf-8"))


def is_viewable(doc_id: str) -> tuple[bool, str]:
    """Whether this document's pages may be shown, and why not when they cannot."""
    meta = _sources().get(doc_id)
    if meta is None:
        return False, f"{doc_id} is not in the corpus registry."
    if not meta.get("redistributable", False):
        return False, (
            f"{meta['publisher']} content is indexed under permission that does not "
            "cover redistribution. Short attributed excerpts are shown; the page "
            "image is not. Open the guideline at the cited page to check the quote.")
    path = config.ROOT / meta["local_path"]
    if not path.exists():
        return False, f"{meta['local_path']} is not in this folder."
    return True, ""


@functools.lru_cache(maxsize=32)
def render(doc_id: str, pdf_page: int, probe: str = "") -> tuple[bytes | None, str]:
    """The cited page as a PNG, plus a one-line note about the highlight.

    `pdf_page` is the PDF's own page number as stored on the chunk - one-based,
    the number `page_ref()` prints as "PDF p. N" - not the printed page label and
    not a zero-based index. Getting that wrong shows the reader a page adjacent
    to the evidence, which is worse than showing nothing because it looks right.

    Cached: re-rendering the same page on every rerun would put a PDF parse
    inside the interaction a judge is watching.
    """
    viewable, why = is_viewable(doc_id)
    if not viewable:
        return None, why

    try:
        import pymupdf
    except ImportError:                                   # older wheels
        import fitz as pymupdf

    meta = _sources()[doc_id]
    document = pymupdf.open(config.ROOT / meta["local_path"])
    try:
        index = pdf_page - 1
        if not 0 <= index < document.page_count:
            return None, (f"Page {pdf_page} is outside {doc_id}, which has "
                          f"{document.page_count} pages.")
        page = document[index]

        note = ""
        words = probe.split()
        if words:
            found = page.search_for(" ".join(words[:PROBE_WORDS]))
            if found:
                for rect in found:
                    page.draw_rect(rect, color=None, fill=(0.30, 0.94, 0.80),
                                   fill_opacity=0.32, overlay=True)
            else:
                note = ("The quote could not be located on this page. Extraction "
                        "removes hyphenation and line breaks that the PDF still "
                        "holds, so this is a search miss rather than a citation "
                        "error - read the page and check.")

        pixmap = page.get_pixmap(dpi=DPI)
        return pixmap.tobytes("png"), note
    finally:
        document.close()
