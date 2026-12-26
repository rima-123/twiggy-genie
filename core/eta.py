"""Delivery ETA = prep time + distance-based travel time (assignment M2:
"delivery ETA = prep time + distance-based travel"). Kept as a small, pure,
independently testable function rather than buried inline in search/order
code.
"""
from __future__ import annotations

import math

AVG_DELIVERY_SPEED_KMPH = 20.0  # a reasonable average for a bike courier in city traffic


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlambda / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def travel_minutes(lat1: float, lon1: float, lat2: float, lon2: float) -> int:
    km = haversine_km(lat1, lon1, lat2, lon2)
    minutes = (km / AVG_DELIVERY_SPEED_KMPH) * 60
    return max(5, round(minutes))  # floor of 5 min: even next-door isn't instant (parking, handoff)


def estimate_eta_minutes(prep_time_min: int, restaurant_lat: float, restaurant_lon: float,
                          user_lat: float, user_lon: float) -> int:
    return prep_time_min + travel_minutes(restaurant_lat, restaurant_lon, user_lat, user_lon)
