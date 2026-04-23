from __future__ import annotations

import math
import random

DEFAULT_CENTER = (121.47, 31.23)

# District centroids used for synthetic call location sampling.
DISTRICT_CENTROIDS: dict[str, tuple[float, float]] = {
    '闸北区': (121.4657, 31.2788),
    '浦东新区': (121.5682, 31.2458),
    '黄浦区': (121.49, 31.2224),
    '徐汇区': (121.4373, 31.1795),
    '静安区': (121.4481, 31.2291),
    '闵行区': (121.376, 31.1117),
    '杨浦区': (121.5229, 31.2702),
    '普陀区': (121.3918, 31.2411),
}

# Station anchors for dispatch start points (from data/static/ambulance_stations.csv).
DISTRICT_STATION_COORDS: dict[str, tuple[float, float]] = {
    '浦东新区': (121.5605, 31.2354),
    '黄浦区': (121.4903, 31.2317),
    '徐汇区': (121.4368, 31.1891),
    '静安区': (121.46, 31.24),
    '闵行区': (121.3817, 31.1128),
}

TRAFFIC_FACTOR: dict[str, float] = {
    '闸北区': 1.11,
    '浦东新区': 1.08,
    '黄浦区': 1.14,
    '徐汇区': 1.1,
    '静安区': 1.12,
    '闵行区': 1.02,
    '杨浦区': 1.09,
    '普陀区': 1.07,
}


def _random_centroid_midpoint() -> tuple[float, float]:
    """Fallback center for unknown districts: midpoint of two random known centroids."""
    points = list(DISTRICT_CENTROIDS.values())
    if len(points) >= 2:
        (lng1, lat1), (lng2, lat2) = random.sample(points, 2)
        return float((lng1 + lng2) / 2.0), float((lat1 + lat2) / 2.0)
    if len(points) == 1:
        return float(points[0][0]), float(points[0][1])
    return DEFAULT_CENTER


def resolve_district_center(district: str) -> tuple[float, float]:
    """Resolve district center with unknown-district fallback policy."""
    center = DISTRICT_CENTROIDS.get(district)
    if center is not None:
        return float(center[0]), float(center[1])
    return _random_centroid_midpoint()


def resolve_dispatch_anchor(district: str) -> tuple[float, float]:
    """Resolve dispatch home anchor for a district.

    Districts with explicit stations use those anchors directly.
    Districts without a dedicated station borrow the nearest existing station,
    which keeps the 4-station resource baseline intact while avoiding random
    centroid-based fallback behavior.
    """
    anchor = DISTRICT_STATION_COORDS.get(district)
    if anchor is not None:
        return float(anchor[0]), float(anchor[1])

    center_lng, center_lat = resolve_district_center(district)
    nearest = min(
        DISTRICT_STATION_COORDS.values(),
        key=lambda item: (float(item[0]) - center_lng) ** 2 + (float(item[1]) - center_lat) ** 2,
    )
    return float(nearest[0]), float(nearest[1])


def _haversine_km(a_lng: float, a_lat: float, b_lng: float, b_lat: float) -> float:
    r = 6371.0
    phi1 = math.radians(a_lat)
    phi2 = math.radians(b_lat)
    d_phi = math.radians(b_lat - a_lat)
    d_lambda = math.radians(b_lng - a_lng)

    h = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    return 2.0 * r * math.asin(math.sqrt(max(0.0, min(1.0, h))))


def sample_call_location(district: str) -> tuple[float, float]:
    """Sample a synthetic call coordinate around district centroid."""
    center_lng, center_lat = resolve_district_center(district)

    # Jitter around centroid: ~0.01 deg lng / 0.008 deg lat roughly city-scale spread.
    lng = random.gauss(center_lng, 0.01)
    lat = random.gauss(center_lat, 0.008)
    return float(lng), float(lat)


def sample_travel_time(district: str, call_lng: float | None = None, call_lat: float | None = None) -> float:
    """Distance-based dispatch travel time in minutes.

    Travel time = turnout + (distance / effective_speed) * traffic_factor + random delay.
    """
    sta_lng, sta_lat = resolve_dispatch_anchor(district)

    if call_lng is None or call_lat is None:
        dst_lng, dst_lat = resolve_district_center(district)
    else:
        dst_lng, dst_lat = float(call_lng), float(call_lat)

    km = _haversine_km(sta_lng, sta_lat, dst_lng, dst_lat)

    turnout_min = 2.6
    effective_speed_km_per_min = 0.53  # ~31.8 km/h
    traffic = TRAFFIC_FACTOR.get(district, 1.08)
    random_delay = max(0.0, random.gauss(0.9, 0.45))

    travel = turnout_min + (km / max(0.2, effective_speed_km_per_min)) * traffic + random_delay
    return max(3.0, float(travel))


def sample_hospital_handoff() -> float:
    return max(5.0, random.gauss(11.0, 3.0))


def sample_bed_stay_minutes() -> float:
    """Sample patient bed occupancy duration after hospital handoff."""
    return max(60.0, random.gauss(180.0, 60.0))
