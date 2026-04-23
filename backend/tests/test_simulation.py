from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.simulation.sim_engine import SimPyTwinEngine
from app.simulation.metrics import compute_metrics


def test_simulation_response_metrics():
    engine = SimPyTwinEngine()
    res = engine.run(
        horizon_minutes=30,
        district_demand_per_hour={'浦东新区': 10, '黄浦区': 6},
        ambulance_allocation={'浦东新区': 6, '黄浦区': 4},
        bed_allocation={'浦东新区': 60, '黄浦区': 40},
    )
    assert res.metrics.avg_response_min >= 0
    assert 0 <= res.metrics.utilization_ratio <= 1


def test_fairness_uses_district_response_balance():
    balanced = compute_metrics(
        response_times=[10, 10, 10, 10],
        served_calls=4,
        horizon_minutes=60,
        total_ambulances=4,
        district_response_times={'A': [10, 10], 'B': [10, 10]},
    )
    uneven = compute_metrics(
        response_times=[5, 20],
        served_calls=2,
        horizon_minutes=60,
        total_ambulances=4,
        district_response_times={'A': [5], 'B': [20]},
    )
    missed_district = compute_metrics(
        response_times=[5],
        served_calls=1,
        horizon_minutes=60,
        total_ambulances=4,
        district_response_times={'A': [5], 'B': []},
    )

    assert balanced['fairness_index'] == 1.0
    assert uneven['fairness_index'] < balanced['fairness_index']
    assert missed_district['fairness_index'] < uneven['fairness_index']
