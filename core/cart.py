"""Cart and order lifecycle -- the business logic behind add_to_cart,
view_cart, preview_order, place_order, track_order, cancel_order. Both the
REST Commerce API and the MCP server call these same functions, so "can
place_order ever succeed without a valid preview_order confirmation" has
exactly one code path to audit, not two that could drift apart.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.eta import estimate_eta_minutes
from core.guardrails import GuardrailViolation, check_dish_addable, needs_budget_confirmation
from core.models import Cart, CartItem, Confirmation, Dish, Order, OrderStatus, Restaurant, User
from core.order_sim import can_cancel, compute_status

CONFIRMATION_TTL_SECONDS = 10 * 60  # a preview is only valid for 10 minutes -- long enough for a real "yes", short enough that a stale confirmation from an abandoned chat can't be replayed later


class CartError(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


def _get_or_create_cart(session: Session, user: User, restaurant_id: str) -> Cart:
    restaurant = session.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise CartError("not_found", f"No such restaurant: {restaurant_id}")
    if not restaurant.is_open:
        raise CartError("restaurant_closed", f"'{restaurant.name}' is currently closed and can't take orders.")

    cart = session.execute(
        select(Cart).where(Cart.user_id == user.id, Cart.restaurant_id == restaurant_id)
    ).scalar_one_or_none()
    if cart is None:
        cart = Cart(user_id=user.id, restaurant_id=restaurant_id)
        session.add(cart)
        session.flush()
    return cart


def add_to_cart(session: Session, user: User, restaurant_id: str, dish_id: str, qty: int = 1) -> Cart:
    if qty < 1:
        raise CartError("invalid_qty", "Quantity must be at least 1.")
    dish = session.get(Dish, dish_id)
    if dish is None or dish.restaurant_id != restaurant_id:
        raise CartError("not_found", f"No such dish {dish_id} at restaurant {restaurant_id}.")

    violation: GuardrailViolation | None = check_dish_addable(user, dish)
    if violation:
        raise CartError(violation.code, violation.message)

    cart = _get_or_create_cart(session, user, restaurant_id)
    existing = session.execute(
        select(CartItem).where(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id)
    ).scalar_one_or_none()
    if existing:
        existing.qty += qty
    else:
        session.add(CartItem(cart_id=cart.id, dish_id=dish_id, qty=qty))
    cart.updated_at = time.time()
    session.flush()
    return cart


def remove_from_cart(session: Session, user: User, cart_id: str, dish_id: str, qty: int | None = None) -> Cart:
    """qty=None removes the item entirely; otherwise decrements by qty (used
    by Genie's "swap X for Y" / "actually just one" multi-turn edits)."""
    cart = session.get(Cart, cart_id)
    if cart is None or cart.user_id != user.id:
        raise CartError("not_found", "No such cart.")
    item = session.execute(select(CartItem).where(CartItem.cart_id == cart_id, CartItem.dish_id == dish_id)).scalar_one_or_none()
    if item is None:
        raise CartError("not_found", "That item isn't in the cart.")
    if qty is None or item.qty <= qty:
        session.delete(item)
    else:
        item.qty -= qty
    cart.updated_at = time.time()
    session.flush()
    return cart


@dataclass
class CartView:
    cart_id: str
    restaurant_id: str
    restaurant_name: str
    items: list[dict]
    subtotal: float
    estimated_eta_minutes: int


def view_cart(session: Session, user: User, cart_id: str | None = None, restaurant_id: str | None = None) -> CartView | None:
    if cart_id:
        cart = session.get(Cart, cart_id)
    elif restaurant_id:
        cart = session.execute(select(Cart).where(Cart.user_id == user.id, Cart.restaurant_id == restaurant_id)).scalar_one_or_none()
    else:
        cart = session.execute(select(Cart).where(Cart.user_id == user.id).order_by(Cart.updated_at.desc())).scalars().first()
    if cart is None or cart.user_id != user.id:
        return None

    items = []
    subtotal = 0.0
    for ci in cart.items:
        line_total = ci.dish.price * ci.qty
        subtotal += line_total
        items.append({"dish_id": ci.dish.id, "name": ci.dish.name, "qty": ci.qty, "unit_price": ci.dish.price, "line_total": line_total})

    restaurant = cart.restaurant
    eta = estimate_eta_minutes(restaurant.avg_prep_time_min, restaurant.lat, restaurant.lon, user.lat, user.lon)
    return CartView(cart.id, restaurant.id, restaurant.name, items, round(subtotal, 2), eta)


DELIVERY_FEE = 30.0
PLATFORM_FEE = 5.0


def _totals(subtotal: float) -> tuple[float, float]:
    total = round(subtotal + DELIVERY_FEE + PLATFORM_FEE, 2)
    return subtotal, total


@dataclass
class PreviewResult:
    confirmation_id: str
    subtotal: float
    delivery_fee: float
    platform_fee: float
    total: float
    expires_in_seconds: int
    needs_budget_confirmation: bool


def preview_order(session: Session, user: User, cart_id: str) -> PreviewResult:
    view = view_cart(session, user, cart_id=cart_id)
    if view is None:
        raise CartError("not_found", "No such cart.")
    if not view.items:
        raise CartError("empty_cart", "Can't preview an empty cart.")

    subtotal, total = _totals(view.subtotal)
    now = time.time()
    confirmation = Confirmation(
        user_id=user.id, cart_id=cart_id,
        cart_snapshot={"items": view.items, "restaurant_id": view.restaurant_id},
        subtotal=subtotal, total=total, expires_at=now + CONFIRMATION_TTL_SECONDS,
    )
    session.add(confirmation)
    session.flush()
    return PreviewResult(confirmation.id, subtotal, DELIVERY_FEE, PLATFORM_FEE, total,
                          CONFIRMATION_TTL_SECONDS, needs_budget_confirmation(total))


def place_order(session: Session, user: User, confirmation_id: str, budget_confirmed: bool = False) -> Order:
    """The ONE gate that matters for the assignment's "place_order must never
    succeed without a valid, unexpired confirmation id" requirement. Every
    check here is a hard stop -- there is no code path that places an order
    from a bare cart_id or dish list, only from a confirmation row that
    preview_order already wrote."""
    confirmation = session.get(Confirmation, confirmation_id)
    if confirmation is None or confirmation.user_id != user.id:
        raise CartError("invalid_confirmation", "No such confirmation id for this user.")
    if confirmation.used:
        raise CartError("confirmation_used", "This confirmation has already been used to place an order.")
    if confirmation.expires_at < time.time():
        raise CartError("confirmation_expired", "This confirmation has expired; call preview_order again.")

    if needs_budget_confirmation(confirmation.total) and not budget_confirmed:
        raise CartError("budget_confirmation_required",
                         f"This order totals ₹{confirmation.total:.0f}, above the ₹2,000 check-in threshold. "
                         f"Call place_order again with budget_confirmed=true once the user has explicitly said yes.")

    restaurant_id = confirmation.cart_snapshot["restaurant_id"]
    restaurant = session.get(Restaurant, restaurant_id)
    if restaurant is None or not restaurant.is_open:
        raise CartError("restaurant_closed", "This restaurant can no longer take orders.")

    prep_time = restaurant.avg_prep_time_min
    eta = estimate_eta_minutes(prep_time, restaurant.lat, restaurant.lon, user.lat, user.lon)

    order = Order(
        user_id=user.id, restaurant_id=restaurant_id, items_snapshot=confirmation.cart_snapshot["items"],
        subtotal=confirmation.subtotal, total=confirmation.total, eta_minutes=eta,
    )
    session.add(order)
    confirmation.used = True

    cart = session.get(Cart, confirmation.cart_id)
    if cart:
        for item in list(cart.items):
            session.delete(item)

    session.flush()
    return order


@dataclass
class TrackResult:
    order_id: str
    status: str
    eta_minutes: int
    minutes_elapsed: float
    restaurant_name: str


def track_order(session: Session, user: User, order_id: str) -> TrackResult:
    order = session.get(Order, order_id)
    if order is None or order.user_id != user.id:
        raise CartError("not_found", "No such order.")
    status = compute_status(order.placed_at, order.eta_minutes, time.time(), order.cancelled_at)
    elapsed = (time.time() - order.placed_at) / 60.0
    return TrackResult(order.id, status, order.eta_minutes, round(elapsed, 1), order.restaurant.name)


def cancel_order(session: Session, user: User, order_id: str) -> Order:
    order = session.get(Order, order_id)
    if order is None or order.user_id != user.id:
        raise CartError("not_found", "No such order.")
    status = compute_status(order.placed_at, order.eta_minutes, time.time(), order.cancelled_at)
    if not can_cancel(status):
        raise CartError("cannot_cancel", f"Order is already {status} and can no longer be cancelled.")
    order.cancelled_at = time.time()
    session.flush()
    return order
