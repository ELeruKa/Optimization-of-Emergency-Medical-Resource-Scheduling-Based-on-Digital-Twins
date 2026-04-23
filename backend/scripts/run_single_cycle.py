from pathlib import Path
import sys

# Ensure `backend/app` can be imported when running script from project root.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.data.loader import load_calls_csv
from app.data.preprocess import clean_hourly_calls


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    df = load_calls_csv(project_root / 'data' / 'raw' / 'ems_calls_timeseries_complex.csv')
    cleaned = clean_hourly_calls(df)
    out_path = project_root / 'data' / 'processed' / 'ems_calls_hourly_clean.csv'
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cleaned.to_csv(out_path, index=False, encoding='utf-8-sig')
    print(f'cleaned rows={len(cleaned)} -> {out_path}')


if __name__ == '__main__':
    main()
