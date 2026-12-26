"""Order lifecycle simulator: PLACED -> ACCEPTED -> PREPARING ->
OUT_FOR_DELIVERY -> DELIVERED.

Deliberately NOT a background job/scheduler. Status is a pure function of
(placed_at, eta_minutes, now) -- computed fresh on every read. This means:
no worker process to keep alive, no missed ticks if the server restarts, and
track_order is trivially correct and testable (just pass different `now`
values) without sleeping in tests. CANCELLED is the only state that isn't
derived this way -- it's a terminal flag set directly by cancel_order and
takes priority over whatever the time-based computation would say.
"""
from __future__ import annotations

from core.models import OrderStatus

# Fraction of the total ETA at which each stage begins. Tuned so a short ETA
# (e.g. 20 min) still visibly passes through every stage rather than jumping
# straight to OUT_FOR_DELIVERY.
_STAGE_FRACTIONS = {
    OrderStatus.ACCEPTED: 0.05,
    OrderStatus.PREPARING: 0.15,
    OrderStatus.OUT_FOR_DELIVERY: 0.65,
    OrderStatus.DELIVERED: 1.0,
}


def compute_status(placed_at: float, eta_minutes: int, now: float, cancelled_at: float | None = None) -> str:
    if cancelled_at is not None:
        return OrderStatus.CANCELLED.value

    elapsed_min = (now - placed_at) / 60.0
    eta = max(eta_minutes, 1)
    frac = elapsed_min / eta

    if frac >= _STAGE_FRACTIONS[OrderStatus.DELIVERED]:
        return OrderStatus.DELIVERED.value
    if frac >= _STAGE_FRACTIONS[OrderStatus.OUT_FOR_DELIVERY]:
        return OrderStatus.OUT_FOR_DELIVERY.value
    if frac >= _STAGE_FRACTIONS[OrderStatus.PREPARING]:
        return OrderStatus.PREPARING.value
    if frac >= _STAGE_FRACTIONS[OrderStatus.ACCEPTED]:
        return OrderStatus.ACCEPTED.value
    return OrderStatus.PLACED.value


def can_cancel(status: str) -> bool:
    """Cancellation is allowed up through PREPARING -- once a courier has the
    food (OUT_FOR_DELIVERY), cancelling can't undo the real-world dispatch,
    so we refuse rather than silently pretend it worked."""
    return status in (OrderStatus.PLACED.value, OrderStatus.ACCEPTED.value, OrderStatus.PREPARING.value)
