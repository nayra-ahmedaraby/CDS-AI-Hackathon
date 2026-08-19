"""mmol/L <-> mg/dL and % <-> mmol/mol.

Embeddings treat "7.0 mmol/L" and "126 mg/dL" as unrelated strings, so asking
in the other unit gets you worse evidence for the same question. Fix: at
ingestion we append the other unit to each chunk's *searchable* text, and do
the same to the query. The quoted text is never touched, so citations stay
verbatim.

Published pairs beat arithmetic: the guideline prints 140 mg/dL for
7.8 mmol/L; the conversion factor gives 140.5. We index what the guideline
says, and only calculate for values it does not list.
"""

import re

GLUCOSE_FACTOR = 18.0182
GLUCOSE = {2.2: 40, 2.5: 45, 3.0: 54, 3.9: 70, 5.6: 100, 6.1: 110, 6.9: 125,
           7.0: 126, 7.8: 140, 10.0: 180, 11.0: 199, 11.1: 200, 13.9: 250}
HBA1C = {5.7: 39, 6.0: 42, 6.5: 48, 7.0: 53, 7.5: 58, 8.0: 64, 8.5: 69, 9.0: 75}

_MMOL_L = re.compile(r"(\d+[.,]?\d*)\s*mmol\s*/\s*l\b", re.I)
_MG_DL = re.compile(r"(\d+[.,]?\d*)\s*mg\s*/\s*dl\b", re.I)
_MMOL_MOL = re.compile(r"(\d+[.,]?\d*)\s*mmol\s*/\s*mol\b", re.I)
_PERCENT = re.compile(r"(\d+[.,]?\d*)\s*%")
_IS_A1C = re.compile(r"hba1c|a1c|glycated|glycosylated", re.I)


def mmol_to_mgdl(v):
    return GLUCOSE.get(v) or round(v * GLUCOSE_FACTOR)


def mgdl_to_mmol(v):
    return {b: a for a, b in GLUCOSE.items()}.get(v) or round(v / GLUCOSE_FACTOR, 1)


def pct_to_mmolmol(v):
    return HBA1C.get(v) or round((v - 2.15) * 10.929)


def mmolmol_to_pct(v):
    return {b: a for a, b in HBA1C.items()}.get(v) or round(v / 10.929 + 2.15, 1)


def unit_aliases(text: str) -> list[str]:
    """Counterpart phrasing for every value in `text`.

    >>> unit_aliases("fasting plasma glucose >= 7.0 mmol/L")
    ['7.0 mmol/L = 126 mg/dL']
    """
    out = []

    def add(alias):
        if alias not in out:
            out.append(alias)

    # "7,0" -> "7.0", and "7.0" must not collapse to "7": the eval set and the
    # guideline both write the trailing zero.
    def src(raw):
        return raw.replace(",", ".").strip()

    def val(raw):
        return float(raw.replace(",", "."))

    for m in _MMOL_L.finditer(text):
        add(f"{src(m.group(1))} mmol/L = {mmol_to_mgdl(val(m.group(1)))} mg/dL")
    for m in _MG_DL.finditer(text):
        add(f"{src(m.group(1))} mg/dL = {mgdl_to_mmol(val(m.group(1))):.1f} mmol/L")
    for m in _MMOL_MOL.finditer(text):
        add(f"{src(m.group(1))} mmol/mol = {mmolmol_to_pct(val(m.group(1))):.1f} %")

    # A percentage is only HbA1c if the text is about HbA1c. Otherwise
    # "95% CI" would produce a nonsense alias.
    if _IS_A1C.search(text):
        for m in _PERCENT.finditer(text):
            v = val(m.group(1))
            if 4.0 <= v <= 15.0:
                add(f"{src(m.group(1))} % HbA1c = {pct_to_mmolmol(v)} mmol/mol")
    return out


def normalise_query(question: str) -> str:
    """Same treatment for the query, so either unit finds either phrasing."""
    aliases = unit_aliases(question)
    return question + " (" + "; ".join(aliases) + ")" if aliases else question
