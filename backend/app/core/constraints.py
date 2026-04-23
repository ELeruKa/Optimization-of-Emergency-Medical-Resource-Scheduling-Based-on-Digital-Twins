from __future__ import annotations


def normalize_positive(values: list[float]) -> list[float]:
    vals = [max(1e-6, float(v)) for v in values]
    s = sum(vals)
    return [v / s for v in vals]


def integer_allocate(proportions: list[float], total: int) -> list[int]:
    base = [int(p * total) for p in proportions]
    remain = total - sum(base)
    frac = sorted(
        [(i, (proportions[i] * total) - base[i]) for i in range(len(proportions))],
        key=lambda x: x[1],
        reverse=True,
    )
    for i in range(remain):
        base[frac[i % len(base)][0]] += 1
    return base


def clip_with_min(values: list[float], min_value: float = 0.01) -> list[float]:
    return [max(min_value, v) for v in values]


def allocate_with_caps(weights: list[float], total: int, caps: list[int]) -> list[int]:
    """Allocate integers with per-bucket hard caps.

    Returns allocation length == len(caps), sum <= min(total, sum(caps)).
    """
    n = len(caps)
    if n == 0:
        return []

    safe_caps = [max(0, int(c)) for c in caps]
    target = min(max(0, int(total)), sum(safe_caps))
    if target <= 0:
        return [0 for _ in safe_caps]

    safe_weights = [max(0.0, float(w)) if safe_caps[i] > 0 else 0.0 for i, w in enumerate(weights)]
    if sum(safe_weights) <= 0:
        safe_weights = [1.0 if c > 0 else 0.0 for c in safe_caps]

    initial = integer_allocate(normalize_positive(safe_weights), target)
    out = [min(initial[i], safe_caps[i]) for i in range(n)]
    remaining = target - sum(out)
    if remaining <= 0:
        return out

    order = sorted(
        range(n),
        key=lambda i: (safe_weights[i], safe_caps[i] - out[i], safe_caps[i]),
        reverse=True,
    )
    while remaining > 0:
        progressed = False
        for i in order:
            spare = safe_caps[i] - out[i]
            if spare <= 0:
                continue
            out[i] += 1
            remaining -= 1
            progressed = True
            if remaining <= 0:
                break
        if not progressed:
            break
    return out
