from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.prediction.ma_baseline import MovingAveragePredictor


def test_ma_predictor_shape():
    import pandas as pd

    s = pd.Series([3, 4, 5, 7, 6, 8, 9])
    predictor = MovingAveragePredictor()
    out = predictor.predict(s)
    assert len(out) == 6
    assert all(x >= 0 for x in out)
