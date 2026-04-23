from __future__ import annotations

import math


def _jains_fairness(values: list[float]) -> float:
    xs = [max(1e-9, float(v)) for v in values]
    den = len(xs) * sum(x * x for x in xs)
    return float((sum(xs) ** 2) / den) if den > 0 else 0.0


def _district_response_fairness(
    district_response_times: dict[str, list[float]] | None,
    horizon_minutes: int,
) -> float | None:
    if not district_response_times:
        return None

    district_mean_response: list[float] = []
    penalty_response = max(1.0, float(horizon_minutes))
    for times in district_response_times.values():
        valid_times = [max(0.0, float(t)) for t in times if math.isfinite(float(t))]
        if valid_times:
            district_mean_response.append(sum(valid_times) / len(valid_times))
        else:
            district_mean_response.append(penalty_response)

    if not district_mean_response:
        return None

    # Lower response time means higher service accessibility.
    access_scores = [1.0 / max(1e-6, rt) for rt in district_mean_response]
    return _jains_fairness(access_scores)


def compute_metrics(
    response_times: list[float],
    served_calls: int,
    horizon_minutes: int,
    total_ambulances: int,
    district_response_times: dict[str, list[float]] | None = None,
) -> dict[str, float]:
    if not response_times:
        return {
            'avg_response_min': float(horizon_minutes),
            'max_response_min': float(horizon_minutes),
            'utilization_ratio': 0.0,
            'fairness_index': 0.0,
        }

    avg_rt = sum(response_times) / len(response_times)
    max_rt = max(response_times)

    # Approximate utilization using served calls and mean service time.
    mean_service = min(45.0, max(20.0, avg_rt + 12.0))
    busy_minutes = served_calls * mean_service
    capacity = max(1.0, total_ambulances * horizon_minutes)
    util = min(1.0, busy_minutes / capacity)

    fairness = _district_response_fairness(district_response_times, horizon_minutes)
    if fairness is None:
        fairness = 1.0 / (1.0 + math.sqrt(max(0.0, max_rt - avg_rt)))

    return {
        'avg_response_min': float(avg_rt),
        'max_response_min': float(max_rt),
        'utilization_ratio': float(util),
        'fairness_index': float(max(0.0, min(1.0, fairness))),
    }
