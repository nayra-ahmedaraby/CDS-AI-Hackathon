"""Day 1: PDFs -> chunks.jsonl + embeddings.npy.

    python -m src.ingest --check      # verify the PDFs first (do this one first)
    python -m src.ingest              # every approved document in sources.json
    python -m src.ingest D1 D2        # named documents only

--check answers three questions before any parsing code runs: is there a real
text layer or do we need OCR, how many pages and what is the file hash, and do
the critical numbers survive extraction. That last one matters most - the
diagnostic table is the highest-value content in the corpus and the most
likely thing extraction mangles. Every citation and every Precision@K score
depends on it, so find out on Day 1, not Day 4.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter

import numpy as np

try:
    import pymupdf
except ImportError:
    try:
        import fitz as pymupdf
    except ImportError:
        sys.exit("PyMuPDF not installed.  pip install pymupdf")

import config
from . import chunking, retrieve, vector_store

# Repeated page furniture: strip it so it never becomes or dilutes a chunk.
NOISE = re.compile(r"^\s*(?:\d{1,3}|page \d+|WHO/UCN/NCD/20\.1|ISBN[\s\d-]+)\s*$", re.I)
SKIP_SECTIONS = re.compile(
    r"funding|acknowledg|declarations? of interest|conflicts? of interest|"
    r"abbreviations|contents|annex|appendix|references|contributors",
    re.I,
)

# Values the whole system hangs on. If extraction breaks them, nothing else works.
ANCHORS = {
    "D1": [(r"\b7[.,]0\b", "FPG threshold 7.0 mmol/L"),
           (r"\b126\b", "FPG threshold 126 mg/dL"),
           (r"\b11[.,]1\b", "2-h PG threshold 11.1 mmol/L"),
           (r"\b200\b", "2-h PG threshold 200 mg/dL"),
           (r"\b6[.,]5\s*%", "HbA1c threshold 6.5%"),
           (r"\b48\b", "HbA1c threshold 48 mmol/mol")],
    "D2": [(r"(?i)metformin", "metformin"),
           (r"(?i)sulfonylurea|sulphonylurea", "sulfonylurea (second-line)"),
           (r"(?i)human insulin", "human insulin"),
           (r"(?i)analogue", "insulin analogues"),
           (r"(?i)strong recommendation", "GRADE strength label"),
           (r"(?i)conditional|weak recommendation", "GRADE weak label")],
    "D3": [(r"1\.\d+\.\d+", "NICE recommendation numbering 1.x.x"),
           (r"(?i)HbA1c", "HbA1c references"),
           (r"(?i)SGLT2|SGLT-2", "SGLT2 inhibitors")],
}


def load_sources(only=(), include_pending=False) -> dict:
    registry = {k: v for k, v in json.loads(config.SOURCES_JSON.read_text()).items()
                if not k.startswith("_")}
    out = {}
    for doc_id, meta in registry.items():
        if only and doc_id not in only:
            continue
        if meta.get("status") != "approved" and not include_pending:
            print(f"[skip] {doc_id}: status={meta.get('status')} (--include-pending to override)")
            continue
        out[doc_id] = meta
    return out


_PRINTED = re.compile(r"(?m)^\s*(\d{1,3})\s*$")
_PRINTED_OF = re.compile(r"Page\s+(\d{1,3})\s+of", re.I)


def detect_page_offset(doc) -> int:
    """printed page number - PDF page index, by majority vote.

    Front matter is often unnumbered, so the two diverge: WHO 2018 prints 13 on
    the page a PDF reader calls 16. Citations must use the number a reader can
    see, so the offset is measured per document rather than assumed to be zero.
    """
    votes = Counter()
    for i in range(1, doc.page_count + 1):
        text = doc[i - 1].get_text("text")
        for found in _PRINTED.findall(text) + _PRINTED_OF.findall(text):
            if abs(int(found) - i) <= 8:            # ignore totals and stray figures
                votes[int(found) - i] += 1
    if not votes:
        return 0
    offset, agreed = votes.most_common(1)[0]
    return offset if agreed >= doc.page_count / 3 else 0


def repeated_lines(pages, threshold=0.3, min_pages=3) -> set[str]:
    """Lines printed on a large fraction of pages: running heads and footers.

    NOISE catches bare page numbers, but not a copyright footer. In NICE NG28
    the running head and the rights notice are 7% of all extracted text, and
    they sit inside the chunk body, not around it - so they dilute both the
    embedding and BM25, and the model can quote the copyright notice as an
    excerpt that verifies perfectly against its chunk.

    Frequency is the signal, not a pattern list: the same rule handles WHO's
    running head without knowing anything about WHO. A line has to appear on
    30% of pages to qualify, which no real content does - NG28's most repeated
    real sentence appears on 23 of 131 pages, well under the cutoff.
    """
    counts = Counter()
    for _, text in pages:
        for line in {" ".join(l.split()) for l in text.split("\n") if l.strip()}:
            counts[_furniture_key(line)] += 1
    cutoff = max(min_pages, int(len(pages) * threshold))
    return {key for key, n in counts.items() if n >= cutoff and len(key) < 200}


def _furniture_key(line: str) -> str:
    """Digits blanked, so "Page 102 of 131" and "Page 7 of 131" are one line.

    Without this the footer counts as 131 distinct lines, each appearing once,
    and the frequency rule never fires on the thing it was written for.
    """
    return re.sub(r"\d+", "#", " ".join(line.split()))


def _is_furniture(line: str, furniture: set[str]) -> bool:
    """Exact match, or a wrap variant of one.

    The same footer breaks across lines differently on different pages, so
    "...terms-" + "and-conditions#..." and "...terms-" + "conditions#..." are
    counted separately and each can fall under the cutoff. Containment catches
    the variant without lowering the threshold, which is what would start
    deleting real repeated sentences.
    """
    key = _furniture_key(line)
    if key in furniture:
        return True
    squashed = re.sub(r"[^a-z0-9]+", "", key.lower())
    if len(squashed) < 15:
        return False
    return any(len(f) >= 15 and (squashed in f or f in squashed)
               for f in (re.sub(r"[^a-z0-9]+", "", k.lower()) for k in furniture))


def read_pdf(path):
    doc = pymupdf.open(path)
    raw = [(i, page.get_text("text")) for i, page in enumerate(doc, start=1)]
    toc = doc.get_toc() or []
    offset = detect_page_offset(doc)
    doc.close()

    furniture = repeated_lines(raw)
    pages = [(i, "\n".join(ln for ln in text.split("\n")
                           if not NOISE.match(ln)
                           and not _is_furniture(ln, furniture)))
             for i, text in raw]
    return pages, toc, offset, furniture


# ------------------------------------------------------------------- --check
def check(sources) -> int:
    failed = 0
    for doc_id, meta in sources.items():
        path = config.ROOT / meta["local_path"]
        print(f"\n=== {doc_id}  {meta['title'][:60]}")
        if not path.exists():
            print(f"FAIL  missing file: {path}\n      download: {meta['source_url']}")
            failed += 1
            continue

        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        pages, _, offset, furniture = read_pdf(path)
        chars = sum(len(t) for _, t in pages) / max(len(pages), 1)
        print(f"OK    {len(pages)} pages, {path.stat().st_size / 1e6:.1f} MB, "
              f"sha256 {digest[:16]}...")
        print(f"{'OK   ' if offset == 0 else 'NOTE '} printed page = PDF index "
              f"{offset:+d}" + ("" if offset == 0 else
              "   <- citations use the printed number, PDF index shown alongside"))

        if chars < 200:
            print(f"FAIL  text layer looks empty ({chars:.0f} chars/page) - this PDF is "
                  "probably scanned. Check you downloaded the right file before OCR.")
            failed += 1
            continue
        print(f"OK    text layer present, {chars:.0f} chars/page, no OCR needed")
        if furniture:
            print(f"OK    {len(furniture)} repeated head/footer line(s) will be stripped")

        missing = []
        for pattern, label in ANCHORS.get(doc_id, []):
            found = [p for p, text in pages if re.search(pattern, text)]
            print(f"{'OK   ' if found else 'FAIL '} {label:<42} "
                  f"{'pages ' + ', '.join(map(str, found[:6])) if found else 'NOT FOUND'}")
            if not found:
                missing.append(label)

        if missing:
            failed += 1
            print(f"\n  {len(missing)} anchor(s) missing. Open the PDF and check whether the "
                  "value is genuinely absent or extraction mangled it (common in tables):\n"
                  f"    pdftotext -layout -f <page> -l <page> {meta['local_path']} -")
        else:
            print(f"OK    {doc_id} ready. Record pages and sha256 in sources.json.")

    print(f"\n{'FAILED: ' + str(failed) + ' document(s)' if failed else 'All documents verified.'}")
    return 1 if failed else 0


# -------------------------------------------------------------------- build
def build(sources, model_name, backend=None) -> None:
    all_chunks = []
    for doc_id, meta in sources.items():
        path = config.ROOT / meta["local_path"]
        if not path.exists():
            sys.exit(f"Missing PDF for {doc_id}: {path}\n  download: {meta['source_url']}")

        pages, toc, offset, furniture = read_pdf(path)
        chunks = chunking.chunk_pages(pages, {**meta, "page_offset": offset}, toc,
                                      target_tokens=config.CHUNK_TARGET_TOKENS,
                                      max_tokens=config.CHUNK_MAX_TOKENS,
                                      overlap_tokens=config.CHUNK_OVERLAP_TOKENS)
        chunks = [c for c in chunks if not SKIP_SECTIONS.search(c.section or "")]
        if not meta.get("redistributable", True):
            print(f"[{doc_id}] RESTRICTED SOURCE - {meta.get('licence', '')}\n"
                  f"[{doc_id}] {meta.get('handling', 'local read-only')}\n"
                  f"[{doc_id}] the PDF, this index and any extracted text stay local "
                  "(see .gitignore). Excerpts are capped and attributed at display time.")
        all_chunks += chunks
        if offset:
            print(f"[{doc_id}] page labels offset by {offset:+d}; citations show both")
        if furniture:
            print(f"[{doc_id}] stripped {len(furniture)} repeated line(s) of running "
                  f"head/footer: {sorted(furniture, key=len)[-1][:60]!r}...")
        with_units = sum(1 for c in chunks if c.search_text != f"{c.section} \n{c.text}")
        print(f"[{doc_id}] {len(pages)} pages -> {len(chunks)} chunks, "
              f"{len({c.section for c in chunks})} sections, {with_units} with unit aliases")

    print(f"[embed] {len(all_chunks)} chunks with {model_name}")
    embedder = retrieve.get_embedder(model_name)
    vectors = embedder.encode([c.search_text for c in all_chunks])

    config.INDEX_DIR.mkdir(parents=True, exist_ok=True)
    with (config.INDEX_DIR / "chunks.jsonl").open("w") as fh:
        for c in all_chunks:
            fh.write(json.dumps(c.to_dict()) + "\n")

    store = vector_store.get_store(backend)
    store.build([c.chunk_id for c in all_chunks], vectors,
                metadatas=[{"document": c.doc_id, "section": c.section,
                            "page": c.label_start, "restricted": c.restricted}
                           for c in all_chunks])
    print(f"[store] {store.name}: {store.count()} vectors")
    (config.INDEX_DIR / "index_meta.json").write_text(json.dumps({
        "embedding_model": getattr(embedder, "name", model_name),
        "n_chunks": len(all_chunks),
        "dim": int(vectors.shape[1]),
        "documents": sorted(sources),
        "restricted_documents": sorted(d for d, m in sources.items()
                                       if not m.get("redistributable", True)),
        "vector_store": store.name,
        "chunk_target_tokens": config.CHUNK_TARGET_TOKENS,
        "chunk_overlap_tokens": config.CHUNK_OVERLAP_TOKENS,
        # Bump this whenever tag_populations changes. retrieve.Retriever refuses
        # to filter on population metadata written by an older revision, because
        # a filter applied to stale tags removes the right chunks for the wrong
        # reason and nothing in the output says so.
        "population_tagging": config.POPULATION_TAGGING_REVISION,
    }, indent=2))
    print(f"[done] index written to {config.INDEX_DIR}")


def compare_stores(sources, model_name) -> int:
    """Do the two backends return the same scores? Anything else is a defect.

    Run before switching VECTOR_STORE, and after any change to how vectors are
    written. A backend swap that quietly shifts scores would move every metric
    in the report for a reason that has nothing to do with retrieval quality.
    """
    all_chunks = []
    for doc_id, meta in sources.items():
        pages, toc, offset, _ = read_pdf(config.ROOT / meta["local_path"])
        all_chunks += [c for c in chunking.chunk_pages(
            pages, {**meta, "page_offset": offset}, toc,
            target_tokens=config.CHUNK_TARGET_TOKENS,
            max_tokens=config.CHUNK_MAX_TOKENS,
            overlap_tokens=config.CHUNK_OVERLAP_TOKENS)
            if not SKIP_SECTIONS.search(c.section or "")]

    embedder = retrieve.get_embedder(model_name)
    vectors = embedder.encode([c.search_text for c in all_chunks])
    probes = embedder.encode(
        ["What fasting plasma glucose confirms diabetes?",
         "second-line treatment after metformin",
         "which type of insulin is recommended"], is_query=True)

    worst = vector_store.compare([c.chunk_id for c in all_chunks], vectors, probes)
    print(f"[compare] {len(all_chunks)} chunks, 3 probe queries")
    print(f"[compare] worst per-chunk score difference: {worst:.2e}")
    ok = worst < 1e-4
    print("[compare] " + ("backends agree - the swap is safe" if ok else
                          "BACKENDS DISAGREE - do not switch until this is understood"))
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("docs", nargs="*", help="document ids, e.g. D1 D2")
    ap.add_argument("--check", action="store_true", help="verify PDFs, do not index")
    ap.add_argument("--include-pending", action="store_true")
    ap.add_argument("--model", default=config.EMBEDDING_MODEL)
    ap.add_argument("--store", default=config.VECTOR_STORE, choices=["numpy", "chroma"])
    ap.add_argument("--compare-stores", action="store_true",
                    help="build both backends and print the worst score difference")
    args = ap.parse_args()

    docs = load_sources(args.docs, args.include_pending or args.check)
    if not docs:
        sys.exit("Nothing to do. Check sources.json statuses.")
    if args.compare_stores:
        sys.exit(compare_stores(docs, args.model))
    sys.exit(check(docs) if args.check else build(docs, args.model, args.store))
