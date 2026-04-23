from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass
class MovingAverageConfig:
    window: int = 6
    horizon_steps: int = 6


class MovingAveragePredictor:
    """Simple baseline predictor for ablation comparison in thesis experiments."""

    def __init__(self, config: MovingAverageConfig | None = None):
        self.config = config or MovingAverageConfig()

    def predict(self, history: pd.Series) -> list[float]:
        if history.empty:
            return [0.0] * self.config.horizon_steps
        avg = float(history.tail(self.config.window).mean())
        avg = max(0.0, avg)
        return [avg] * self.config.horizon_steps
