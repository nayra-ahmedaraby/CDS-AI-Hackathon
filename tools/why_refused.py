"""Why did a question that should have been answered get refused?

    python tools/why_refused.py              # every over-refused positive
    python tools/why_refused.py Q12 Q15      # named questions

Reads eval/report.json and eval/eval_set.csv only. No index, no model, no API
call - so it runs in a second and cannot change the numbers it is explaining.

There are four ways a positive ends up refused, and they need four different
fixes. The fields already in report.json separate them:

    gold empty          the anchor matched no chunk. Either the passage is not
                        in the index, or the anchor text does not appear
                        verbatim. LABEL/INGESTION, not retrieval.
    r@5 == 0            the labelled passage never reached the top 5.
                        RETRIEVAL.
    r@5 > 0, no answer  the passage was retrieved and the floor rejected it
                        before generation ran. FLOOR (R2 gate 1).
    r@5 > 0, answer     the passage was retrieved, generation ran, and the
                        topic gate or an empty claim set refused.
                        TOPIC GATE (R2 gate 2).

The floor case is the one to check first, because the fix is a config number
and the fix for the others is not.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "eval" / "report.json"
EVAL_SET = ROOT / "eval" / "eval_set.csv"


def isnan(x) -> bool:
    return isinstance(x, float) and x != x


def diagnose(rec: dict) -> tuple[str, str, str]:
    """-> (verdict, what it means, where to look)"""
    if not rec.get("gold"):
        return ("LABEL / INGESTION",
                "No gold chunk resolved: the anchor text matched nothing in the "
                "index.",
                "Re-run and read the `[gold] MISS` lines printed above the report - "
                "they go to stdout, not into report.md. Then grep the anchor "
                "against the chunk text; if it is absent, the passage never got "
                "indexed (chunker), if it is present in a different form, the "
                "anchor is wrong (label).")

    r5 = rec.get("r@5")
    if isnan(r5):
        return ("UNSCORED", "Gold present but recall is NaN - inspect by hand.", "")

    if r5 == 0:
        return ("RETRIEVAL",
                f"The labelled passage is not in the top 5. Retrieved instead: "
                f"{', '.join(rec.get('retrieved', [])) or '(nothing)'}.",
                "Compare dense vs bm25 vs hybrid for this one question "
                "(`--ablate` per class), and check whether the question is "
                "phrased as a negation or a comparison - both embed weakly.")

    answered = bool(rec.get("answer_mode"))
    if not answered:
        return ("FLOOR (R2 gate 1)",
                "The right passage WAS retrieved and the similarity floor refused "
                "it before generation ran. The gate is too strict for this "
                "question, not the retriever.",
                "`python -m src.pipeline \"<the question>\"` prints the cosines on "
                "refusal. Compare the top score against SIMILARITY_FLOOR.")

    return ("TOPIC GATE (R2 gate 2)",
            f"The right passage was retrieved and generation ran "
            f"(`{rec['answer_mode']}`), then the answer came back with no "
            f"supported claims or covers_topic=False.",
            "This is a prompt/judgement failure, not a threshold. Look at the "
            "raw claims for this question before touching any config number.")


def main() -> int:
    if not REPORT.exists():
        print(f"no {REPORT.relative_to(ROOT)} - run `python -m src.evaluate` first")
        return 1

    records = json.loads(REPORT.read_text())
    questions = {}
    if EVAL_SET.exists():
        with EVAL_SET.open(newline="") as fh:
            questions = {r["id"]: r for r in csv.DictReader(fh) if r.get("id")}

    wanted = {a.upper() for a in sys.argv[1:]}
    if wanted:
        picked = [r for r in records if r["id"].upper() in wanted]
        missing = wanted - {r["id"].upper() for r in picked}
        for qid in sorted(missing):
            print(f"{qid}: not in report.json\n")
    else:
        picked = [r for r in records
                  if r.get("expected") == "answer_with_citation" and r.get("refused")]
        if not picked:
            print("No over-refusals in this report.")
            return 0
        print(f"{len(picked)} over-refused positive(s).\n")

    for rec in picked:
        row = questions.get(rec["id"], {})
        verdict, meaning, where = diagnose(rec)
        print(f"=== {rec['id']}  [{rec.get('class', '?')}]  tier={rec.get('tier')}  "
              f"refused={rec.get('refused')}")
        if row.get("question"):
            print(f"    Q: {row['question']}")
        if row.get("notes"):
            print(f"    note: {row['notes']}")
        print(f"    gold: {rec.get('gold') or '(none resolved)'}")
        print(f"    r@5={rec.get('r@5')}  p@5={rec.get('p@5')}  "
              f"answer_mode={rec.get('answer_mode') or '(none - never generated)'}")
        print(f"\n    -> {verdict}")
        print(f"       {meaning}")
        if where:
            print(f"       next: {where}")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
