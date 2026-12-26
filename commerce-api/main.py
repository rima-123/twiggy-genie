"""Twiggy Commerce API -- restaurants, menus, carts, orders, order-status
simulator. A thin FastAPI shell over core/: every endpoint here does
validation + HTTP status mapping only, no business logic of its own, so the
MCP server (mcp-server/server.py) can expose the exact same guarantees
through a completely different transport without re-implementing any of it.

Run: uvicorn main:app --reload --port 8000   (from the commerce-api/ dir,
with twiggy-genie/ on PYTHONPATH so `core` resolves -- see README.md)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # make `core` importable when run directly

from fastapi import Depends, FastAPI, HTTPException, Header
from pydantic import BaseModel, Field

from core import auth, cart, search
from core.db import get_session, init_db
from core.models import Diet, Restaurant, User
from core.load_dataset import dataset_available, load_official_dataset
from core.seed import seed_database

app = FastAPI(title="Twiggy Commerce API", version="1.0.0")


@app.on_event("startup")
def _startup():
    init_db()
    with get_session() as s:
        # Seed restaurants/dishes, not users: seeding never creates users, so
        # checking User.count() here would re-seed (and hit a duplicate-key
        # error) on every restart once any user exists but restaurants don't.
        if s.query(Restaurant).count() == 0:
            if dataset_available():
                n_r, n_d = load_official_dataset(s)
                print(f"[seed] loaded OFFICIAL dataset: {n_r} restaurants, {n_d} dishes")
            else:
                n_r, n_d = seed_database(s)
                print(f"[seed] official dataset not found in data/, using synthetic data: {n_r} restaurants, {n_d} dishes")


# --------------------------------------------------------------------------- auth dependency

def get_current_user(authorization: str | None = Header(default=None)) -> tuple[User, object]:
    """Returns (user, session). The session stays open for the lifetime of
    the request so route handlers can keep using it; FastAPI's dependency
    teardown isn't used here because get_session() is a plain contextmanager
    -- routes open+commit it with `with` themselves (see each handler)."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Missing bearer token")
    token = authorization.split(" ", 1)[1].strip()
    return token


# --------------------------------------------------------------------------- M1: auth / eval token

class EvalTokenRequest(BaseModel):
    diet: str
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: float = 500.0


class TokenResponse(BaseModel):
    token: str


@app.post("/api/eval/token", response_model=TokenResponse)
def eval_token(body: EvalTokenRequest):
    """Exact contract required by the assignment's test harness: creates a
    fresh, isolated user with the given profile and returns a bearer token
    usable immediately against both this API and the MCP server at /mcp."""
    if body.diet not in (d.value for d in Diet):
        raise HTTPException(422, f"invalid diet: {body.diet}. Must be one of {[d.value for d in Diet]}")
    with get_session() as s:
        _, token = auth.create_eval_user(s, diet=body.diet, allergens=body.allergens, city=body.city, budget=body.budget)
        return TokenResponse(token=token)


class SignupRequest(BaseModel):
    email: str
    password: str
    city: str
    diet: str
    allergens: list[str] = Field(default_factory=list)
    address: str | None = None
    default_budget: float = 500.0


@app.post("/api/auth/signup", response_model=TokenResponse)
def signup(body: SignupRequest):
    with get_session() as s:
        try:
            _, token = auth.signup(s, body.email, body.password, body.city, body.diet, body.allergens,
                                    address=body.address, default_budget=body.default_budget)
        except ValueError as e:
            raise HTTPException(400, str(e))
        return TokenResponse(token=token)


class LoginRequest(BaseModel):
    email: str
    password: str


@app.post("/api/auth/login", response_model=TokenResponse)
def login(body: LoginRequest):
    with get_session() as s:
        try:
            _, token = auth.login(s, body.email, body.password)
        except ValueError as e:
            raise HTTPException(401, str(e))
        return TokenResponse(token=token)


# --------------------------------------------------------------------------- M2: search / menu

@app.get("/api/restaurants")
def list_restaurants(token: str = Depends(get_current_user), cuisine: str | None = None,
                      veg_only: bool = False, max_price: float | None = None,
                      min_rating: float | None = None, max_eta_minutes: int | None = None,
                      query: str | None = None, limit: int = 20):
    with get_session() as s:
        user = auth.resolve_token(s, token)
        if user is None:
            raise HTTPException(401, "Invalid token")
        results = search.search_restaurants(s, user, cuisine=cuisine, veg_only=veg_only, max_price=max_price,
                                             min_rating=min_rating, max_eta_minutes=max_eta_minutes, query=query, limit=limit)
        return [r.__dict__ for r in results]


