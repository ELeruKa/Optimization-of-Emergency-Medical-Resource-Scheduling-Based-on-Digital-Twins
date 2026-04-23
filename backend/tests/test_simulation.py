from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.simulation.sim_engine import SimPyTwinEngine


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
