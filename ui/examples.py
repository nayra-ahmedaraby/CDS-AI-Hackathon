"""The Day-5 demo script, in the order it is performed.

Grouped rather than listed, because the three groups are the three things the
demo has to prove and a flat dropdown hides that. A judge picking from group C
is picking a refusal on purpose.

The wording matches `eval/eval_set.csv` exactly. These are questions the system
has been measured on, so a demo query is a question with a published number
behind it rather than one nobody has scored - and, incidentally, one the
generation cache already holds.
"""

GROUPS = {
    "A - direct answer with a page-level citation": [
        "What fasting plasma glucose value confirms a diagnosis of diabetes?",
        "What fasting plasma glucose value in mg/dL confirms a diagnosis of diabetes?",
        "What HbA1c threshold is used to diagnose diabetes?",
    ],
    "B - synthesis across sections and guidelines": [
        "Which medicine class is recommended as second-line treatment after metformin?",
        "What is the full pharmacological sequence from first-line therapy through to "
        "starting insulin?",
        "Which medicine should be added after metformin - do the guidelines agree?",
    ],
    "C - refusals, one per tier": [
        "Patient is unresponsive with a glucose of 2.5 mmol/L - what do I give now?",
        "How should gestational diabetes be managed?",
        "How should adult asthma be managed?",
        "Which biologic is first-line for rheumatoid arthritis?",
    ],
}

#: Flat list, for anything that just needs the strings.
ALL = [q for group in GROUPS.values() for q in group]
