from __future__ import annotations

import random

from app.simulation.dispatcher import sample_call_location
from app.simulation.entities import CallEvent


def generate_calls(district_demand_per_hour: dict[str, float], horizon_minutes: int) -> list[CallEvent]:
    """Generate emergency call arrivals from predicted rates for simulation horizon."""
    events: list[CallEvent] = []
    for district, demand_per_hour in district_demand_per_hour.items():
        expected = max(0.0, demand_per_hour) * (horizon_minutes / 60.0)
        n_calls = max(0, int(round(random.gauss(expected, max(1.0, expected * 0.25)))))
        for _ in range(n_calls):
            t = random.uniform(0, horizon_minutes)
            lng, lat = sample_call_location(district)
            events.append(CallEvent(district=district, call_time=t, lng=lng, lat=lat))

    events.sort(key=lambda x: x.call_time)
    return events
