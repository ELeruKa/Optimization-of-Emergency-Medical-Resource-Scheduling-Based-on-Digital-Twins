from __future__ import annotations

import csv
import math
import random
from pathlib import Path

from app.core.constraints import allocate_with_caps
from app.optimization.encoding import decode_particle
from app.optimization.fitness import evaluate_allocation, weighted_score, calculate_crowding_distance
from app.optimization.repair import pareto_front, remove_duplicates
from app.simulation.dispatcher import resolve_district_center


class WOAOptimizer:
    """Multi-objective Whale Optimization Algorithm (WOA).

    This implementation uses an external Pareto archive and keeps the same
    input/output contract as MOPSO so it can be switched inside the same
    prediction-optimization-simulation-feedback closed loop.
    """

    def __init__(self, population_size: int = 40, iterations: int = 60, seed: int = 42):
        self.population_size = max(8, int(population_size))
        self.iterations = max(1, int(iterations))
        self._rng = random.Random(seed)
        self.last_convergence_curve: list[dict[str, float]] = []
        self.last_global_best_objectives: dict[str, float] | None = None
        self.last_archive_objectives: list[dict[str, float]] = []
        self.last_archive_history: list[list[dict[str, float]]] = []
        self.last_global_best_history: list[dict[str, float]] = []

    def optimize(
        self,
        demand_by_district: dict[str, float],
        total_ambulances: int,
        total_beds: int,
    ) -> list[dict]:
        self.last_convergence_curve = []
        self.last_global_best_objectives = None
        self.last_archive_objectives = []
        self.last_archive_history = []
        self.last_global_best_history = []

        districts = list(demand_by_district.keys())
        hospitals = self._load_hospitals()
        hospital_names = [h['name'] for h in hospitals] or ['hospital_pool']
        district_hospital_weights = self._district_hospital_weights(districts, hospitals)
        dim = len(districts) + len(hospital_names)

        whales = [[self._rng.uniform(0.2, 1.5) for _ in range(dim)] for _ in range(self.population_size)]
        evaluated = [
            self._evaluate_whale(
                genes=w,
                demand_by_district=demand_by_district,
                districts=districts,
                hospitals=hospitals,
                hospital_names=hospital_names,
                district_hospital_weights=district_hospital_weights,
                total_ambulances=total_ambulances,
                total_beds=total_beds,
            )
            for w in whales
        ]
        archive = pareto_front(
            [
                {
                    'ambulance_allocation': x['ambulance_allocation'],
                    'bed_allocation': x['bed_allocation'],
                    'objectives': x['objectives'],
                    'genes': x['genes'][:],
                }
                for x in evaluated
            ]
        )
        archive = remove_duplicates(archive)
        self.last_archive_history.append([dict(x['objectives']) for x in archive])
        self._append_convergence_point(0, archive)
        self._update_global_best_from_archive(archive)
        if self.last_global_best_objectives is not None:
            self.last_global_best_history.append(dict(self.last_global_best_objectives))

        for t in range(1, self.iterations + 1):
            a = 2.0 - 2.0 * (t / max(1, self.iterations))
            new_whales: list[list[float]] = []

            for i in range(self.population_size):
                current = whales[i]
                leader = self._pick_leader(archive, whales)
                updated = self._update_position(current=current, leader=leader, whales=whales, a=a)
                new_whales.append(updated)

            whales = new_whales
            evaluated = [
                self._evaluate_whale(
                    genes=w,
                    demand_by_district=demand_by_district,
                    districts=districts,
                    hospitals=hospitals,
                    hospital_names=hospital_names,
                    district_hospital_weights=district_hospital_weights,
                    total_ambulances=total_ambulances,
                    total_beds=total_beds,
                )
                for w in whales
            ]

            merged_archive = archive + [
                {
                    'ambulance_allocation': x['ambulance_allocation'],
                    'bed_allocation': x['bed_allocation'],
                    'objectives': x['objectives'],
                    'genes': x['genes'][:],
                }
                for x in evaluated
            ]
            archive = pareto_front(merged_archive)
            archive = remove_duplicates(archive)
            if len(archive) > 60:
                archive = calculate_crowding_distance(archive)
                archive = sorted(archive, key=lambda x: x['crowding_distance'], reverse=True)[:60]
            self.last_archive_history.append([dict(x['objectives']) for x in archive])

            self._append_convergence_point(t, archive)
            self._update_global_best_from_archive(archive)
            if self.last_global_best_objectives is not None:
                self.last_global_best_history.append(dict(self.last_global_best_objectives))

        ranked = sorted(archive, key=lambda x: weighted_score(x['objectives']))
        self.last_archive_objectives = [dict(x['objectives']) for x in archive]
        if ranked:
            self.last_global_best_objectives = dict(ranked[0]['objectives'])
            if not self.last_global_best_history:
                self.last_global_best_history.append(dict(self.last_global_best_objectives))
        return [
            {
                'ambulance_allocation': x['ambulance_allocation'],
                'bed_allocation': x['bed_allocation'],
                'objectives': x['objectives'],
            }
            for x in ranked[:5]
        ]

    def _update_global_best_from_archive(self, archive: list[dict]) -> None:
        if not archive:
            return
        candidate = min(archive, key=lambda x: weighted_score(x['objectives']))
        if self.last_global_best_objectives is None:
            self.last_global_best_objectives = dict(candidate['objectives'])
            return

        prev = weighted_score(self.last_global_best_objectives)
        cur = weighted_score(candidate['objectives'])
        if cur < prev:
            self.last_global_best_objectives = dict(candidate['objectives'])

    def _evaluate_whale(
        self,
        genes: list[float],
        demand_by_district: dict[str, float],
        districts: list[str],
        hospitals: list[dict],
        hospital_names: list[str],
        district_hospital_weights: dict[str, dict[str, float]],
        total_ambulances: int,
        total_beds: int,
    ) -> dict:
        amb, bed_hospital = decode_particle(
            genes,
            districts,
            hospital_names,
            total_ambulances,
            total_beds,
        )
        bed_hospital = self._apply_hospital_caps(hospital_names, hospitals, bed_hospital, total_beds)
        bed_district_support = self._project_hospital_beds_to_districts(
            districts,
            hospitals,
            bed_hospital,
            district_hospital_weights,
        )
        objs = evaluate_allocation(demand_by_district, amb, bed_district_support)
        return {
            'genes': genes[:],
            'ambulance_allocation': amb,
            'bed_allocation': bed_hospital,
            'objectives': objs,
        }

    def _append_convergence_point(self, iteration: int, archive: list[dict]) -> None:
        if not archive:
            return
        best = min(archive, key=lambda x: weighted_score(x['objectives']))
        self.last_convergence_curve.append(
            {
                'iteration': float(iteration),
                'best_fitness': float(weighted_score(best['objectives'])),
            }
        )

    def _pick_leader(self, archive: list[dict], whales: list[list[float]]) -> list[float]:
        if archive:
            candidate = self._rng.choice(archive)
            return candidate.get('genes', whales[self._rng.randrange(len(whales))])[:]
        return whales[self._rng.randrange(len(whales))][:]

    def _update_position(
        self,
        current: list[float],
        leader: list[float],
        whales: list[list[float]],
        a: float,
    ) -> list[float]:
        r1 = self._rng.random()
        r2 = self._rng.random()
        a_vec = 2.0 * a * r1 - a
        c_vec = 2.0 * r2
        p = self._rng.random()
        l = self._rng.uniform(-1.0, 1.0)
        b = 1.0

        out: list[float] = []
        if p < 0.5:
            if abs(a_vec) < 1.0:
                for d in range(len(current)):
                    dist = abs(c_vec * leader[d] - current[d])
                    x_new = leader[d] - a_vec * dist
                    out.append(min(2.0, max(0.05, x_new)))
            else:
                rand_whale = whales[self._rng.randrange(len(whales))]
                for d in range(len(current)):
                    dist = abs(c_vec * rand_whale[d] - current[d])
                    x_new = rand_whale[d] - a_vec * dist
                    out.append(min(2.0, max(0.05, x_new)))
        else:
            for d in range(len(current)):
                dist_to_leader = abs(leader[d] - current[d])
                x_new = dist_to_leader * math.exp(b * l) * math.cos(2.0 * math.pi * l) + leader[d]
                out.append(min(2.0, max(0.05, x_new)))
        return out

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
                            'beds_total': max(0, int(row.get('beds_total', 0))),
                        }
                    )
                except (TypeError, ValueError, KeyError):
                    continue
        return rows

    @staticmethod
    def _district_hospital_weights(districts: list[str], hospitals: list[dict]) -> dict[str, dict[str, float]]:
        if not hospitals:
            return {d: {} for d in districts}

        out: dict[str, dict[str, float]] = {}
        for district in districts:
            d_lng, d_lat = resolve_district_center(district)
            inv_dist: list[float] = []
            for h in hospitals:
                dist = math.hypot(float(h['lng']) - d_lng, float(h['lat']) - d_lat)
                inv_dist.append(1.0 / max(1e-6, dist))
            s = sum(inv_dist)
            if s <= 0:
                out[district] = {str(h['name']): 1.0 / len(hospitals) for h in hospitals}
            else:
                out[district] = {
                    str(hospitals[i]['name']): float(inv_dist[i] / s)
                    for i in range(len(hospitals))
                }
        return out

    @staticmethod
    def _project_hospital_beds_to_districts(
        districts: list[str],
        hospitals: list[dict],
        hospital_beds: dict[str, int],
        weights: dict[str, dict[str, float]],
    ) -> dict[str, int]:
        if not hospitals:
            total = int(sum(hospital_beds.values()))
            even = max(1, total // max(1, len(districts)))
            return {d: even for d in districts}

        projected: dict[str, int] = {}
        for district in districts:
            district_weights = weights.get(district, {})
            bed_support = 0.0
            for h in hospitals:
                name = str(h['name'])
                bed_support += float(district_weights.get(name, 0.0)) * float(hospital_beds.get(name, 0))
            projected[district] = max(1, int(round(bed_support)))
        return projected

    @staticmethod
    def _apply_hospital_caps(
        hospital_names: list[str],
        hospitals: list[dict],
        bed_hospital: dict[str, int],
        total_beds: int,
    ) -> dict[str, int]:
        if not hospital_names:
            return bed_hospital

        cap_by_name = {str(h.get('name', '')): max(0, int(h.get('beds_total', 0))) for h in hospitals}
        caps = [cap_by_name.get(name, max(0, int(bed_hospital.get(name, 0)))) for name in hospital_names]
        weights = [max(0.0, float(bed_hospital.get(name, 0))) for name in hospital_names]
        alloc = allocate_with_caps(weights, max(0, int(total_beds)), caps)
        return {hospital_names[i]: int(alloc[i]) for i in range(len(hospital_names))}
