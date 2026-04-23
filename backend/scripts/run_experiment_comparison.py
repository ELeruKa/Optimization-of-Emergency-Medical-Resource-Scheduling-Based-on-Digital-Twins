from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.analysis.comparison import AlgorithmCompareConfig, AlgorithmComparator


def main() -> None:
    cfg = AlgorithmCompareConfig(model='arima', total_ambulances=30)
    comparator = AlgorithmComparator(cfg)
    res = comparator.run(run_id='script_compare', save_outputs=True)

    print('Comparison completed')
    print('CSV:', res.output_csv)
    print('Convergence CSV:', res.output_curve_csv)
    print('Hypervolume CSV:', res.output_hv_curve_csv)
    print('Metric Figure:', res.output_metric_figure)
    print('Convergence Figure:', res.output_convergence_figure)
    print('Hypervolume Figure:', res.output_hv_figure)
    for row in res.metrics:
        print(
            row.algorithm,
            'avg_rt=', round(row.avg_response_min, 2),
            'util=', round(row.utilization_ratio, 3),
            'fair=', round(row.fairness_index, 3),
            'speed_iter=', round(row.convergence_speed_iter, 0),
            'hv=', round(row.hypervolume, 4),
        )


if __name__ == '__main__':
    main()
