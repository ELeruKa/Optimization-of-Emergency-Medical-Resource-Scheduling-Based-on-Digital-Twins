from __future__ import annotations

from typing import Literal, Protocol

from app.optimization.moga import MOGAOptimizer
from app.optimization.mopso import MOPSOOptimizer
from app.optimization.woa import WOAOptimizer

AlgorithmName = Literal['mopso', 'moga', 'woa']


class OptimizerStrategy(Protocol):
    """Unified optimizer interface for interchangeable closed-loop integration."""

    def optimize(
        self,
        demand_by_district: dict[str, float],
        total_ambulances: int,
        total_beds: int,
    ) -> list[dict]:
        ...


class OptimizerFactory:
    """Factory for switchable algorithms used in thesis comparison experiments.

    This enables comparison with literature algorithms mentioned in section 2.1.
    """

    _ALIASES: dict[str, AlgorithmName] = {
        'mopso': 'mopso',
        'mopso(custom)': 'mopso',
        'moga': 'moga',
        'nsga2': 'moga',
        'nsga-ii': 'moga',
        'woa': 'woa',
    }

    _BUILDERS = {
        'mopso': MOPSOOptimizer,
        'moga': MOGAOptimizer,
        'woa': WOAOptimizer,
    }

    @classmethod
    def normalize_algorithm(cls, algorithm: str | None) -> AlgorithmName:
        key = (algorithm or 'mopso').strip().lower()
        normalized = cls._ALIASES.get(key)
        if normalized is None:
            supported = ', '.join(cls.available_algorithms())
            raise ValueError(f'Unsupported algorithm: {algorithm!r}. Supported: {supported}')
        return normalized

    @classmethod
    def create(cls, algorithm: str | None = 'mopso', **kwargs) -> OptimizerStrategy:
        name = cls.normalize_algorithm(algorithm)
        builder = cls._BUILDERS[name]
        return builder(**kwargs)

    @classmethod
    def available_algorithms(cls) -> list[str]:
        return ['mopso', 'moga', 'woa']
