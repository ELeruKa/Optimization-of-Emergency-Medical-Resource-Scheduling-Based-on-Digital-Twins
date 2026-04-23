from pathlib import Path
import sys

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.twin.loop_runner import ClosedLoopRunner


def _first_prediction_value(response, district: str) -> float:
    point = next(item for item in response.prediction.points if item.district == district)
    return float(point.predicted_calls)


def test_loop_runner_advances_prediction_window():
    runner = ClosedLoopRunner()

    first = runner.run_cycle(model='ma')
    second = runner.run_cycle(model='ma')

    assert first.prediction.history_cutoff is not None
    assert second.prediction.history_cutoff is not None
    assert second.prediction.history_cutoff > first.prediction.history_cutoff
    assert min(point.timestamp for point in second.prediction.points) > min(
        point.timestamp for point in first.prediction.points
    )


def test_loop_runner_applies_shock_to_prediction_points():
    baseline_runner = ClosedLoopRunner()
    baseline = baseline_runner.run_cycle(model='ma')

    shocked_runner = ClosedLoopRunner()
    shocked_runner.inject_event('浦东新区', intensity=2.0, duration_cycles=2)
    shocked = shocked_runner.run_cycle(model='ma')

    assert shocked.active_shocks['浦东新区'] == pytest.approx(2.0)
    assert _first_prediction_value(shocked, '浦东新区') == pytest.approx(
        _first_prediction_value(baseline, '浦东新区') * 2.0,
        rel=1e-6,
    )
