from __future__ import annotations

import csv
import math
import random
from pathlib import Path

from app.core.constraints import allocate_with_caps
from app.optimization.encoding import decode_particle
from app.optimization.fitness import evaluate_allocation, weighted_score
from app.optimization.repair import dominates, pareto_front
from app.simulation.dispatcher import resolve_district_center


class MOGAOptimizer:
    """Simplified NSGA-II style multi-objective genetic algorithm.

    The optimizer keeps the same input/output schema as MOPSO so the digital twin
    closed-loop can switch algorithms without changing simulation integration code.
    This enables comparison with literature algorithms mentioned in section 2.1.
    """

    def __init__(
        self,
        population_size: int = 40,
        generations: int = 60,
        crossover_rate: float = 0.9,
        mutation_rate: float = 0.15,
        seed: int = 42,
    ):
        self.population_size = max(8, int(population_size))
        self.generations = max(1, int(generations))
        self.crossover_rate = max(0.0, min(1.0, float(crossover_rate)))
        self.mutation_rate = max(0.0, min(1.0, float(mutation_rate)))
        self._rng = random.Random(seed)
        self.last_convergence_curve: list[dict[str, float]] = []
        self.last_archive_objectives: list[dict[str, float]] = []
        self.last_archive_history: list[list[dict[str, float]]] = []

    def optimize(
        self,
        demand_by_district: dict[str, float],
        total_ambulances: int,
        total_beds: int,
    ) -> list[dict]:
        districts = list(demand_by_district.keys())
        hospitals = self._load_hospitals()
        hospital_names = [h['name'] for h in hospitals] or ['hospital_pool']
        district_hospital_weights = self._district_hospital_weights(districts, hospitals)
        dim = len(districts) + len(hospital_names)

        self.last_archive_objectives = []
        self.last_archive_history = []
        population = [self._new_individual(dim) for _ in range(self.population_size)]
        evaluated = [
            self._evaluate_individual(
                genes=g,
                demand_by_district=demand_by_district,
                districts=districts,
                hospitals=hospitals,
                hospital_names=hospital_names,
                district_hospital_weights=district_hospital_weights,
                total_ambulances=total_ambulances,
                total_beds=total_beds,
            )
            for g in population
        ]
        self.last_convergence_curve = []
        self.last_archive_history.append(self._front_objectives_from_evaluated(evaluated))
        self._append_convergence_point(0, evaluated)

        for generation in range(1, self.generations + 1):
            ranks, crowding = self._rank_and_crowding(evaluated)

            offspring_genes: list[list[float]] = []
            while len(offspring_genes) < self.population_size:
                p1 = self._tournament_pick(population, ranks, crowding)
                p2 = self._tournament_pick(population, ranks, crowding)
                c1, c2 = self._crossover(p1, p2)
                c1 = self._mutate(c1)
                c2 = self._mutate(c2)
                offspring_genes.append(c1)
                if len(offspring_genes) < self.population_size:
                    offspring_genes.append(c2)

            offspring_eval = [
                self._evaluate_individual(
                    genes=g,
                    demand_by_district=demand_by_district,
                    districts=districts,
                    hospitals=hospitals,
                    hospital_names=hospital_names,
                    district_hospital_weights=district_hospital_weights,
                    total_ambulances=total_ambulances,
                    total_beds=total_beds,
                )
                for g in offspring_genes
            ]

            combined = evaluated + offspring_eval
            next_indices = self._select_next_population_indices(combined, self.population_size)
            population = [combined[i]['genes'][:] for i in next_indices]
            evaluated = [combined[i] for i in next_indices]
            self.last_archive_history.append(self._front_objectives_from_evaluated(evaluated))
            self._append_convergence_point(generation, evaluated)

        archive = pareto_front(
            [
                {
                    'ambulance_allocation': x['ambulance_allocation'],
                    'bed_allocation': x['bed_allocation'],
                    'objectives': x['objectives'],
                }
                for x in evaluated
            ]
        )
        self.last_archive_objectives = [dict(x['objectives']) for x in archive]
        ranked = sorted(archive, key=lambda x: weighted_score(x['objectives']))
        return ranked[:5] if ranked else []

    def _front_objectives_from_evaluated(self, evaluated: list[dict]) -> list[dict[str, float]]:
        front = pareto_front(
            [
                {
                    'ambulance_allocation': x['ambulance_allocation'],
                    'bed_allocation': x['bed_allocation'],
                    'objectives': x['objectives'],
                }
                for x in evaluated
            ]
        )
        return [dict(x['objectives']) for x in front]

    def _new_individual(self, dim: int) -> list[float]:
        return [self._rng.uniform(0.2, 1.5) for _ in range(dim)]

    def _evaluate_individual(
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

    def _append_convergence_point(self, generation: int, evaluated: list[dict]) -> None:
        if not evaluated:
            return
        best = min(evaluated, key=lambda x: weighted_score(x['objectives']))
        self.last_convergence_curve.append(
            {
                'iteration': float(generation),
                'best_fitness': float(weighted_score(best['objectives'])),
            }
        )

    def _tournament_pick(
        self,
        population: list[list[float]],
        ranks: list[int],
        crowding: list[float],
    ) -> list[float]:
        i = self._rng.randrange(len(population))
        j = self._rng.randrange(len(population))
        if ranks[i] < ranks[j]:
            return population[i][:]
        if ranks[j] < ranks[i]:
            return population[j][:]
        if crowding[i] > crowding[j]:
            return population[i][:]
        if crowding[j] > crowding[i]:
            return population[j][:]
        return population[i][:] if self._rng.random() < 0.5 else population[j][:]

    def _crossover(self, p1: list[float], p2: list[float]) -> tuple[list[float], list[float]]:
        if self._rng.random() > self.crossover_rate:
            return p1[:], p2[:]

        c1: list[float] = []
        c2: list[float] = []
        for i in range(len(p1)):
            alpha = self._rng.random()
            x1 = alpha * p1[i] + (1.0 - alpha) * p2[i]
            x2 = alpha * p2[i] + (1.0 - alpha) * p1[i]
            c1.append(min(2.0, max(0.05, x1)))
            c2.append(min(2.0, max(0.05, x2)))
        return c1, c2

    def _mutate(self, genes: list[float]) -> list[float]:
        out = genes[:]
        for i in range(len(out)):
            if self._rng.random() < self.mutation_rate:
                out[i] += self._rng.gauss(0.0, 0.12)
                out[i] = min(2.0, max(0.05, out[i]))
        return out

    def _rank_and_crowding(self, evaluated: list[dict]) -> tuple[list[int], list[float]]:
        objectives = [x['objectives'] for x in evaluated]
        fronts = self._non_dominated_sort(objectives)
        ranks = [0] * len(evaluated)
        crowding = [0.0] * len(evaluated)
        for rank, front in enumerate(fronts):
            for idx in front:
                ranks[idx] = rank
            cdist = self._crowding_distance(front, objectives)
            for idx, value in cdist.items():
                crowding[idx] = value
        return ranks, crowding

    def _select_next_population_indices(self, combined: list[dict], target_size: int) -> list[int]:
        objectives = [x['objectives'] for x in combined]
        fronts = self._non_dominated_sort(objectives)
        selected: list[int] = []

        for front in fronts:
            if len(selected) + len(front) <= target_size:
                selected.extend(front)
                continue

            cdist = self._crowding_distance(front, objectives)
            ranked_front = sorted(front, key=lambda i: (cdist.get(i, 0.0), -weighted_score(objectives[i])), reverse=True)
            remain = target_size - len(selected)
            selected.extend(ranked_front[:remain])
            break

        if len(selected) < target_size:
            leftover = [i for i in range(len(combined)) if i not in selected]
            leftover = sorted(leftover, key=lambda i: weighted_score(objectives[i]))
            selected.extend(leftover[: target_size - len(selected)])

        return selected[:target_size]

    def _non_dominated_sort(self, objectives: list[dict[str, float]]) -> list[list[int]]:
        n = len(objectives)
        dominates_set: list[list[int]] = [[] for _ in range(n)]
        dominated_count = [0] * n
        fronts: list[list[int]] = [[]]

        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                if dominates(objectives[i], objectives[j]):
                    dominates_set[i].append(j)
                elif dominates(objectives[j], objectives[i]):
                    dominated_count[i] += 1
            if dominated_count[i] == 0:
                fronts[0].append(i)

        layer = 0
        while layer < len(fronts) and fronts[layer]:
            next_front: list[int] = []
            for i in fronts[layer]:
                for j in dominates_set[i]:
                    dominated_count[j] -= 1
                    if dominated_count[j] == 0:
                        next_front.append(j)
            if next_front:
                fronts.append(next_front)
            layer += 1
        return fronts

    def _crowding_distance(
        self,
        front: list[int],
        objectives: list[dict[str, float]],
    ) -> dict[int, float]:
        if not front:
            return {}
        if len(front) <= 2:
            return {i: float('inf') for i in front}

        keys = list(objectives[front[0]].keys())
        distance = {i: 0.0 for i in front}

        for key in keys:
            sorted_idx = sorted(front, key=lambda i: objectives[i][key])
            distance[sorted_idx[0]] = float('inf')
            distance[sorted_idx[-1]] = float('inf')

            min_v = objectives[sorted_idx[0]][key]
            max_v = objectives[sorted_idx[-1]][key]
            span = max(1e-9, max_v - min_v)
            for p in range(1, len(sorted_idx) - 1):
                prev_v = objectives[sorted_idx[p - 1]][key]
                next_v = objectives[sorted_idx[p + 1]][key]
                if math.isinf(distance[sorted_idx[p]]):
                    continue
                distance[sorted_idx[p]] += (next_v - prev_v) / span
        return distance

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
