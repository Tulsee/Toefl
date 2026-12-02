"""Official score arithmetic (ETS reporting rules) and CEFR labels.

ETS reports each section and the overall score from 1 to 6 in half bands. The overall
score is the mean of the four section bands, rounded to the nearest half band, with
quarter values rounding up (5.25 -> 5.5). Integer arithmetic avoids float surprises.
"""

from __future__ import annotations

CEFR_BY_BAND = [
    (6.0, "C2"),
    (5.0, "C1"),
    (4.0, "B2"),
    (3.0, "B1"),
    (2.0, "A2"),
    (1.0, "A1"),
]


def _to_half_units(band: float) -> int:
    units = band * 2
    if abs(units - round(units)) > 1e-9 or not 2 <= round(units) <= 12:
        raise ValueError("Section bands must be between 1.0 and 6.0 in steps of 0.5.")
    return round(units)


def overall_band(reading: float, listening: float, writing: float, speaking: float) -> float:
    total = sum(_to_half_units(b) for b in (reading, listening, writing, speaking))
    # mean in half units = total / 4; round half up
    return ((total + 2) // 4) / 2


def cefr_for(band: float) -> str:
    for threshold, label in CEFR_BY_BAND:
        if band >= threshold:
            return label
    return "A1"
