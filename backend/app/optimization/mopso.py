from __future__ import annotations

import csv
import math
import random
from pathlib import Path

from app.core.constraints import allocate_with_caps
from app.optimization.encoding import decode_particle
from app.optimization.fitness import evaluate_allocation, weighted_score
from app.optimization.repair import pareto_front
from app.simulation.dispatcher import resolve_district_center


class MOPSOOptimizer:
    """Undergraduate-feasible multi-objective PSO implementation.

    Research relevance: couples short-term demand prediction with dispatch optimization,
    forming the key decision module of the digital twin closed loop.
    """

    def __init__(self, swarm_size: int = 40, iterations: int = 60, seed: int = 42):
        self.swarm_size = swarm_size
        self.iterations = iterations
        random.seed(seed)
        self.last_convergence_curve: list[dict[str, float]] = []
        self.last_archive_objectives: list[dict[str, float]] = []
        self.last_archive_history: list[list[dict[str, float]]] = []
        self.last_representative_objectives: dict[str, float] | None = None

    def optimize(
        self,
        demand_by_district: dict[str, float],
        total_ambulances: int,
        total_beds: int,
    ) -> list[dict]:
        self.last_convergence_curve = []
        self.last_archive_objectives = []
        self.last_archive_history = []
        self.last_representative_objectives = None

        districts = list(demand_by_district.keys())
        hospitals = self._load_hospitals()
        hospital_names = [h['name'] for h in hospitals] or ['hospital_pool']
        district_hospital_weights = self._district_hospital_weights(districts, hospitals)
        dim = len(districts) + len(hospital_names)

        particles = [[random.uniform(0.2, 1.5) for _ in range(dim)] for _ in range(self.swarm_size)]
        velocity = [[random.uniform(-0.1, 0.1) for _ in range(dim)] for _ in range(self.swarm_size)]

        pbest = [p[:] for p in particles]
        pbest_score = [float('inf')] * self.swarm_size
        archive: list[dict] = []

        w, c1, c2 = 0.72, 1.45, 1.45

        for iteration in range(1, self.iterations + 1):
            for i, p in enumerate(particles):
                amb, bed_hospital = decode_particle(
                    p,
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
                score = weighted_score(objs)

                if score < pbest_score[i]:
                    pbest[i] = p[:]
                    pbest_score[i] = score

                archive.append(
                    {
                        'ambulance_allocation': amb,
                        'bed_allocation': bed_hospital,
                        'objectives': objs,
                    }
                )

            archive = pareto_front(archive)
            if len(archive) > 40:
                archive = sorted(archive, key=lambda x: weighted_score(x['objectives']))[:40]
            self.last_archive_history.append([dict(x['objectives']) for x in archive])

            gbest_particle = random.choice(pbest)
            representative_score = min(pbest_score) if pbest_score else float('inf')
            if archive:
                best_sol = min(archive, key=lambda x: weighted_score(x['objectives']))
                gbest_particle = self._encode_from_solution(best_sol, districts, hospital_names)
                # Convergence definition for MOPSO (explicit thesis note):
                # We record the weighted scalar fitness of the representative archive
                # solution that is also used for final deployable selection
                # (minimum weighted_score in current Pareto archive).
                representative_score = weighted_score(best_sol['objectives'])
                self.last_representative_objectives = dict(best_sol['objectives'])

            if math.isfinite(representative_score):
                self.last_convergence_curve.append(
                    {
                        'iteration': float(iteration),
                        'best_fitness': float(representative_score),
                    }
                )

            for i in range(self.swarm_size):
                for d in range(dim):
                    r1 = random.random()
                    r2 = random.random()
                    velocity[i][d] = (
                        w * velocity[i][d]
                        + c1 * r1 * (pbest[i][d] - particles[i][d])
                        + c2 * r2 * (gbest_particle[d] - particles[i][d])
                    )
                    particles[i][d] += velocity[i][d]
                    particles[i][d] = min(2.0, max(0.05, particles[i][d]))

        archive = pareto_front(archive)
        self.last_archive_objectives = [dict(x['objectives']) for x in archive]
        ranked = sorted(archive, key=lambda x: weighted_score(x['objectives']))
        if ranked:
            self.last_representative_objectives = dict(ranked[0]['objectives'])
        return ranked[:5] if ranked else []

    def _encode_from_solution(
        self,
        solution: dict,
        districts: list[str],
        hospitals: list[str],
    ) -> list[float]:
        amb = [max(0.05, float(solution['ambulance_allocation'][d])) for d in districts]
        bed = [max(0.05, float(solution['bed_allocation'][h])) for h in hospitals]
        return amb + bed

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
