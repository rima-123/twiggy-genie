"""Restaurant/dish search with filters (assignment M2: "search with filters
(cuisine, veg, price, rating, delivery ETA)"). Closed restaurants never
appear as orderable (M2: "closed restaurants can't take orders") -- filtered
out here at the source rather than relied on downstream.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.eta import estimate_eta_minutes
from core.models import Dish, Restaurant, User


@dataclass
class RestaurantResult:
    id: str
    name: str
    cuisine: str
    rating: float
    is_open: bool
    eta_minutes: int
    description: str


def search_restaurants(
    session: Session, user: User, *, cuisine: str | None = None, veg_only: bool = False,
    max_price: float | None = None, min_rating: float | None = None, max_eta_minutes: int | None = None,
    query: str | None = None, only_open: bool = True, limit: int = 20,
) -> list[RestaurantResult]:
    stmt = select(Restaurant).where(Restaurant.city == user.city)
    if only_open:
        stmt = stmt.where(Restaurant.is_open.is_(True))
    if cuisine:
        stmt = stmt.where(Restaurant.cuisine.ilike(f"%{cuisine}%"))
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= min_rating)
    if query:
        stmt = stmt.where(Restaurant.name.ilike(f"%{query}%"))

    restaurants = session.execute(stmt).scalars().all()
    results = []
    for r in restaurants:
        if veg_only or max_price is not None:
            dish_stmt = select(Dish).where(Dish.restaurant_id == r.id, Dish.is_available.is_(True))
            if veg_only:
                dish_stmt = dish_stmt.where(Dish.veg_type == "veg")
            if max_price is not None:
                dish_stmt = dish_stmt.where(Dish.price <= max_price)
            if not session.execute(dish_stmt).first():
                continue  # no dish in this restaurant matches veg/price filters

        eta = estimate_eta_minutes(r.avg_prep_time_min, r.lat, r.lon, user.lat, user.lon)
        if max_eta_minutes is not None and eta > max_eta_minutes:
            continue
        results.append(RestaurantResult(r.id, r.name, r.cuisine, r.rating, r.is_open, eta, r.description))
        if len(results) >= limit:
            break
    return results


@dataclass
class DishResult:
    id: str
    name: str
    description: str
    veg_type: str
    is_jain_friendly: bool
    spice_level: int
    allergens: list
    price: float
    prep_time_min: int
    rating: float
    is_available: bool
    safe_for_user: bool  # computed against the CALLING user's diet+allergens, from core.guardrails


def get_menu(session: Session, user: User, restaurant_id: str, *, veg_only: bool = False,
             max_spice_level: int | None = None) -> list[DishResult]:
    from core.guardrails import check_dish_addable  # local import avoids a circular import at module load

    stmt = select(Dish).where(Dish.restaurant_id == restaurant_id)
    if veg_only:
        stmt = stmt.where(Dish.veg_type == "veg")
    if max_spice_level is not None:
        stmt = stmt.where(Dish.spice_level <= max_spice_level)
    dishes = session.execute(stmt).scalars().all()
    out = []
    for d in dishes:
        safe = check_dish_addable(user, d) is None
        out.append(DishResult(d.id, d.name, d.description, d.veg_type, d.is_jain_friendly, d.spice_level,
                               d.allergens, d.price, d.prep_time_min, d.rating, d.is_available, safe))
    return out
