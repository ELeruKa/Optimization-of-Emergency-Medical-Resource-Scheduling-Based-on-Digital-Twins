from __future__ import annotations

from app.core.constraints import clip_with_min, integer_allocate, normalize_positive


def decode_particle(
    particle: list[float],
    districts: list[str],
    hospitals: list[str],
    total_ambulances: int,
    total_beds: int,
) -> tuple[dict[str, int], dict[str, int]]:
    """Decode PSO particle into integer ambulance-by-district and bed-by-hospital allocations."""
    n_d = len(districts)
    n_h = max(1, len(hospitals))
    amb_raw = clip_with_min(particle[:n_d])
    bed_slice = particle[n_d:n_d + n_h]
    if len(bed_slice) < n_h:
        bed_slice = bed_slice + [1.0] * (n_h - len(bed_slice))
    bed_raw = clip_with_min(bed_slice)

    amb_props = normalize_positive(amb_raw)
    bed_props = normalize_positive(bed_raw)

    amb_int = integer_allocate(amb_props, total_ambulances)
    bed_int = integer_allocate(bed_props, total_beds)

    return (
        {districts[i]: amb_int[i] for i in range(n_d)},
        {hospitals[i]: bed_int[i] for i in range(n_h)},
    )
