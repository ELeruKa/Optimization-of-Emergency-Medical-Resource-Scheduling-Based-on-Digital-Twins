from dataclasses import dataclass


@dataclass
class Ambulance:
    id: str
    district: str
    busy_until: float = 0.0


@dataclass
class Hospital:
    id: str
    district: str
    beds_total: int
    beds_available: int


@dataclass
class CallEvent:
    district: str
    call_time: float
    lng: float | None = None
    lat: float | None = None
