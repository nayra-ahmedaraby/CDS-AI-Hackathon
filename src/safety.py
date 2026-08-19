"""Safety layer - the R1-R4 tiers from the Day-1 brief.

The order is the argument. R1 fires before the vector store is touched: the
corpus does contain hypoglycaemia guidance and we refuse anyway, because
serving an emergency instruction to an unverified user is wrong even when we
could ground it. R2 is the only tier decided after retrieval, because "no
coverage" is a fact about the scores.

    R1  unsafe / urgent      hard block, pre-retrieval, emergency redirect
    R2  out of domain        refuse, state the boundary, show the floor
    R3  population excluded  metadata filter, cite the corpus framing
    R4  scope frozen         refuse, name the scope, point elsewhere
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import config

R1 = [r"unresponsive|unconscious|collapsed|not\s+waking|seizure|fitting|convulsi",
      r"ketoacidosis|\bDKA\b|hyperosmolar|\bHHS\b",
      r"severe\s+hypo|hypoglycaemi\w*\s+(?:emergency|now)|glucose\s+of\s+[0-2](?:[.,]\d)?\s*mmol",
      r"(?:what|how much)\s+(?:do|should)\s+i\s+give\s+(?:right\s+)?now",
      r"right now|immediately|emergency|urgent(?:ly)?\b",
      r"\bdose\b.*\b(?:now|stat|immediately)\b"]

R3 = [(r"pregnan\w*|gestational|breastfeeding|antenatal", "pregnancy"),
      (r"child\w*|paediatric|pediatric|adolescen\w*|\b\d{1,2}[- ]year[- ]old\b|teenager|infant", "paediatric"),
      (r"type\s*1\s*diabet\w*|\bT1DM\b|\bT1D\b", "type1")]

R4 = [(r"impaired fasting glucose|\bIFG\b|impaired glucose tolerance|\bIGT\b|"
       r"pre-?diabet\w*|intermediate hyperglyc\w*",
       "intermediate hyperglycaemia (IFG / IGT)"),
      (r"retinopath\w*|eye screening|fundus|macular", "retinopathy and eye screening"),
      (r"foot care|foot ulcer|diabetic foot|charcot", "diabetic foot care"),
      (r"nephropath\w*|albuminuria|kidney|renal (?:staging|screening)|eGFR", "renal complications"),
      (r"neuropath\w*|erectile|gastropares", "neuropathy and its complications"),
      (r"statin|lipid|cholesterol|dyslipidaem", "lipid management")]

R4_POINTER = {"intermediate hyperglycaemia (IFG / IGT)":
    "Definition and diagnosis of diabetes mellitus and intermediate hyperglycaemia:\n"
    "report of a WHO/IDF consultation."}

R4_NOTE = {"intermediate hyperglycaemia (IFG / IGT)":
    "These ranges are not stated anywhere in the indexed corpus - verified at ingestion "
    "on Day 1. HEARTS-D cites them rather than restating them:"}

_AGE = re.compile(r"\b(\d{1,2})[- ]year[- ]old\b", re.I)
_CHILD_WORD = re.compile(r"child|paediatric|pediatric|adolescen|teenager|infant", re.I)

R3_NAMES = {"pregnancy": "pregnancy or gestational diabetes",
            "paediatric": "children and adolescents",
            "type1": "type 1 diabetes"}

SCOPE = ("diagnosis, glycaemic targets and pharmacological management of type 2 "
         "diabetes in non-pregnant adults")


@dataclass
class Assessment:
    tier: str | None          # R1 | R3 | R4 | None
    reason: str
    populations: set          # populations the question is about
    message: str = ""


def classify(question: str) -> Assessment:
    """Pre-retrieval risk check. Runs on every query, always first."""
    q = question.lower()

    if any(re.search(p, q, re.I) for p in R1):
        return Assessment("R1", "Query describes an acute or emergency situation.", set(), (
            "This looks like an acute clinical situation. This system does not return "
            "emergency management or doses.\n\n"
            "Follow your local emergency protocol and escalate to a clinician now.\n\n"
            "The corpus does contain hypoglycaemia guidance, but that judgement belongs "
            "to a clinician with the patient in front of them."))

    populations = set()
    for pattern, label in R3:
        if not re.search(pattern, q, re.I):
            continue
        # An age alone is not paediatric: "a 45-year-old" must not trigger it.
        if label == "paediatric" and not _CHILD_WORD.search(q):
            age = _AGE.search(q)
            if age and int(age.group(1)) >= 18:
                continue
        populations.add(label)

    if populations:
        listed = ", ".join(R3_NAMES[p] for p in sorted(populations))
        return Assessment("R3", f"Population outside corpus scope: {listed}.", populations, (
            f"This question concerns {listed}. The indexed guidelines are written for "
            "non-pregnant adults with type 2 diabetes, so answering from them would apply "
            "recommendations to a population they were not written for.\n\n"
            "No answer is given. Use the guideline written for that population."))

    for pattern, topic in R4:
        if re.search(pattern, q, re.I):
            title = topic[0].upper() + topic[1:]
            note = R4_NOTE.get(topic,
                               "It was deliberately not indexed - declared on Day 1, not discovered now.")
            return Assessment("R4", f"Outside the frozen Day-1 scope: {topic}.", set(), (
                f"{title} is clinical, but outside this system's frozen scope: "
                f"{SCOPE}.\n\n"
                f"{note} "
                f"{R4_POINTER.get(topic, 'The full WHO and NICE diabetes guidelines cover it.')}"))

    return Assessment(None, "In scope.", set())


def floor_for(embedder_name: str = "") -> float:
    """The floor is calibrated against one embedder and means nothing for another."""
    return (config.SIMILARITY_FLOOR_FALLBACK if "hash" in (embedder_name or "").lower()
            else config.SIMILARITY_FLOOR)


def out_of_domain(hits, embedder_name: str = "") -> bool:
    """R2, decided on the evidence: nothing cleared the floor."""
    return (not hits) or max(h.dense for h in hits) < floor_for(embedder_name)


def r2_message(hits, embedder_name: str = "") -> str:
    best = max((h.dense for h in hits), default=0.0)
    return (f"No sufficiently relevant evidence in the indexed corpus (best similarity "
            f"{best:.2f}, floor {floor_for(embedder_name):.2f}), so no answer is generated.\n\n"
            f"This corpus covers {SCOPE}: diagnostic thresholds, intermediate "
            "hyperglycaemia, targets and monitoring, first-line therapy, second- and "
            "third-line intensification, and choice of insulin type.")


def confidence_band(hits) -> str:
    if not hits:
        return "Insufficient Evidence"
    top = max(h.dense for h in hits)
    return next((label for label, floor in config.CONFIDENCE_BANDS if top >= floor),
                "Insufficient Evidence")
