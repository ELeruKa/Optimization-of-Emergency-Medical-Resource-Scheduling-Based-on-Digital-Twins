from pathlib import Path

import pandas as pd


REQUIRED_COLUMNS = {'timestamp', 'district', 'calls'}


def resolve_data_path(path: str | Path) -> Path:
    """Resolve dataset path robustly across different startup working directories."""
    raw = Path(path)
    if raw.is_absolute():
        return raw
    if raw.exists():
        return raw.resolve()

    project_root = Path(__file__).resolve().parents[3]
    candidate = project_root / raw
    if candidate.exists():
        return candidate

    backend_root = Path(__file__).resolve().parents[2]
    backend_candidate = backend_root / raw
    if backend_candidate.exists():
        return backend_candidate

    return candidate


def load_calls_csv(path: str | Path) -> pd.DataFrame:
    """Load emergency-call time-series data for digital twin perception layer."""
    resolved = resolve_data_path(path)
    df = pd.read_csv(resolved)
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f'Missing columns in dataset: {sorted(missing)}')
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df['district'] = df['district'].astype(str)
    df['calls'] = pd.to_numeric(df['calls'], errors='coerce').fillna(0).astype(int)
    return df.sort_values('timestamp').reset_index(drop=True)
