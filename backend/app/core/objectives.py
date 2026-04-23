from __future__ import annotations

import math


def jains_fairness(values: list[float]) -> float:
    """Compute fairness for district-level response/access equity."""
    xs = [max(1e-9, float(v)) for v in values]
    num = sum(xs) ** 2
    den = len(xs) * sum(x * x for x in xs)
    return float(num / den) if den > 0 else 0.0


def estimate_response_time_minutes(demand: float, ambulances: int, beds: int) -> float:
    """Lightweight response-time proxy for optimization fitness.

    Lower when ambulance and bed supply per demand is sufficient.
    """
    demand = max(0.1, demand)
    ambulances = max(1, ambulances)
    beds = max(1, beds)
    mobility_term = 18.0 * (demand / ambulances)
    handoff_term = 8.0 * (demand / beds)
    congestion_penalty = 5.0 * math.log1p(max(0.0, demand - ambulances))
    return float(max(3.0, mobility_term + handoff_term + congestion_penalty))
