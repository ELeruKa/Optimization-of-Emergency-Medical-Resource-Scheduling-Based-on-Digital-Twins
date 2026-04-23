from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.twin.loop_runner import loop_runner


def main() -> None:
    result = loop_runner.run_cycle(model='arima')
    print('cycle_id=', result.cycle_id)
    print('feedback_triggered=', result.feedback_triggered)
    print('note=', result.note)
    print('avg_response_min=', result.simulation.metrics.avg_response_min)
    print('max_response_min=', result.simulation.metrics.max_response_min)


if __name__ == '__main__':
    main()
