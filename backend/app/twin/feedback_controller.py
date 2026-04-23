from __future__ import annotations


class FeedbackController:
    """Closed-loop trigger policy for dynamic re-optimization."""

    def __init__(self, avg_response_threshold: float = 16.0, fairness_threshold: float = 0.75):
        self.avg_response_threshold = avg_response_threshold
        self.fairness_threshold = fairness_threshold

    def evaluate(self, metrics: dict[str, float]) -> dict[str, object]:
        avg_response = float(metrics.get('avg_response_min', 0.0))
        fairness = float(metrics.get('fairness_index', 1.0))

        reasons = [
            self._build_reason(
                metric='avg_response_min',
                label='平均响应时间',
                actual=avg_response,
                threshold=self.avg_response_threshold,
                direction='>',
                unit='min',
            ),
            self._build_reason(
                metric='fairness_index',
                label='公平性指数',
                actual=fairness,
                threshold=self.fairness_threshold,
                direction='<',
                unit='',
            ),
        ]
        return {
            'triggered': any(bool(item['triggered']) for item in reasons),
            'reasons': reasons,
            'score': self.score(metrics),
        }

    def should_reoptimize(self, metrics: dict[str, float]) -> bool:
        return bool(self.evaluate(metrics)['triggered'])

    def score(self, metrics: dict[str, float]) -> float:
        avg_response = float(metrics.get('avg_response_min', 0.0))
        fairness = float(metrics.get('fairness_index', 1.0))
        response_gap = max(0.0, avg_response - self.avg_response_threshold) / max(1e-6, self.avg_response_threshold)
        fairness_gap = max(0.0, self.fairness_threshold - fairness) / max(1e-6, self.fairness_threshold)
        return float(response_gap + fairness_gap)

    @staticmethod
    def _build_reason(
        metric: str,
        label: str,
        actual: float,
        threshold: float,
        direction: str,
        unit: str,
    ) -> dict[str, object]:
        triggered = actual > threshold if direction == '>' else actual < threshold
        actual_text = f'{actual:.3f}{unit}'.rstrip()
        threshold_text = f'{threshold:.3f}{unit}'.rstrip()
        if direction == '>':
            message = (
                f'{label}{actual_text}高于阈值{threshold_text}'
                if triggered
                else f'{label}{actual_text}未超过阈值{threshold_text}'
            )
        else:
            message = (
                f'{label}{actual_text}低于阈值{threshold_text}'
                if triggered
                else f'{label}{actual_text}达到阈值{threshold_text}'
            )
        return {
            'metric': metric,
            'label': label,
            'actual': float(actual),
            'threshold': float(threshold),
            'direction': direction,
            'triggered': bool(triggered),
            'message': message,
        }
