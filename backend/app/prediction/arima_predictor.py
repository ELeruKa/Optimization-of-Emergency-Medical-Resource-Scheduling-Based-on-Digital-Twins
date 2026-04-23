from __future__ import annotations

from dataclasses import dataclass
from typing import List

import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA


@dataclass
class ArimaConfig:
    order: tuple[int, int, int] = (2, 1, 1)
    horizon_steps: int = 6


class ArimaDemandPredictor:
    """ARIMA short-term predictor for emergency calls in each district.

    This module addresses the thesis gap between static planning and dynamic demand-aware
    scheduling by producing rolling short-term demand forecasts for optimization input.
    """

    def __init__(self, config: ArimaConfig | None = None):
        self.config = config or ArimaConfig()

    def _ensure_datetime_freq(self, series: pd.Series) -> pd.Series:
        """Attach explicit datetime frequency for statsmodels ARIMA.

        This removes noisy ValueWarning:
        'No frequency information was provided, so inferred frequency h will be used.'
        """
        if not isinstance(series.index, pd.DatetimeIndex):
            return series

        idx = pd.DatetimeIndex(series.index)
        if idx.freq is not None:
            return series

        inferred = idx.inferred_freq or 'h'
        out = series.copy()
        out.index = idx
        out = out.asfreq(inferred)
        return out

    def predict(self, history: pd.Series) -> List[float]:
        clean = history.astype(float).replace([np.inf, -np.inf], np.nan).fillna(0.0)
        clean = self._ensure_datetime_freq(clean).fillna(0.0)
        if len(clean) < 8:
            baseline = float(clean.tail(1).iloc[0] if len(clean) else 0.0)
            return [max(0.0, baseline)] * self.config.horizon_steps

        try:
            model = ARIMA(clean, order=self.config.order)
            fitted = model.fit()
            fc = fitted.forecast(steps=self.config.horizon_steps)
            return [float(max(0.0, x)) for x in fc]
        except Exception:
            baseline = float(clean.tail(4).mean())
            return [max(0.0, baseline)] * self.config.horizon_steps
