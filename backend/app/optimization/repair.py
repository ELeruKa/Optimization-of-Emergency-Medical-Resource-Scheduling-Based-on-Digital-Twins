from __future__ import annotations


def dominates(a: dict[str, float], b: dict[str, float]) -> bool:
    """Pareto dominance for minimization objectives.

    For utilization and fairness we store negative values, so all are min.
    """
    keys = list(a.keys())
    not_worse = all(a[k] <= b[k] for k in keys)
    strictly_better = any(a[k] < b[k] for k in keys)
    return not_worse and strictly_better


def pareto_front(solutions: list[dict]) -> list[dict]:
    front = []
    for s in solutions:
        dominated = False
        for t in solutions:
            if t is s:
                continue
            if dominates(t['objectives'], s['objectives']):
                dominated = True
                break
        if not dominated:
            front.append(s)
    return front

def remove_duplicates(archive: list[dict]) -> list[dict]:
    """根据多目标评价值去除存档中的完全重复解"""
    unique_archive = []
    seen = set()
    for sol in archive:
        obj_tuple = tuple(round(v, 4) for v in sol['objectives'].values())
        if obj_tuple not in seen:
            seen.add(obj_tuple)
            unique_archive.append(sol)
    return unique_archive