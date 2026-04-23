from dataclasses import dataclass


@dataclass
class EmsSystemModel:
    """Simplified city-level EMS model for undergraduate digital twin prototype."""

    districts: list[str]
    total_ambulances: int
    total_beds: int


@dataclass
class OptimizationObjectives:
    """Multi-objective set required by thesis proposal."""

    avg_response_weight: float = 0.4
    max_response_weight: float = 0.3
    utilization_weight: float = 0.15
    fairness_weight: float = 0.15
