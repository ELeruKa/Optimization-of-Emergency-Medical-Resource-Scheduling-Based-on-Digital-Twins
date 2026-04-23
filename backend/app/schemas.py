from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class DemandRecord(BaseModel):
    """Single emergency-call demand observation for one district and timestamp."""

    timestamp: datetime
    district: str
    calls: int = Field(ge=0)


class PredictionPoint(BaseModel):
    """Forecasted emergency demand used by optimization and simulation modules."""

    timestamp: datetime
    district: str
    predicted_calls: float = Field(ge=0)


class PredictionResponse(BaseModel):
    model: str
    horizon_steps: int
    points: List[PredictionPoint]
    history_cutoff: Optional[datetime] = None


class HealthResponse(BaseModel):
    status: str
    service: str


class TwinMetricSnapshot(BaseModel):
    """Key indicators required by thesis: response, utilization, fairness."""

    avg_response_min: float
    max_response_min: float
    utilization_ratio: float
    fairness_index: float
    timestamp: datetime


class OptimizationRequest(BaseModel):
    """Input to MOPSO: predicted district demand and global resources."""

    demand_by_district: dict[str, float]
    total_ambulances: int = Field(ge=1)
    total_beds: int = Field(ge=1)


class OptimizationSolution(BaseModel):
    ambulance_allocation: dict[str, int]
    bed_allocation: dict[str, int]
    hospital_bed_allocation: dict[str, int] = Field(default_factory=dict)
    objectives: dict[str, float]


class OptimizationResponse(BaseModel):
    algorithm: str
    solutions: List[OptimizationSolution]


class FeedbackTriggerReason(BaseModel):
    metric: str
    label: str
    actual: float
    threshold: float
    direction: str
    triggered: bool
    message: str


class SimulationRequest(BaseModel):
    """Digital twin simulation input.

    Calls are generated from forecast rates and dispatched according to optimized allocations.
    """

    horizon_minutes: int = Field(default=60, ge=10, le=360)
    district_demand_per_hour: dict[str, float]
    ambulance_allocation: dict[str, int]
    bed_allocation: dict[str, int]


class AmbulanceTracePoint(BaseModel):
    t_min: float = Field(ge=0)
    lng: float
    lat: float
    status: str
    task_stage: str
    assigned_district: str


class AmbulanceTrace(BaseModel):
    id: str
    home_lng: float
    home_lat: float
    points: List[AmbulanceTracePoint]


class CallDispatchEvent(BaseModel):
    district: str
    ambulance_id: str
    call_time: float = Field(ge=0)
    dispatch_start_time: float = Field(ge=0)
    wait_min: float = Field(ge=0)
    call_lng: float
    call_lat: float
    hospital_lng: float
    hospital_lat: float


class TimelineEvent(BaseModel):
    t_min: float = Field(ge=0)
    event_type: str
    ambulance_id: str
    lng: float
    lat: float
    status: str
    task_stage: str
    assigned_district: str
    hospital_id: Optional[str] = None
    call_id: Optional[str] = None


class AmbulanceRuntimeState(BaseModel):
    id: str
    district: str
    home_lng: float
    home_lat: float
    lng: float
    lat: float
    status: str
    task_stage: str
    assigned_district: str
    available_in_min: float = Field(ge=0)


class HospitalBedState(BaseModel):
    id: str
    name: str
    lng: float
    lat: float
    beds_total: int = Field(ge=0)
    beds_available: int = Field(ge=0)
    pending_release_in_min: List[float] = Field(default_factory=list)


class SimulationResponse(BaseModel):
    horizon_minutes: int = Field(default=60, ge=1)
    metrics: TwinMetricSnapshot
    ambulance_busy_ratio: dict[str, float]
    district_response_mean: dict[str, float]
    ambulance_traces: List[AmbulanceTrace] = Field(default_factory=list)
    call_events: List[CallDispatchEvent] = Field(default_factory=list)
    timeline_events: List[TimelineEvent] = Field(default_factory=list)
    ambulance_state: List[AmbulanceRuntimeState] = Field(default_factory=list)
    hospital_beds: List[HospitalBedState] = Field(default_factory=list)


class FeedbackDecision(BaseModel):
    triggered: bool
    applied: bool = False
    compare_metric: str = 'feedback_score'
    stress_multiplier: float = Field(default=1.1, ge=1.0)
    baseline_score: Optional[float] = None
    candidate_score: Optional[float] = None
    reasons: List[FeedbackTriggerReason] = Field(default_factory=list)
    baseline_solution: Optional[OptimizationSolution] = None
    candidate_solution: Optional[OptimizationSolution] = None
    baseline_metrics: Optional[TwinMetricSnapshot] = None
    candidate_metrics: Optional[TwinMetricSnapshot] = None
    decision_note: Optional[str] = None


class LoopResponse(BaseModel):
    """One closed-loop cycle output: prediction -> optimization -> simulation -> feedback."""

    cycle_id: int
    prediction: PredictionResponse
    optimization: OptimizationSolution
    simulation: SimulationResponse
    feedback_triggered: bool
    feedback: Optional[FeedbackDecision] = None
    active_shocks: dict[str, float] = Field(default_factory=dict)
    note: Optional[str] = None


class EventInjectRequest(BaseModel):
    district: str
    intensity: float = Field(default=1.5, ge=1.0, le=3.0)
    duration_cycles: int = Field(default=3, ge=1, le=12)


class EventInjectResponse(BaseModel):
    status: str
    district: str
    intensity: float
    duration_cycles: int


class ConvergencePoint(BaseModel):
    iteration: float
    best_fitness: float


class HypervolumePoint(BaseModel):
    iteration: float
    hypervolume: float


class AlgorithmMetric(BaseModel):
    algorithm: str
    avg_response_min: float
    max_response_min: float
    utilization_ratio: float
    fairness_index: float
    convergence_speed_iter: float
    hypervolume: float
    optimize_time_ms: float


class AlgorithmCompareResponse(BaseModel):
    run_id: str
    model: str
    total_ambulances: int
    total_beds: int
    metrics: List[AlgorithmMetric]
    convergence_curves: dict[str, List[ConvergencePoint]]
    hypervolume_curves: dict[str, List[HypervolumePoint]]
    output_csv: Optional[str] = None
    output_curve_csv: Optional[str] = None
    output_hv_curve_csv: Optional[str] = None
    output_metric_figure: Optional[str] = None
    output_convergence_figure: Optional[str] = None
    output_hv_figure: Optional[str] = None


class MapResource(BaseModel):
    id: str
    name: str
    lng: float
    lat: float
    status: Optional[str] = None
    beds_total: Optional[int] = None
    beds_available: Optional[int] = None


class MapStateResponse(BaseModel):
    ambulances: List[MapResource]
    hospitals: List[MapResource]
