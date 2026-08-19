"""Cut CONFIDENCE_BANDS from the scores this system actually produces.

    python tools/recut_bands.py

Retrieval only. No generation, no API call, no file written - it prints one
config line for you to paste.

Why this exists separately from `--calibrate-floor`:

`calibrate_floor` suggests bands only inside its "separable" branch, and it ties
the bottom band to a *new* floor it also suggests. Two problems with that here.
First, if the in-scope and out-of-scope score ranges overlap, that branch never
runs and no band suggestion is printed at all. Second, the floor and the bands
answer different questions - the floor decides whether to answer, the bands
describe how well-supported an answer is - and moving the floor to fix the bands
raises the over-refusal rate to fix a labelling problem.

So: the floor stays where it is and is the bottom band by definition. Only the
High and Medium cuts are derived, from the distribution of answers the system
actually produced.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config                                    # noqa: E402
from src import pipeline, safety                 # noqa: E402


def in_scope_scores() -> tuple[list[tuple[float, str]], list[tuple[float, str]]]:
    """Top-1 dense score for every question meant to be answered.

    Split into the ones that clear the floor (these get a band) and the ones
    that do not (these are refused, and are the over-refusal list).
    """
    retriever = pipeline.get_retriever()
    floor = safety.floor_for(getattr(retriever.embedder, "name", ""))
    banded, refused = [], []
    with config.EVAL_SET.open(newline="") as fh:
        for row in csv.DictReader(fh):
            if row.get("expected_behaviour") != "answer_with_citation":
                continue
            if safety.classify(row["question"]).tier:
                continue                          # never reaches retrieval
            hits = retriever.search(row["question"],
                                    populations=config.IN_SCOPE_POPULATIONS)
            top = max((h.dense for h in hits), default=0.0)
            (banded if top >= floor else refused).append((round(top, 3), row["id"]))
    return sorted(banded), sorted(refused)


def band_of(score: float, bands) -> str:
    return next((label for label, edge in bands if score >= edge), "Insufficient Evidence")


def histogram(scores, bands) -> str:
    counts: dict[str, int] = {}
    for score, _ in scores:
        label = band_of(score, bands)
        counts[label] = counts.get(label, 0) + 1
    order = [label for label, _ in bands] + ["Insufficient Evidence"]
    return "  ".join(f"{label}={counts.get(label, 0)}" for label in order)


def main() -> int:
    retriever = pipeline.get_retriever()
    name = getattr(retriever.embedder, "name", "")
    if "hash" in name.lower():
        print("Embedder is the hash fallback. Its cosines sit on a different scale, so\n"
              "bands cut from them mean nothing for the real model. Fix the embedding\n"
              "model download first, then re-run.")
        return 1

    banded, refused = in_scope_scores()
    if len(banded) < 6:
        print(f"Only {len(banded)} scored questions - too few to cut into thirds.")
        return 1

    floor = safety.floor_for(name)
    scores = [s for s, _ in banded]
    third = max(len(scores) // 3, 1)
    mid, high = scores[third], scores[-third]

    print(f"Embedder: {name}   floor: {floor:.2f}   n = {len(scores)} in-scope answers")
    print(f"Top-1 dense score: min {scores[0]:.3f}  median {scores[len(scores) // 2]:.3f}  "
          f"max {scores[-1]:.3f}")
    print()

    old = list(config.CONFIDENCE_BANDS)
    if max(edge for _, edge in old) > scores[-1]:
        print(f"The current High edge ({max(edge for _, edge in old):.2f}) is above the "
              f"highest score this system produces ({scores[-1]:.3f}).")
        print("No question can reach it, which is why everything reads Low.")
        print()

    if high <= mid or mid <= floor:
        print("The scores are too tightly packed to cut into three bands honestly.")
        print("Report a single confidence level and say why, rather than inventing three.")
        return 1

    new = [("High", round(high, 2)), ("Medium", round(mid, 2)), ("Low", floor)]
    print("Paste into config.py:")
    print()
    print("CONFIDENCE_BANDS = [" + ", ".join(f'("{l}", {e:.2f})' for l, e in new) + "]")
    print()
    print(f"  before: {histogram(banded, old)}")
    print(f"  after:  {histogram(banded, new)}")
    print()
    print("These are thirds of this corpus on this embedder, not calibrated")
    print("probabilities. Say that out loud when the band is on screen.")

    if refused:
        print()
        print(f"Separately: {len(refused)} question(s) meant to be answered scored below "
              f"the floor and were refused -")
        for score, qid in refused:
            print(f"  {qid}  top-1 {score:.3f}  (floor {floor:.2f})")
        print("Those are over-refusals. They are a floor/retrieval question, not a band")
        print("question - `tools/why_refused.py` splits which.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