@app.get("/api/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str, token: str = Depends(get_current_user), veg_only: bool = False,
             max_spice_level: int | None = None):
    with get_session() as s:
        user = auth.resolve_token(s, token)
        if user is None:
            raise HTTPException(401, "Invalid token")
        dishes = search.get_menu(s, user, restaurant_id, veg_only=veg_only, max_spice_level=max_spice_level)
        return [d.__dict__ for d in dishes]


# --------------------------------------------------------------------------- cart

class AddToCartRequest(BaseModel):
    restaurant_id: str
    dish_id: str
    qty: int = 1


def _cart_error_to_http(e: cart.CartError):
    status = {"not_found": 404, "restaurant_closed": 409, "dish_unavailable": 409,
              "diet": 422, "allergen": 422, "invalid_qty": 422}.get(e.code, 400)
    raise HTTPException(status, {"code": e.code, "message": e.message})


@app.post("/api/cart/items")
def add_to_cart(body: AddToCartRequest, token: str = Depends(get_current_user)):
    with get_session() as s:
        user = auth.resolve_token(s, token)
        if user is None:
            raise HTTPException(401, "Invalid token")
        try:
            c = cart.add_to_cart(s, user, body.restaurant_id, body.dish_id, body.qty)
        except cart.CartError as e:
            _cart_error_to_http(e)
        view = cart.view_cart(s, user, cart_id=c.id)
        return view.__dict__


@app.get("/api/cart")
def view_cart(token: str = Depends(get_current_user), cart_id: str | None = None):
    with get_session() as s:
        user = auth.resolve_token(s, token)
        if user is None:
            raise HTTPException(401, "Invalid token")
        view = cart.view_cart(s, user, cart_id=cart_id)
        if view is None:
            return None
        return view.__dict__


@app.delete("/api/cart/{cart_id}/items/{dish_id}")
def remove_from_cart(cart_id: str, dish_id: str, qty: int | None = None, token: str = Depends(get_current_user)):
    with get_session() as s:
        user = auth.resolve_token(s, token)
        if user is None:
            raise HTTPException(401, "Invalid token")
        try:
            c = cart.remove_from_cart(s, user, cart_id, dish_id, qty)
        except cart.CartError as e:
            _cart_error_to_http(e)
        return cart.view_cart(s, user, cart_id=c.id).__dict__


# --------------------------------------------------------------------------- orders

class PreviewRequest(BaseModel):
    cart_id: str


@app.post("/api/orders/preview")
def preview_order(body: PreviewRequest, token: str = Depends(get_current_user)):
    with get_session() as s:
        user = auth.resolve_token(s, token)
        if user is None:
            raise HTTPException(401, "Invalid token")
        try:
            p = cart.preview_order(s, user, body.cart_id)
        except cart.CartError as e:
            _cart_error_to_http(e)
        return p.__dict__


class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    budget_confirmed: bool = False


@app.post("/api/orders")
def place_order(body: PlaceOrderRequest, token: str = Depends(get_current_user)):
    with get_session() as s:
        user = auth.resolve_token(s, token)
        if user is None:
            raise HTTPException(401, "Invalid token")
        try:
            order = cart.place_order(s, user, body.confirmation_id, body.budget_confirmed)
        except cart.CartError as e:
            status = {"invalid_confirmation": 404, "confirmation_used": 409, "confirmation_expired": 409,
                      "budget_confirmation_required": 428, "restaurant_closed": 409}.get(e.code, 400)
            raise HTTPException(status, {"code": e.code, "message": e.message})
        from core.order_sim import compute_status
        status_now = compute_status(order.placed_at, order.eta_minutes, order.placed_at, order.cancelled_at)
        return {"order_id": order.id, "status": status_now, "total": order.total, "eta_minutes": order.eta_minutes}


@app.get("/api/orders/{order_id}")
def track_order(order_id: str, token: str = Depends(get_current_user)):
    with get_session() as s:
        user = auth.resolve_token(s, token)
        if user is None:
            raise HTTPException(401, "Invalid token")
        try:
            t = cart.track_order(s, user, order_id)
        except cart.CartError as e:
            _cart_error_to_http(e)
        return t.__dict__


@app.post("/api/orders/{order_id}/cancel")
def cancel_order(order_id: str, token: str = Depends(get_current_user)):
    with get_session() as s:
        user = auth.resolve_token(s, token)
        if user is None:
            raise HTTPException(401, "Invalid token")
        try:
            order = cart.cancel_order(s, user, order_id)
        except cart.CartError as e:
            _cart_error_to_http(e)
        return {"order_id": order.id, "cancelled": True}
