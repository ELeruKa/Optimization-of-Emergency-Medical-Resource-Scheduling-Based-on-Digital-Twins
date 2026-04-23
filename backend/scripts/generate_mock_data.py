"""Generate hourly simulated EMS calls for city districts.

This script creates undergraduate-feasible synthetic data while preserving
rush-hour and night low-demand temporal patterns.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    np.random.seed(42)
    out_path = Path(__file__).resolve().parents[2] / 'data' / 'raw' / 'ems_calls_timeseries.csv'
    out_path.parent.mkdir(parents=True, exist_ok=True)

    districts = ['浦东新区', '黄浦区', '徐汇区', '静安区', '闵行区']
    hours = pd.date_range('2026-01-01 00:00:00', periods=24 * 14, freq='h')

    rows = []
    for ts in hours:
        hour = ts.hour
        base = 6 + 3 * np.sin((hour / 24) * 2 * np.pi)
        if 7 <= hour <= 9 or 17 <= hour <= 20:
            base += 2.5
        for district in districts:
            district_scale = {
                '浦东新区': 1.35,
                '黄浦区': 1.10,
                '徐汇区': 1.00,
                '静安区': 0.95,
                '闵行区': 1.15,
            }[district]
            noise = np.random.normal(0, 1.2)
            calls = max(0, int(round((base * district_scale) + noise)))
            rows.append({'timestamp': ts, 'district': district, 'calls': calls})

    pd.DataFrame(rows).to_csv(out_path, index=False, encoding='utf-8-sig')
    print(f'Generated: {out_path}')


if __name__ == '__main__':
    main()
