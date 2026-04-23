from __future__ import annotations

from app.core.objectives import estimate_response_time_minutes, jains_fairness


def evaluate_allocation(
    demand_by_district: dict[str, float],
    ambulance_allocation: dict[str, int],
    bed_allocation: dict[str, int],
) -> dict[str, float]:
    """Objective calculator for MOPSO.

    Minimize avg/max response time, maximize utilization and fairness.
    We transform max objectives by negating them for unified minimization.
    """
    districts = list(demand_by_district.keys())
    response = []
    utilization = []

    for d in districts:
        demand = float(demand_by_district[d])
        amb = int(ambulance_allocation.get(d, 0))
        bed = int(bed_allocation.get(d, 0))
        rt = estimate_response_time_minutes(demand, amb, bed)
        response.append(rt)

        cap = max(1, amb + bed)
        util = min(1.0, demand / cap)
        utilization.append(util)

    fairness = jains_fairness([1.0 / max(1e-6, r) for r in response])

    return {
        'avg_response': float(sum(response) / max(1, len(response))),
        'max_response': float(max(response) if response else 0.0),
        'neg_utilization': float(-sum(utilization) / max(1, len(utilization))),
        'neg_fairness': float(-fairness),
    }


def weighted_score(objs: dict[str, float]) -> float:
    """Scalar helper for selecting one deployable solution from Pareto set."""
    return (
        0.4 * objs['avg_response']
        + 0.3 * objs['max_response']
        + 0.15 * objs['neg_utilization']
        + 0.15 * objs['neg_fairness']
    )
