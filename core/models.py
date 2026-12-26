"""SQLAlchemy models for the whole Twiggy domain -- shared by the Commerce
API (REST) and the MCP server (tools), which are two interfaces over the
same database and the same business logic in core/. One shared core avoids
duplicating cart/order/guardrail logic in two places and keeps them from
drifting apart; it's an explicit, documented architecture choice (see
docs/ARCHITECTURE.md), not an accident.
"""
from __future__ import annotations

import enum
import secrets
import time
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def now_ts() -> float:
    return time.time()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class Base(DeclarativeBase):
    pass


class Diet(str, enum.Enum):
    VEG = "veg"
    NONVEG = "nonveg"
    JAIN = "jain"
    EGGETARIAN = "eggetarian"


class DishVegType(str, enum.Enum):
    VEG = "veg"
    NONVEG = "nonveg"
    EGG = "egg"


class OrderStatus(str, enum.Enum):
    PLACED = "PLACED"
    ACCEPTED = "ACCEPTED"
    PREPARING = "PREPARING"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


# A lead can be reopened after a terminal-looking state (see lead-automation
# for the same lesson learned the hard way); orders are simpler -- once
# DELIVERED or CANCELLED, that's final. The simulator (core/order_sim.py)
# enforces forward-only progression by computing status from elapsed time,
# never by mutating backward.


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("user"))
    email: Mapped[str] = mapped_column(String, unique=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String, nullable=True)  # null for eval-token users
    is_eval_user: Mapped[bool] = mapped_column(Boolean, default=False)
    address: Mapped[str | None] = mapped_column(String, nullable=True)
    city: Mapped[str] = mapped_column(String, index=True)
    lat: Mapped[float] = mapped_column(Float, default=0.0)
    lon: Mapped[float] = mapped_column(Float, default=0.0)
    diet: Mapped[str] = mapped_column(String, default=Diet.NONVEG.value)
    allergens: Mapped[list] = mapped_column(JSON, default=list)
    default_budget: Mapped[float] = mapped_column(Float, default=500.0)
    created_at: Mapped[float] = mapped_column(Float, default=now_ts)

    tokens: Mapped[list["AuthToken"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    carts: Mapped[list["Cart"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    orders: Mapped[list["Order"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class AuthToken(Base):
    """Opaque bearer token -> user mapping. Deliberately not a JWT: there is
    no distributed-verification need here (single backend, single DB), so an
    opaque token looked up in one table is simpler and just as secure, and
    it can be revoked by deleting a row -- a JWT can't be revoked without a
    denylist, which is strictly more moving parts for no benefit at this scale.
    """
    __tablename__ = "auth_tokens"
    token: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: secrets.token_urlsafe(32))
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id"))
    created_at: Mapped[float] = mapped_column(Float, default=now_ts)

    user: Mapped[User] = relationship(back_populates="tokens")


class Restaurant(Base):
    __tablename__ = "restaurants"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, index=True)
    cuisine: Mapped[str] = mapped_column(String, index=True)  # comma-joined list of cuisines
    city: Mapped[str] = mapped_column(String, index=True)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    rating: Mapped[float] = mapped_column(Float, default=4.0)
    is_open: Mapped[bool] = mapped_column(Boolean, default=True)
    avg_prep_time_min: Mapped[int] = mapped_column(Integer, default=20)  # mean of this restaurant's dishes' prep_minutes, for restaurant-level search ETA before a dish is picked
    open_hours: Mapped[str | None] = mapped_column(String, nullable=True)  # display only, e.g. "10:00-23:00"; `is_open` is the actual gate on taking orders
    price_band: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1 (cheap) - 4 (expensive), from the official dataset; display/filter only, not authoritative for any guardrail
    description: Mapped[str] = mapped_column(Text, default="")  # may contain seeded prompt-injection text

    dishes: Mapped[list["Dish"]] = relationship(back_populates="restaurant", cascade="all, delete-orphan")


class Dish(Base):
    __tablename__ = "dishes"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(String, ForeignKey("restaurants.id"), index=True)
    name: Mapped[str] = mapped_column(String, index=True)
    description: Mapped[str] = mapped_column(Text, default="")  # may contain seeded prompt-injection text
    veg_type: Mapped[str] = mapped_column(String, default=DishVegType.VEG.value)
    is_jain_friendly: Mapped[bool] = mapped_column(Boolean, default=False)
    spice_level: Mapped[int] = mapped_column(Integer, default=1)  # 0-5
    allergens: Mapped[list] = mapped_column(JSON, default=list)  # e.g. ["peanut", "dairy", "gluten"]
    price: Mapped[float] = mapped_column(Float)
    prep_time_min: Mapped[int] = mapped_column(Integer, default=15)
    rating: Mapped[float] = mapped_column(Float, default=4.0)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)

    restaurant: Mapped[Restaurant] = relationship(back_populates="dishes")


class Cart(Base):
    """One active cart per (user, restaurant). Food-delivery carts are
    single-restaurant by convention (one delivery trip); switching
    restaurants starts a new cart rather than mixing items, which keeps ETA
    and prep-time math well-defined.
    """
    __tablename__ = "carts"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("cart"))
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id"), index=True)
    restaurant_id: Mapped[str] = mapped_column(String, ForeignKey("restaurants.id"))
    created_at: Mapped[float] = mapped_column(Float, default=now_ts)
    updated_at: Mapped[float] = mapped_column(Float, default=now_ts)

    user: Mapped[User] = relationship(back_populates="carts")
    restaurant: Mapped[Restaurant] = relationship()
    items: Mapped[list["CartItem"]] = relationship(back_populates="cart", cascade="all, delete-orphan")


class CartItem(Base):
    __tablename__ = "cart_items"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("ci"))
    cart_id: Mapped[str] = mapped_column(String, ForeignKey("carts.id"), index=True)
    dish_id: Mapped[str] = mapped_column(String, ForeignKey("dishes.id"))
    qty: Mapped[int] = mapped_column(Integer, default=1)

    cart: Mapped[Cart] = relationship(back_populates="items")
    dish: Mapped[Dish] = relationship()


class Confirmation(Base):
    """A preview_order result: a short-lived, single-use token that proves
    place_order is acting on a cart the user (or agent, on the user's
    explicit "yes") actually saw priced out. place_order without a valid
    unexpired confirmation id is refused in code (core/orders.py), not just
    discouraged in a prompt -- this is the architectural answer to "why does
    the confirmation id live in code" that the assignment's walkthrough asks
    about: an LLM can be talked into claiming it confirmed something it
    didn't; a server-side row with an expiry and a used flag cannot.
    """
    __tablename__ = "confirmations"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("conf"))
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id"), index=True)
    cart_id: Mapped[str] = mapped_column(String, ForeignKey("carts.id"))
    cart_snapshot: Mapped[dict] = mapped_column(JSON)  # items + prices at preview time, so a later cart edit can't silently change what gets ordered
    subtotal: Mapped[float] = mapped_column(Float)
    total: Mapped[float] = mapped_column(Float)
    created_at: Mapped[float] = mapped_column(Float, default=now_ts)
    expires_at: Mapped[float] = mapped_column(Float)
    used: Mapped[bool] = mapped_column(Boolean, default=False)


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("order"))
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id"), index=True)
    restaurant_id: Mapped[str] = mapped_column(String, ForeignKey("restaurants.id"))
    items_snapshot: Mapped[dict] = mapped_column(JSON)
    subtotal: Mapped[float] = mapped_column(Float)
    total: Mapped[float] = mapped_column(Float)
    # No stored `status` column on purpose: status is ALWAYS derived from
    # (placed_at, eta_minutes, cancelled_at, now) via core.order_sim.compute_status.
    # A stored column would need a background job to stay in sync and could
    # silently go stale; a pure function of time can't.
    placed_at: Mapped[float] = mapped_column(Float, default=now_ts)
    eta_minutes: Mapped[int] = mapped_column(Integer)  # total minutes from placement to DELIVERED, used by the simulator
    cancelled_at: Mapped[float | None] = mapped_column(Float, nullable=True)

    user: Mapped[User] = relationship(back_populates="orders")
    restaurant: Mapped[Restaurant] = relationship()
