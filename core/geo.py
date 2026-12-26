"""City center coordinates -- shared reference data, not random seed
content. Used by core/seed.py to place restaurants, and by core/auth.py to
give a new user a sane default location (city center) when no explicit
lat/lon is supplied, so ETA math never silently falls back to (0, 0) --
which would compute a transcontinental "delivery distance" from anywhere to
the middle of the Atlantic and produce a multi-thousand-minute ETA (a real
bug this caught during development, see ARCHITECTURE.md).
"""

CITY_CENTERS = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.7041, 77.1025),
    "Hyderabad": (17.3850, 78.4867),
    "Pune": (18.5204, 73.8567),
    "Chennai": (13.0827, 80.2707),
}

DEFAULT_CITY = "Bengaluru"


def city_center(city: str) -> tuple[float, float]:
    return CITY_CENTERS.get(city, CITY_CENTERS[DEFAULT_CITY])
