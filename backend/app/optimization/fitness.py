from __future__ import annotations

from app.core.objectives import estimate_response_time_minutes, jains_fairness


def evaluate_allocation(
    demand_by_district: dict[str, float],
    ambulance_allocation: dict[str, int],
    bed_allocation: dict[str, int],
) -> dict[str, float]:
    """Objective calculator for MOPSO.

    Minimize avg/max response time, maximize utilization and fairness.
    We transform max objectives by negating them for unified minimization.
    """
    districts = list(demand_by_district.keys())
    response = []
    utilization = []

    for d in districts:
        demand = float(demand_by_district[d])
        amb = int(ambulance_allocation.get(d, 0))
        bed = int(bed_allocation.get(d, 0))
        rt = estimate_response_time_minutes(demand, amb, bed)
        response.append(rt)

        cap = max(1, amb + bed)
        util = min(1.0, demand / cap)
        utilization.append(util)

    fairness = jains_fairness([1.0 / max(1e-6, r) for r in response])

    return {
        'avg_response': float(sum(response) / max(1, len(response))),
        'max_response': float(max(response) if response else 0.0),
        'neg_utilization': float(-sum(utilization) / max(1, len(utilization))),
        'neg_fairness': float(-fairness),
    }


def weighted_score(objs: dict[str, float]) -> float:
    """Scalar helper for selecting one deployable solution from Pareto set."""
    return (
        0.4 * objs['avg_response']
        + 0.3 * objs['max_response']
        + 0.15 * objs['neg_utilization']
        + 0.15 * objs['neg_fairness']
    )

def calculate_crowding_distance(archive: list[dict]) -> list[dict]:
    """计算 Pareto 存档中每个解的拥挤度距离"""
    size = len(archive)
    if size == 0: return archive
    if size <= 2:
        for sol in archive: sol['crowding_distance'] = float('inf')
        return archive

    for sol in archive:
        sol['crowding_distance'] = 0.0

    # 假设 objectives 是一个字典，比如 {'response_time': 10, 'cost': 5}
    obj_keys = list(archive[0]['objectives'].keys())
    
    for key in obj_keys:
        # 按当前目标值排序
        archive.sort(key=lambda x: x['objectives'][key])
        
        # 边界点设为无穷大，确保保留极值解
        archive[0]['crowding_distance'] = float('inf')
        archive[-1]['crowding_distance'] = float('inf')
        
        obj_min = archive[0]['objectives'][key]
        obj_max = archive[-1]['objectives'][key]
        obj_range = obj_max - obj_min
        
        if obj_range == 0: continue
        
        # 计算中间点的距离
        for i in range(1, size - 1):
            distance = (archive[i+1]['objectives'][key] - archive[i-1]['objectives'][key]) / obj_range
            archive[i]['crowding_distance'] += distance

    return archive