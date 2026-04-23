from __future__ import annotations

import math


def compute_metrics(response_times: list[float], served_calls: int, horizon_minutes: int, total_ambulances: int) -> dict[str, float]:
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

    fairness = 1.0 / (1.0 + math.sqrt(max(0.0, max_rt - avg_rt)))

    return {
        'avg_response_min': float(avg_rt),
        'max_response_min': float(max_rt),
        'utilization_ratio': float(util),
        'fairness_index': float(max(0.0, min(1.0, fairness))),
    }
