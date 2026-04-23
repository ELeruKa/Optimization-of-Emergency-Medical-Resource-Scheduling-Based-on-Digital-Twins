"""Generate a more complex EMS dataset for stress-testing prediction/optimization/simulation.

Outputs:
1) ems_calls_timeseries_complex.csv (compatible with current backend input schema)
2) ems_calls_events_complex.csv (event-level enriched table for advanced experiments)
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import random

import numpy as np
import pandas as pd


@dataclass
class DistrictProfile:
    base: float
    density_factor: float
    accident_factor: float


def daily_pattern(hour: int) -> float:
    # Night low, rush-hour peaks, late-evening moderate
    base = 0.65 + 0.45 * np.sin((hour / 24.0) * 2 * np.pi - np.pi / 2)
    rush = 0.0
    if 7 <= hour <= 10:
        rush += 0.35
    if 17 <= hour <= 21:
        rush += 0.40
    return max(0.2, base + rush)


def weather_multiplier(temp_c: float, rain_mm: float) -> float:
    # More calls in heavy rain / extreme heat
    m = 1.0
    if rain_mm >= 8:
        m += 0.30
    elif rain_mm >= 3:
        m += 0.15
    if temp_c >= 35:
        m += 0.12
    if temp_c <= 0:
        m += 0.08
    return m


def holiday_multiplier(is_holiday: int) -> float:
    return 1.18 if is_holiday else 1.0


def build_holiday_dates() -> set[pd.Timestamp]:
    # Synthetic holiday set for 2025-11 ~ 2026-02 period
    ds = set()
    for d in pd.date_range('2025-12-31', '2026-01-02', freq='D'):
        ds.add(pd.Timestamp(d).normalize())
    for d in pd.date_range('2026-02-16', '2026-02-22', freq='D'):
        ds.add(pd.Timestamp(d).normalize())
    return ds


def main() -> None:
    np.random.seed(20260416)
    random.seed(20260416)

    root = Path(__file__).resolve().parents[2]
    out_dir = root / 'data' / 'raw'
    out_dir.mkdir(parents=True, exist_ok=True)

    calls_out = out_dir / 'ems_calls_timeseries_complex.csv'
    events_out = out_dir / 'ems_calls_events_complex.csv'

    districts = {
        '浦东新区': DistrictProfile(base=12.0, density_factor=1.30, accident_factor=1.15),
        '黄浦区': DistrictProfile(base=8.5, density_factor=1.05, accident_factor=1.00),
        '徐汇区': DistrictProfile(base=7.5, density_factor=1.00, accident_factor=0.95),
        '静安区': DistrictProfile(base=7.0, density_factor=0.95, accident_factor=0.92),
        '闵行区': DistrictProfile(base=9.0, density_factor=1.12, accident_factor=1.08),
        '杨浦区': DistrictProfile(base=7.8, density_factor=1.02, accident_factor=1.02),
        '普陀区': DistrictProfile(base=7.2, density_factor=0.98, accident_factor=0.97),
        '闸北区': DistrictProfile(base=8.6, density_factor=1.08, accident_factor=1.04),
    }

    start = pd.Timestamp('2025-11-20 00:00:00')
    periods = 24 * 90  # 90 days hourly
    hours = pd.date_range(start=start, periods=periods, freq='h')

    holiday_dates = build_holiday_dates()

    # Pre-generate weather time series (city-wide) with mild temporal continuity
    temp_series = []
    rain_series = []
    prev_temp = 10.0
    prev_rain = 0.0
    for ts in hours:
        seasonal = 8 + 6 * np.sin((ts.dayofyear / 365.0) * 2 * np.pi)
        prev_temp = 0.85 * prev_temp + 0.15 * (seasonal + np.random.normal(0, 3))
        rain_shock = max(0.0, np.random.gamma(shape=1.2, scale=1.8) - 1.0)
        prev_rain = max(0.0, 0.5 * prev_rain + 0.5 * rain_shock)
        temp_series.append(float(prev_temp))
        rain_series.append(float(prev_rain))

    # Random major incidents affecting selected district-hour blocks
    major_incidents = {}
    for _ in range(22):
        t = random.choice(hours)
        d = random.choice(list(districts.keys()))
        duration = random.randint(1, 3)
        intensity = random.uniform(1.25, 1.9)
        for k in range(duration):
            major_incidents[(t + pd.Timedelta(hours=k), d)] = intensity

    calls_rows = []
    event_rows = []

    for idx, ts in enumerate(hours):
        hour = ts.hour
        dow = ts.dayofweek
        is_weekend = 1 if dow >= 5 else 0
        is_holiday = 1 if ts.normalize() in holiday_dates else 0
        temp_c = temp_series[idx]
        rain_mm = rain_series[idx]

        global_mult = daily_pattern(hour) * weather_multiplier(temp_c, rain_mm) * holiday_multiplier(is_holiday)
        weekend_mult = 1.08 if is_weekend else 1.0

        for district, prof in districts.items():
            incident_mult = major_incidents.get((ts, district), 1.0)

            mean_calls = (
                prof.base
                * prof.density_factor
                * prof.accident_factor
                * global_mult
                * weekend_mult
                * incident_mult
            )

            # Add district-specific noise + over-dispersion
            noise = np.random.normal(0, 1.8)
            lam = max(0.2, mean_calls + noise)
            calls = int(np.random.poisson(lam))
            calls = max(0, calls)

            calls_rows.append(
                {
                    'timestamp': ts,
                    'district': district,
                    'calls': calls,
                }
            )

            event_rows.append(
                {
                    'timestamp': ts,
                    'district': district,
                    'calls': calls,
                    'is_weekend': is_weekend,
                    'is_holiday': is_holiday,
                    'temperature_c': round(temp_c, 2),
                    'rain_mm': round(rain_mm, 2),
                    'hour_of_day': hour,
                    'day_of_week': dow,
                    'major_incident_factor': round(float(incident_mult), 3),
                }
            )

    calls_df = pd.DataFrame(calls_rows)
    events_df = pd.DataFrame(event_rows)

    calls_df.to_csv(calls_out, index=False, encoding='utf-8-sig')
    events_df.to_csv(events_out, index=False, encoding='utf-8-sig')

    print(f'Generated: {calls_out}')
    print(f'Generated: {events_out}')
    print(f'Rows (calls): {len(calls_df)}')
    print(f'Rows (events): {len(events_df)}')
    print(f'Districts: {calls_df.district.nunique()}')
    print(f'Time range: {calls_df.timestamp.min()} ~ {calls_df.timestamp.max()}')


if __name__ == '__main__':
    main()
