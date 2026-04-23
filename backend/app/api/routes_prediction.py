from datetime import timedelta
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query

from app.config import settings
from app.data.loader import load_calls_csv, resolve_data_path
from app.data.preprocess import clean_hourly_calls, pivot_district_series
from app.prediction.arima_predictor import ArimaConfig, ArimaDemandPredictor
from app.prediction.ma_baseline import MovingAverageConfig, MovingAveragePredictor
from app.schemas import PredictionPoint, PredictionResponse

router = APIRouter(prefix='/prediction', tags=['prediction'])


@router.get('/run', response_model=PredictionResponse)
def run_prediction(
    model: str = Query(default='arima', pattern='^(arima|ma)$'),
    district: str = Query(default='all'),
    dataset_path: str = Query(default='data/raw/ems_calls_timeseries_complex.csv'),
):
    """Run short-term demand prediction used by the optimization stage.

    Endpoint supports ARIMA and moving-average baseline to satisfy thesis comparison.
    """
    csv_path = resolve_data_path(dataset_path)
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail=f'Dataset not found: {csv_path}')

    df = clean_hourly_calls(load_calls_csv(csv_path))
    wide = pivot_district_series(df)

    if wide.empty:
        raise HTTPException(status_code=400, detail='Dataset is empty after preprocessing.')

    districts = list(wide.columns)
    selected = districts if district == 'all' else [district]
    for d in selected:
        if d not in districts:
            raise HTTPException(status_code=400, detail=f'Unknown district: {d}')

    horizon = settings.prediction_horizon
    base_time = wide.index.max()
    points: list[PredictionPoint] = []

    for d in selected:
        series = wide[d]
        if model == 'arima':
            predictor = ArimaDemandPredictor(ArimaConfig(horizon_steps=horizon))
        else:
            predictor = MovingAveragePredictor(MovingAverageConfig(horizon_steps=horizon))

        forecast = predictor.predict(series)
        for i, pred in enumerate(forecast, start=1):
            points.append(
                PredictionPoint(
                    timestamp=(base_time + timedelta(hours=i)).to_pydatetime(),
                    district=d,
                    predicted_calls=pred,
                )
            )

    return PredictionResponse(
        model=model,
        horizon_steps=horizon,
        points=points,
        history_cutoff=base_time.to_pydatetime(),
    )
