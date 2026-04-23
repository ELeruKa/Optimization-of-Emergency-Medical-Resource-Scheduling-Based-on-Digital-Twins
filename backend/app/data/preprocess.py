import pandas as pd


def clean_hourly_calls(df: pd.DataFrame) -> pd.DataFrame:
    """Clean and regularize hourly demand to support short-term prediction models."""
    out = df.copy()
    out = out.dropna(subset=['timestamp', 'district'])
    out['calls'] = out['calls'].clip(lower=0)
    out['timestamp'] = pd.to_datetime(out['timestamp']).dt.floor('h')
    out = out.groupby(['timestamp', 'district'], as_index=False)['calls'].sum()
    return out.sort_values(['district', 'timestamp']).reset_index(drop=True)


def pivot_district_series(df: pd.DataFrame) -> pd.DataFrame:
    """Convert long-format demand into wide matrix (timestamp x district)."""
    return (
        df.pivot(index='timestamp', columns='district', values='calls')
        .fillna(0)
        .sort_index()
    )
