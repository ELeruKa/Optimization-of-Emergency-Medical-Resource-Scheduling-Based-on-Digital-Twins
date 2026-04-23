from __future__ import annotations

import csv
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import simpy

from app.schemas import (
    AmbulanceRuntimeState,
    AmbulanceTrace,
    AmbulanceTracePoint,
    CallDispatchEvent,
    HospitalBedState,
    SimulationResponse,
    TimelineEvent,
    TwinMetricSnapshot,
)
from app.core.constraints import allocate_with_caps
from app.simulation.dispatcher import (
    resolve_district_center,
    resolve_dispatch_anchor,
    sample_bed_stay_minutes,
    sample_hospital_handoff,
    sample_travel_time,
)
from app.simulation.event_generator import generate_calls
from app.simulation.metrics import compute_metrics


class SimPyTwinEngine:
    """Event-driven digital twin simulator for EMS dispatch and bed usage."""

    @staticmethod
    def _load_hospitals() -> list[dict]:
        root = Path(__file__).resolve().parents[3]
        csv_path = root / 'data' / 'static' / 'hospitals.csv'
        rows: list[dict] = []
        if not csv_path.exists():
            return rows
        with csv_path.open('r', encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    rows.append(
                        {
                            'id': str(row['id']),
                            'name': str(row['name']),
                            'lng': float(row['lng']),
                            'lat': float(row['lat']),
                            'beds_total': max(0, int(row['beds_total'])),
                        }
                    )
                except (TypeError, ValueError, KeyError):
                    continue
        return rows

    def _init_hospital_state(self, bed_allocation: dict[str, int], prior_hospital_state: list[dict] | None) -> list[HospitalBedState]:
        hospitals = self._load_hospitals()
        fallback_total = max(0, int(sum(int(v) for v in bed_allocation.values())))
        static_cap_by_name = {str(h['name']): max(0, int(h['beds_total'])) for h in hospitals}
        static_cap_by_id = {str(h['id']): max(0, int(h['beds_total'])) for h in hospitals}

        if prior_hospital_state:
            out: list[HospitalBedState] = []
            for h in prior_hospital_state:
                try:
                    hid = str(h.get('id', 'H?'))
                    hname = str(h.get('name', h.get('id', 'Hospital')))
                    target_total = None
                    if hname in bed_allocation:
                        target_total = max(0, int(bed_allocation[hname]))
                    elif hid in bed_allocation:
                        target_total = max(0, int(bed_allocation[hid]))
                    static_cap = static_cap_by_name.get(hname, static_cap_by_id.get(hid))
                    if static_cap is not None and target_total is not None:
                        target_total = min(target_total, max(0, int(static_cap)))

                    pending: list[float] = []
                    for x in h.get('pending_release_in_min', []) or []:
                        try:
                            v = float(x)
                        except (TypeError, ValueError):
                            continue
                        if v > 0.0:
                            pending.append(max(0.0, v))

                    occupied = len(pending)
                    base_total = max(0, int(h.get('beds_total', 0)))
                    if static_cap is not None:
                        base_total = min(base_total, max(0, int(static_cap)))
                    beds_total = max(occupied, target_total if target_total is not None else base_total)
                    beds_available = max(0, beds_total - occupied)

                    out.append(
                        HospitalBedState(
                            id=hid,
                            name=hname,
                            lng=float(h.get('lng', 121.47)),
                            lat=float(h.get('lat', 31.23)),
                            beds_total=beds_total,
                            beds_available=beds_available,
                            pending_release_in_min=pending,
                        )
                    )
                except (TypeError, ValueError):
                    continue
            if out:
                return out

        if not hospitals:
            return []

        has_direct_caps = any((h['name'] in bed_allocation) or (h['id'] in bed_allocation) for h in hospitals)

        out: list[HospitalBedState] = []
        if has_direct_caps:
            for h in hospitals:
                cap = 0
                if h['name'] in bed_allocation:
                    cap = max(0, int(bed_allocation[h['name']]))
                elif h['id'] in bed_allocation:
                    cap = max(0, int(bed_allocation[h['id']]))
                static_cap = max(0, int(h.get('beds_total', 0)))
                cap = min(cap, static_cap)
                out.append(
                    HospitalBedState(
                        id=h['id'],
                        name=h['name'],
                        lng=h['lng'],
                        lat=h['lat'],
                        beds_total=cap,
                        beds_available=cap,
                        pending_release_in_min=[],
                    )
                )
            return out

        weights = [max(0.0, float(h['beds_total'])) for h in hospitals]
        caps = [max(0, int(h['beds_total'])) for h in hospitals]
        alloc = allocate_with_caps(weights, fallback_total, caps)
        for i, h in enumerate(hospitals):
            cap = alloc[i] if i < len(alloc) else 0
            out.append(
                HospitalBedState(
                    id=h['id'],
                    name=h['name'],
                    lng=h['lng'],
                    lat=h['lat'],
                    beds_total=cap,
                    beds_available=cap,
                    pending_release_in_min=[],
                )
            )
        return out

    def _init_ambulance_state(
        self,
        ambulance_allocation: dict[str, int],
        prior_ambulance_state: list[dict] | None,
    ) -> list[dict]:
        if prior_ambulance_state:
            out: list[dict] = []
            for a in prior_ambulance_state:
                try:
                    out.append(
                        {
                            'id': str(a['id']),
                            'district': str(a.get('district', a.get('assigned_district', '未知'))),
                            'home_lng': float(a.get('home_lng', a.get('lng', 121.47))),
                            'home_lat': float(a.get('home_lat', a.get('lat', 31.23))),
                            'lng': float(a.get('lng', 121.47)),
                            'lat': float(a.get('lat', 31.23)),
                            'status': str(a.get('status', 'idle')),
                            'task_stage': str(a.get('task_stage', 'patrol')),
                            'assigned_district': str(a.get('assigned_district', a.get('district', '未知'))),
                            'available_in_min': max(0.0, float(a.get('available_in_min', 0.0))),
                        }
                    )
                except (TypeError, ValueError, KeyError):
                    continue
            if out:
                return out

        out = []
        aid = 1
        for district, count in ambulance_allocation.items():
            n = max(0, int(count))
            home = resolve_dispatch_anchor(district)
            for _ in range(n):
                out.append(
                    {
                        'id': f'A{aid}',
                        'district': district,
                        'home_lng': float(home[0]),
                        'home_lat': float(home[1]),
                        'lng': float(home[0]),
                        'lat': float(home[1]),
                        'status': 'idle',
                        'task_stage': 'patrol',
                        'assigned_district': district,
                        'available_in_min': 0.0,
                    }
                )
                aid += 1
        return out

    @staticmethod
    def _pick_hospital(
        call_lng: float,
        call_lat: float,
        hospitals: list[HospitalBedState],
        policy: str = 'nearest_available',
    ) -> tuple[HospitalBedState | None, bool]:
        if not hospitals:
            return None, False

        with_beds = [h for h in hospitals if h.beds_available > 0]
        if policy == 'most_available':
            pool = with_beds if with_beds else hospitals
            hospital = max(pool, key=lambda h: (h.beds_available, -((h.lng - call_lng) ** 2 + (h.lat - call_lat) ** 2)))
            return hospital, hospital in with_beds

        if policy == 'score':
            pool = with_beds if with_beds else hospitals
            max_beds = max(1, max(h.beds_available for h in hospitals))

            def _score(h: HospitalBedState) -> float:
                d2 = (h.lng - call_lng) ** 2 + (h.lat - call_lat) ** 2
                bed_term = h.beds_available / max_beds
                return 0.75 * d2 - 0.25 * bed_term

            hospital = min(pool, key=_score)
            return hospital, hospital in with_beds

        # default: nearest available, fallback nearest regardless of beds.
        pool = with_beds if with_beds else hospitals
        hospital = min(pool, key=lambda h: (h.lng - call_lng) ** 2 + (h.lat - call_lat) ** 2)
        return hospital, hospital in with_beds

    @staticmethod
    def _interp(a: float, b: float, t: float) -> float:
        return a + (b - a) * t

    @staticmethod
    def _state_at_horizon(points: list[AmbulanceTracePoint], horizon: float) -> tuple[float, float, str, str, str, float]:
        if not points:
            return 121.47, 31.23, 'idle', 'patrol', '-', 0.0

        pts = sorted(points, key=lambda p: p.t_min)
        if horizon <= pts[0].t_min:
            p = pts[0]
            return p.lng, p.lat, p.status, p.task_stage, p.assigned_district, 0.0

        cur = pts[-1]
        next_pt = None
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            if horizon <= b.t_min:
                cur = a
                next_pt = b
                break

        if next_pt is None:
            lng, lat = cur.lng, cur.lat
        else:
            span = max(1e-6, next_pt.t_min - cur.t_min)
            t = max(0.0, min(1.0, (horizon - cur.t_min) / span))
            lng = SimPyTwinEngine._interp(cur.lng, next_pt.lng, t)
            lat = SimPyTwinEngine._interp(cur.lat, next_pt.lat, t)

        available_in = 0.0
        if cur.status != 'idle':
            for p in pts:
                if p.t_min > horizon and p.status == 'idle':
                    available_in = max(0.0, float(p.t_min - horizon))
                    break
        return lng, lat, cur.status, cur.task_stage, cur.assigned_district, available_in

    def run(
        self,
        horizon_minutes: int,
        district_demand_per_hour: dict[str, float],
        ambulance_allocation: dict[str, int],
        bed_allocation: dict[str, int],
        prior_ambulance_state: list[dict] | None = None,
        prior_hospital_state: list[dict] | None = None,
        hospital_policy: str = 'nearest_available',
    ) -> SimulationResponse:
        env = simpy.Environment()

        calls = generate_calls(district_demand_per_hour, horizon_minutes)
        hospitals = self._init_hospital_state(bed_allocation, prior_hospital_state)
        ambulances = self._init_ambulance_state(ambulance_allocation, prior_ambulance_state)

        response_times: list[float] = []
        district_response = defaultdict(list)
        served_calls = 0

        timeline_events: list[TimelineEvent] = []
        dispatch_events: list[CallDispatchEvent] = []

        available_ambulances: dict[str, list[str]] = defaultdict(list)
        amb_by_id: dict[str, dict] = {a['id']: a for a in ambulances}
        ambulance_traces: dict[str, list[AmbulanceTracePoint]] = {a['id']: [] for a in ambulances}
        hospital_by_id: dict[str, HospitalBedState] = {h.id: h for h in hospitals}
        pending_release_by_hospital: dict[str, list[float]] = {h.id: [] for h in hospitals}

        for a in ambulances:
            aid = a['id']
            initial = AmbulanceTracePoint(
                t_min=0.0,
                lng=float(a['lng']),
                lat=float(a['lat']),
                status=str(a['status']),
                task_stage=str(a['task_stage']),
                assigned_district=str(a['assigned_district']),
            )
            ambulance_traces[aid].append(initial)
            timeline_events.append(
                TimelineEvent(
                    t_min=0.0,
                    event_type='cycle_start',
                    ambulance_id=aid,
                    lng=initial.lng,
                    lat=initial.lat,
                    status=initial.status,
                    task_stage=initial.task_stage,
                    assigned_district=initial.assigned_district,
                )
            )

            remaining = max(0.0, float(a.get('available_in_min', 0.0)))
            if remaining <= 0 and initial.status == 'idle':
                available_ambulances[a['district']].append(aid)

        def release_bed_later(hospital_id: str, delay: float):
            if delay <= 0:
                return
            yield env.timeout(delay)
            hospital = hospital_by_id.get(hospital_id)
            if not hospital:
                return
            hospital.beds_available = min(hospital.beds_total, hospital.beds_available + 1)

        def release_from_previous(aid: str, district: str, remaining: float):
            if remaining <= 0:
                return
            yield env.timeout(remaining)
            amb = amb_by_id[aid]
            amb['status'] = 'idle'
            amb['task_stage'] = 'patrol'
            amb['assigned_district'] = district
            amb['available_in_min'] = 0.0
            available_ambulances[district].append(aid)

            p = AmbulanceTracePoint(
                t_min=float(env.now),
                lng=float(amb['lng']),
                lat=float(amb['lat']),
                status='idle',
                task_stage='patrol',
                assigned_district=district,
            )
            ambulance_traces[aid].append(p)
            timeline_events.append(
                TimelineEvent(
                    t_min=p.t_min,
                    event_type='carry_release',
                    ambulance_id=aid,
                    lng=p.lng,
                    lat=p.lat,
                    status=p.status,
                    task_stage=p.task_stage,
                    assigned_district=p.assigned_district,
                )
            )

        for a in ambulances:
            remaining = max(0.0, float(a.get('available_in_min', 0.0)))
            if remaining > 0:
                env.process(release_from_previous(a['id'], a['district'], remaining))

        for h in hospitals:
            carried: list[float] = []
            for x in h.pending_release_in_min or []:
                try:
                    v = float(x)
                except (TypeError, ValueError):
                    continue
                if v > 0.0:
                    carried.append(max(0.0, v))
            carried.sort()
            h.pending_release_in_min = []
            for rem in carried:
                if rem <= horizon_minutes:
                    env.process(release_bed_later(h.id, rem))
                else:
                    pending_release_by_hospital[h.id].append(float(rem - horizon_minutes))

        call_seq = 0

        def process_call(call):
            nonlocal served_calls, call_seq
            yield env.timeout(max(0.0, call.call_time - env.now))

            district = call.district
            wait = 0.0
            while len(available_ambulances.get(district, [])) <= 0:
                yield env.timeout(1.0)
                wait += 1.0
                if env.now >= horizon_minutes:
                    return

            ambulance_id = available_ambulances[district].pop(0)
            amb = amb_by_id[ambulance_id]
            dispatch_start = float(env.now)
            call_seq += 1
            call_id = f'C{call_seq}'

            start_lng = float(amb['lng'])
            start_lat = float(amb['lat'])

            travel = sample_travel_time(district, call.lng, call.lat)
            response = wait + travel
            response_times.append(response)
            district_response[district].append(response)

            default_center = resolve_district_center(district)
            call_lng = float(call.lng if call.lng is not None else default_center[0])
            call_lat = float(call.lat if call.lat is not None else default_center[1])

            hospital, bed_reserved = self._pick_hospital(call_lng, call_lat, hospitals, hospital_policy)
            hospital_lng = float(hospital.lng if hospital else call_lng)
            hospital_lat = float(hospital.lat if hospital else call_lat)
            hospital_id = hospital.id if hospital else None
            if hospital and bed_reserved:
                hospital.beds_available = max(0, hospital.beds_available - 1)

            on_scene_time = 8.0
            handoff_time = sample_hospital_handoff()
            dispatch_time = travel * 0.5
            transport_time = travel - dispatch_time
            service_time = dispatch_time + on_scene_time + transport_time + handoff_time
            bed_stay_time = sample_bed_stay_minutes()

            arrive_scene = dispatch_start + dispatch_time
            leave_scene = arrive_scene + on_scene_time
            arrive_hospital = leave_scene + transport_time
            complete_time = arrive_hospital + handoff_time
            bed_release_time = dispatch_start + service_time + bed_stay_time
            if hospital and bed_reserved:
                if bed_release_time <= horizon_minutes:
                    delay = max(0.0, float(bed_release_time - dispatch_start))
                    env.process(release_bed_later(hospital.id, delay))
                else:
                    pending_release_by_hospital[hospital.id].append(float(bed_release_time - horizon_minutes))

            pts = ambulance_traces[ambulance_id]
            p1 = AmbulanceTracePoint(
                t_min=dispatch_start,
                lng=start_lng,
                lat=start_lat,
                status='dispatching',
                task_stage='dispatch',
                assigned_district=district,
            )
            p2 = AmbulanceTracePoint(
                t_min=arrive_scene,
                lng=call_lng,
                lat=call_lat,
                status='busy',
                task_stage='on_scene',
                assigned_district=district,
            )
            p3 = AmbulanceTracePoint(
                t_min=leave_scene,
                lng=call_lng,
                lat=call_lat,
                status='busy',
                task_stage='transport',
                assigned_district=district,
            )
            p4 = AmbulanceTracePoint(
                t_min=arrive_hospital,
                lng=hospital_lng,
                lat=hospital_lat,
                status='busy',
                task_stage='handoff',
                assigned_district=district,
            )
            p5 = AmbulanceTracePoint(
                t_min=complete_time,
                lng=float(amb['home_lng']),
                lat=float(amb['home_lat']),
                status='idle',
                task_stage='patrol',
                assigned_district=district,
            )
            pts.extend([p1, p2, p3, p4, p5])

            for et, p in [
                ('dispatch_start', p1),
                ('arrive_scene', p2),
                ('leave_scene', p3),
                ('arrive_hospital', p4),
                ('service_complete', p5),
            ]:
                timeline_events.append(
                    TimelineEvent(
                        t_min=p.t_min,
                        event_type=et,
                        ambulance_id=ambulance_id,
                        lng=p.lng,
                        lat=p.lat,
                        status=p.status,
                        task_stage=p.task_stage,
                        assigned_district=p.assigned_district,
                        hospital_id=hospital_id,
                        call_id=call_id,
                    )
                )

            dispatch_events.append(
                CallDispatchEvent(
                    district=district,
                    ambulance_id=ambulance_id,
                    call_time=float(call.call_time),
                    dispatch_start_time=dispatch_start,
                    wait_min=float(wait),
                    call_lng=call_lng,
                    call_lat=call_lat,
                    hospital_lng=hospital_lng,
                    hospital_lat=hospital_lat,
                )
            )

            amb['status'] = 'busy'
            amb['task_stage'] = 'transport'
            amb['assigned_district'] = district
            amb['lng'] = hospital_lng
            amb['lat'] = hospital_lat
            amb['available_in_min'] = max(0.0, float(complete_time - env.now))

            yield env.timeout(service_time)

            amb['status'] = 'idle'
            amb['task_stage'] = 'patrol'
            amb['assigned_district'] = district
            amb['lng'] = float(amb['home_lng'])
            amb['lat'] = float(amb['home_lat'])
            amb['available_in_min'] = 0.0
            available_ambulances[district].append(ambulance_id)
            served_calls += 1

        for c in calls:
            env.process(process_call(c))

        env.run(until=horizon_minutes)

        district_response_for_metrics = {
            d: list(district_response.get(d, []))
            for d in district_demand_per_hour.keys()
        }

        metric_dict = compute_metrics(
            response_times=response_times,
            served_calls=served_calls,
            horizon_minutes=horizon_minutes,
            total_ambulances=max(1, len(ambulances)),
            district_response_times=district_response_for_metrics,
        )

        ambulance_busy_ratio = {}
        for d, n in ambulance_allocation.items():
            demand = district_demand_per_hour.get(d, 0.0)
            ambulance_busy_ratio[d] = float(min(1.0, (demand / max(1, n)) / 2.0))

        district_response_mean = {
            d: float(sum(v) / len(v)) if v else 0.0
            for d, v in district_response_for_metrics.items()
        }

        traces = []
        runtime_state: list[AmbulanceRuntimeState] = []
        for amb in ambulances:
            amb_id = amb['id']
            points = sorted(ambulance_traces.get(amb_id, []), key=lambda p: p.t_min)
            traces.append(
                AmbulanceTrace(
                    id=amb_id,
                    home_lng=float(amb['home_lng']),
                    home_lat=float(amb['home_lat']),
                    points=points,
                )
            )

            lng, lat, status, task_stage, assigned_district, available_in = self._state_at_horizon(points, float(horizon_minutes))
            runtime_state.append(
                AmbulanceRuntimeState(
                    id=amb_id,
                    district=str(amb['district']),
                    home_lng=float(amb['home_lng']),
                    home_lat=float(amb['home_lat']),
                    lng=float(lng),
                    lat=float(lat),
                    status=str(status),
                    task_stage=str(task_stage),
                    assigned_district=str(assigned_district),
                    available_in_min=float(available_in),
                )
            )

        hospital_states = [
            HospitalBedState(
                id=h.id,
                name=h.name,
                lng=float(h.lng),
                lat=float(h.lat),
                beds_total=int(h.beds_total),
                beds_available=int(h.beds_available),
                pending_release_in_min=sorted(x for x in pending_release_by_hospital.get(h.id, []) if x > 0.0),
            )
            for h in hospitals
        ]

        timeline_events = sorted([e for e in timeline_events if e.t_min <= horizon_minutes], key=lambda x: x.t_min)

        return SimulationResponse(
            horizon_minutes=horizon_minutes,
            metrics=TwinMetricSnapshot(timestamp=datetime.now(), **metric_dict),
            ambulance_busy_ratio=ambulance_busy_ratio,
            district_response_mean=district_response_mean,
            ambulance_traces=traces,
            call_events=dispatch_events,
            timeline_events=timeline_events,
            ambulance_state=runtime_state,
            hospital_beds=hospital_states,
        )
