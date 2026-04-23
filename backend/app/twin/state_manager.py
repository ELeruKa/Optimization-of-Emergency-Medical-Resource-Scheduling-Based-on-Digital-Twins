from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class TwinState:
    cycle_id: int = 0
    last_update: datetime | None = None
    last_metrics: dict[str, float] = field(default_factory=dict)
    ambulance_positions: list[dict] = field(default_factory=list)
    hospitals: list[dict] = field(default_factory=list)
    # district -> {'intensity': float, 'remaining': int}
    demand_shocks: dict[str, dict[str, float | int]] = field(default_factory=dict)
    ambulance_runtime_state: list[dict] = field(default_factory=list)
    hospital_runtime_state: list[dict] = field(default_factory=list)
    history_cursor: datetime | None = None


class TwinStateManager:
    """In-memory state manager as a lightweight digital twin shadow state."""

    def __init__(self):
        self.state = TwinState()

    def next_cycle(self) -> int:
        self.state.cycle_id += 1
        self.state.last_update = datetime.now()
        self._decay_shocks()
        return self.state.cycle_id

    def update_metrics(self, metrics: dict[str, float]) -> None:
        self.state.last_metrics = metrics
        self.state.last_update = datetime.now()

    def set_map_state(self, ambulances: list[dict], hospitals: list[dict]) -> None:
        self.state.ambulance_positions = ambulances
        self.state.hospitals = hospitals

    def get_runtime_state(self) -> tuple[list[dict], list[dict]]:
        return self.state.ambulance_runtime_state, self.state.hospital_runtime_state

    def set_runtime_state(self, ambulances: list[dict], hospitals: list[dict]) -> None:
        self.state.ambulance_runtime_state = ambulances
        self.state.hospital_runtime_state = hospitals
        self.state.last_update = datetime.now()

    def get_or_init_history_cursor(
        self,
        timestamps: Sequence[datetime],
        min_history_points: int = 24,
        reserve_cycles: int = 24,
    ) -> datetime:
        ordered = self._normalize_timestamps(timestamps)
        if not ordered:
            raise ValueError('History cursor cannot be resolved from an empty timestamp list.')

        cursor = self.state.history_cursor
        if cursor in ordered:
            return cursor

        index = self._initial_history_index(
            total_count=len(ordered),
            min_history_points=min_history_points,
            reserve_cycles=reserve_cycles,
        )
        self.state.history_cursor = ordered[index]
        return self.state.history_cursor

    def advance_history_cursor(
        self,
        timestamps: Sequence[datetime],
        min_history_points: int = 24,
        reserve_cycles: int = 24,
    ) -> datetime:
        ordered = self._normalize_timestamps(timestamps)
        if not ordered:
            raise ValueError('History cursor cannot advance without available timestamps.')

        current = self.get_or_init_history_cursor(
            ordered,
            min_history_points=min_history_points,
            reserve_cycles=reserve_cycles,
        )
        current_index = ordered.index(current)
        if current_index >= len(ordered) - 1:
            next_index = self._initial_history_index(
                total_count=len(ordered),
                min_history_points=min_history_points,
                reserve_cycles=reserve_cycles,
            )
        else:
            next_index = current_index + 1

        self.state.history_cursor = ordered[next_index]
        return self.state.history_cursor

    def inject_shock(self, district: str, intensity: float, duration_cycles: int) -> None:
        self.state.demand_shocks[district] = {
            'intensity': float(intensity),
            'remaining': int(duration_cycles),
        }

    def get_active_shocks(self) -> dict[str, float]:
        active: dict[str, float] = {}
        for d, meta in self.state.demand_shocks.items():
            remaining = int(meta.get('remaining', 0))
            if remaining > 0:
                active[d] = float(meta.get('intensity', 1.0))
        return active

    def _decay_shocks(self) -> None:
        to_del: list[str] = []
        for d, meta in self.state.demand_shocks.items():
            remaining = int(meta.get('remaining', 0)) - 1
            if remaining <= 0:
                to_del.append(d)
            else:
                meta['remaining'] = remaining
        for d in to_del:
            self.state.demand_shocks.pop(d, None)

    @staticmethod
    def _normalize_timestamps(timestamps: Sequence[datetime]) -> list[datetime]:
        return sorted({ts for ts in timestamps if ts is not None})

    @staticmethod
    def _initial_history_index(total_count: int, min_history_points: int, reserve_cycles: int) -> int:
        if total_count <= 0:
            raise ValueError('total_count must be positive.')

        minimum_index = max(0, int(min_history_points) - 1)
        tail_safe_index = total_count - max(1, int(reserve_cycles)) - 1
        preferred_index = max(minimum_index, tail_safe_index)
        return min(total_count - 1, max(0, preferred_index))
