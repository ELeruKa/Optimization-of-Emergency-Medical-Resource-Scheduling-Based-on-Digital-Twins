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
