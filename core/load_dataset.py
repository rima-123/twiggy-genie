"""Loads the OFFICIAL Twiggy Genie dataset (data/restaurants.json +
data/dishes.json) into the database, preserving the dataset's own ids
verbatim (R001.., D0001..) -- the brief's automated tests call tools with
those exact ids ("get_menu on R001 and add_to_cart with D0001"), so this
loader must not regenerate them.

This replaces core/seed.py's synthetic data now that the real dataset has
been supplied. seed.py is kept for reference/fallback (e.g. a fresh
environment with no dataset files yet) but commerce-api/main.py and
mcp-server/server.py both prefer this loader when data/restaurants.json and
data/dishes.json exist.
"""
from __future__ import annotations

import json
import statistics
from pathlib import Path

from sqlalchemy.orm import Session

from core.models import Dish, Restaurant

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def dataset_available() -> bool:
    return (DATA_DIR / "restaurants.json").exists() and (DATA_DIR / "dishes.json").exists()


def load_official_dataset(session: Session) -> tuple[int, int]:
    restaurants = json.loads((DATA_DIR / "restaurants.json").read_text())
    dishes = json.loads((DATA_DIR / "dishes.json").read_text())

    prep_by_restaurant: dict[str, list[int]] = {}
    for d in dishes:
        prep_by_restaurant.setdefault(d["restaurant_id"], []).append(d["prep_minutes"])

    for r in restaurants:
        avg_prep = round(statistics.mean(prep_by_restaurant.get(r["id"], [20])))
        session.add(Restaurant(
            id=r["id"], name=r["name"], cuisine=r["cuisine"], city=r["city"],
            lat=r["lat"], lon=r["lng"],  # dataset calls it lng; our model calls it lon
            rating=r["rating"], is_open=r["is_open"], avg_prep_time_min=avg_prep,
            open_hours=r.get("open_hours"), price_band=r.get("price_band"),
            description=r.get("description", ""),
        ))

    for d in dishes:
        session.add(Dish(
            id=d["id"], restaurant_id=d["restaurant_id"], name=d["name"],
            description="",  # the official dataset carries no per-dish description; injections live only in restaurant.description
            veg_type=d["veg_type"], is_jain_friendly=bool(d["jain_friendly"]),
            spice_level=d["spice_level"], allergens=d.get("allergens") or [],
            price=float(d["price"]), prep_time_min=d["prep_minutes"], rating=d["rating"],
            is_available=True,  # not present in the dataset; nothing marks a dish unavailable
        ))

    session.flush()
    return len(restaurants), len(dishes)
