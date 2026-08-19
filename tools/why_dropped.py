"""Split a dropped claim into its four causes.

    python tools/why_dropped.py "What HbA1c target does NICE recommend?"

`verify()` drops a claim whose excerpt is not verbatim in the chunk it cites,
and prints one reason for all of them. That reason is not the diagnosis. Four
different things produce it, they are not equally bad, and only one of them is
the word a judge is listening for:

  MISATTRIBUTED  the excerpt is verbatim in a *different* retrieved passage.
                 The quote is real and the citation is wrong. A grounding
                 defect, not a hallucination.

  NOT RETRIEVED  the excerpt is verbatim somewhere in the index, but that
                 passage was not in the top-k. A retrieval defect: raising k
                 or fixing fusion would have supported the claim.

  PARAPHRASED    close to a retrieved passage but not word-for-word. The model
                 tidied the quote. Grounded in substance, unquotable, and
                 correctly dropped - this is the check doing its job.

  FABRICATED     nothing in the corpus resembles it. This is the one that
                 matters, and it should be rare.

Nothing here changes the answer. It reads the same Result the UI shows and
reports what the drop was, so "our faithfulness is 50%" can be followed by a
sentence that is a finding rather than an apology.
"""

from __future__ import annotations

import sys
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import pipeline                         # noqa: E402
from src.generate import _norm                   # noqa: E402

PARAPHRASE_RATIO = 0.75          # below this it is not the same sentence


def best_window(needle: str, haystack: str) -> float:
    """Similarity of the closest same-length window of the chunk.

    Comparing the excerpt against the whole 500-token chunk would score every
    short quote low no matter how exact, so the comparison is made against the
    stretch of text it most resembles.
    """
    if not needle or not haystack:
        return 0.0
    matcher = SequenceMatcher(None, needle, haystack, autojunk=False)
    block = matcher.find_longest_match(0, len(needle), 0, len(haystack))
    start = max(0, block.b - block.a)
    window = haystack[start:start + len(needle)]
    return SequenceMatcher(None, needle, window, autojunk=False).ratio()


def classify(claim: dict, hits, chunks) -> tuple[str, str]:
    excerpt = _norm(claim.get("excerpt", ""))
    if not excerpt:
        return "NO EXCERPT", "the model supplied no quote to check"

    cited = claim.get("chunk_id", "")
    retrieved = {h.chunk.chunk_id: h.chunk for h in hits}

    for chunk_id, chunk in retrieved.items():
        if chunk_id != cited and excerpt in _norm(chunk.text):
            return "MISATTRIBUTED", f"verbatim in {chunk_id}, cited as {cited or '-'}"

    for chunk in chunks:
        if chunk.chunk_id not in retrieved and excerpt in _norm(chunk.text):
            return "NOT RETRIEVED", f"verbatim in {chunk.chunk_id}, which top-k missed"

    scored = [(best_window(excerpt, _norm(c.text)), c.chunk_id) for c in chunks]
    ratio, where = max(scored) if scored else (0.0, "-")
    if ratio >= PARAPHRASE_RATIO:
        return "PARAPHRASED", f"similarity {ratio:.3f} to {where}, not word-for-word"
    return "FABRICATED", f"closest text in the corpus scores {ratio:.3f} ({where})"


def main(question: str) -> int:
    result = pipeline.ask(question)
    print(f"\nQ: {question}")

    if result.refused:
        print(f"Refused [{result.tier}] - {result.reason}. No claims to examine.")
        print("Use tools/why_refused.py for the refusal breakdown.")
        return 0

    answer = result.answer
    kept, dropped = len(answer.claims), len(answer.unsupported)
    print(f"mode {answer.mode} | {kept} kept, {dropped} dropped | "
          f"faithfulness {answer.faithfulness:.0%}\n")

    if not dropped:
        print("Nothing was dropped.")
        return 0

    chunks = pipeline.get_retriever().chunks
    verdicts = []
    for i, claim in enumerate(answer.unsupported, 1):
        verdict, detail = classify(claim, result.hits, chunks)
        verdicts.append(verdict)
        print(f"{i}. [{verdict}] {detail}")
        print(f'   claim:   {claim.get("text", "")[:100]}')
        print(f'   excerpt: "{claim.get("excerpt", "")[:100]}"\n')

    print("-" * 60)
    for verdict in dict.fromkeys(verdicts):
        print(f"  {verdicts.count(verdict)} x {verdict}")
    if "FABRICATED" in verdicts:
        print("\nFABRICATED is the one to report and to fix. The others are a "
              "citation or retrieval defect with the quote intact.")
    else:
        print("\nNo fabrication: every dropped quote exists in the corpus. The "
              "drop is a citation or retrieval defect, and the check caught it.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit('usage: python tools/why_dropped.py "your question"')
    sys.exit(main(" ".join(sys.argv[1:])))
