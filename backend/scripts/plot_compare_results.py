from __future__ import annotations

import argparse
from pathlib import Path
import sys

import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.analysis.plotting import render_algorithm_compare_figures


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Render comparison figures from existing CSV files.')
    parser.add_argument('--run-id', required=True, help='run_id used in compare_<run_id>_*.csv')
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_id = args.run_id.strip()
    if not run_id:
        raise ValueError('run_id cannot be empty.')

    root = Path(__file__).resolve().parents[2]
    table_dir = root / 'outputs' / 'tables'
    metric_path = table_dir / f'compare_{run_id}_metrics.csv'
    curve_path = table_dir / f'compare_{run_id}_convergence.csv'
    hv_curve_path = table_dir / f'compare_{run_id}_hypervolume.csv'

    if not metric_path.exists():
        raise FileNotFoundError(f'Metric CSV not found: {metric_path}')
    if not curve_path.exists():
        raise FileNotFoundError(f'Convergence CSV not found: {curve_path}')
    if not hv_curve_path.exists():
        raise FileNotFoundError(f'Hypervolume CSV not found: {hv_curve_path}')

    metric_rows = pd.read_csv(metric_path).to_dict(orient='records')
    curve_rows = pd.read_csv(curve_path).to_dict(orient='records')
    hv_curve_rows = pd.read_csv(hv_curve_path).to_dict(orient='records')
    metric_fig, curve_fig, hv_fig = render_algorithm_compare_figures(
        run_id=run_id,
        metric_rows=metric_rows,
        curve_rows=curve_rows,
        hv_curve_rows=hv_curve_rows,
    )
    print('Figures rendered')
    print('Metric Figure:', metric_fig)
    print('Convergence Figure:', curve_fig)
    print('Hypervolume Figure:', hv_fig)


if __name__ == '__main__':
    main()
